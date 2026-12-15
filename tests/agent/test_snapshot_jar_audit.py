import hashlib,io,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import snapshot_jar_audit as snap
import jar_audit as strict
import artifact_rights

class SnapshotAuditTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='snapshot-test-',dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup)
  self.fake_root=Path(self.temp.name);cache=self.fake_root/'.cache/mod-research/artifacts';cache.mkdir(parents=True)
  for module,name,value in ((snap,'ROOT',self.fake_root),(snap,'CACHE',cache),(strict,'ROOT',self.fake_root)):
   patcher=mock.patch.object(module,name,value);patcher.start();self.addCleanup(patcher.stop)
  self.path=cache/'candidate.jar';self.rid='manifest:000001'
  self.create(self.path,'first')
  self.digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
  canonical=self.path.with_name(self.rid.replace(':','-')+'--'+self.digest+'.jar');self.path.rename(canonical);self.path=canonical
  self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
  self.policy_patch=mock.patch.object(artifact_rights,'load_current_policy',return_value=self.policy);self.policy_patch.start();self.addCleanup(self.policy_patch.stop)
  import contextlib,types
  gate={'statuses':{'manifest:000001':'allowed'}}
  rights=types.SimpleNamespace(guarded_metadata=lambda root:contextlib.nullcontext(gate),check_unchanged=lambda root,snapshot,rid:None)
  state=types.SimpleNamespace(hold=lambda wait:contextlib.nullcontext())
  modules=mock.patch.dict(sys.modules,{'nemotron_rights_prefilter':rights,'nemotron_rights_state_gate':state});modules.start();self.addCleanup(modules.stop)
 def create(self,path,name):
  classfile=bytes.fromhex('cafebabe0000003d0001')
  with zipfile.ZipFile(path,'w') as z:
   z.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\n[[mods]]\nmodId="'+name+'"\nversion="1"\n')
   z.writestr('data/'+name+'/recipe/example.json','{}');z.writestr('assets/'+name+'/x.txt','x')
   z.writestr('classes/A.class',classfile);z.writestr('classes/B.class',classfile)
 def test_transitively_held_or_unverified_never_opens_jar(self):
  import contextlib,types
  for status in ('held','unverified'):
   gate={'statuses':{self.rid:status}}
   rights=types.SimpleNamespace(guarded_metadata=lambda root:contextlib.nullcontext(gate),check_unchanged=lambda root,snapshot,rid:None)
   with self.subTest(status=status),mock.patch.dict(sys.modules,{'nemotron_rights_prefilter':rights}),mock.patch.object(snap,'open_checked') as opened:
    with self.assertRaisesRegex(ValueError,'held or unverified'):snap.snapshot(self.path,self.rid,self.digest)
    opened.assert_not_called()
 def test_zip_parsing_happens_only_after_state_gate_release(self):
  import contextlib,types
  active=[]
  @contextlib.contextmanager
  def hold(wait):
   active.append(1)
   try:yield
   finally:active.pop()
  state=types.SimpleNamespace(hold=hold);original=snap.zipfile.ZipFile
  def guarded_zip(*args,**kwargs):
   self.assertEqual(active,[]);return original(*args,**kwargs)
  with mock.patch.dict(sys.modules,{'nemotron_rights_state_gate':state}),mock.patch.object(snap.zipfile,'ZipFile',side_effect=guarded_zip):
   result=snap.inspect(str(self.path),self.rid,self.digest,'https://example.test/file.jar',1)
  self.assertEqual(result['artifact']['sha256'],self.digest);self.assertEqual(active,[])
 def test_snapshot_matches_strict_outer_auditor_at_exact_limit(self):
  original=strict.inspect(str(self.path),'https://example.test/file.jar',self.rid,1)
  observed=snap.inspect(str(self.path),self.rid,self.digest,'https://example.test/file.jar',1)
  for key in ('artifact','archive','loader_metadata','counts','indicators','errors','class_scan'):
   self.assertEqual(observed[key],original[key],key)
  self.assertEqual(observed['class_scan']['scanned'],1);self.assertEqual(observed['class_scan']['skipped_due_to_limits'],1)
 def test_swapped_path_after_snapshot_does_not_change_inspected_bytes(self):
  original=snap.snapshot
  def swap(*args,**kwargs):
   data,path=original(*args,**kwargs);self.create(self.path,'second');return data,path
  with mock.patch.object(snap,'snapshot',side_effect=swap):
   result=snap.inspect(str(self.path),self.rid,self.digest,max_classes=1)
  self.assertEqual(result['artifact']['sha256'],self.digest)
  self.assertEqual(result['loader_metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId'],'first')
  self.assertNotEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),self.digest)
 def test_held_digest_refused_before_open(self):
  self.policy={'record_ids':frozenset(),'sha256':frozenset({self.digest}),'reason':'held'}
  with mock.patch.object(artifact_rights,'load_current_policy',return_value=self.policy),mock.patch.object(snap,'open_checked') as opened:
   with self.assertRaises(artifact_rights.RightsHoldError):snap.inspect(str(self.path),self.rid,self.digest)
   opened.assert_not_called()
 def test_named_held_id_and_hash_refused_before_open_with_fake_identity(self):
  held_id='manifest:000099';held_sha='a'*64;fake_sha='f'*64
  for name,policy in ((held_id.replace(':','-')+'--'+fake_sha+'.jar',{'record_ids':frozenset({held_id}),'sha256':frozenset(),'reason':'held'}),
                      ('manifest-000098--'+held_sha+'.jar',{'record_ids':frozenset(),'sha256':frozenset({held_sha}),'reason':'held'})):
   with self.subTest(name=name),mock.patch.object(artifact_rights,'load_current_policy',return_value=policy),mock.patch.object(snap,'open_checked') as opened:
    with self.assertRaises(artifact_rights.RightsHoldError):snap.inspect(str(self.path.with_name(name)),self.rid,fake_sha)
    opened.assert_not_called()
 def test_noncanonical_filename_refused_before_open(self):
  with mock.patch.object(snap,'open_checked') as opened:
   with self.assertRaisesRegex(ValueError,'filename'):snap.inspect(str(self.path),self.rid,'f'*64)
   opened.assert_not_called()
 def test_bad_hash_and_oversize_refused(self):
  self.create(self.path,'changed')
  with self.assertRaisesRegex(ValueError,'hash mismatch'):snap.inspect(str(self.path),self.rid,self.digest)
  with mock.patch.object(snap,'MAX_SNAPSHOT',4):
   with self.assertRaisesRegex(ValueError,'snapshot limit'):snap.inspect(str(self.path),self.rid,self.digest)
 def test_outside_cache_and_symlinks_rejected(self):
  outside=self.fake_root/self.path.name;outside.write_bytes(b'zip')
  with self.assertRaisesRegex(ValueError,'artifact cache'):snap.inspect(str(outside),self.rid,self.digest)
  orig=Path.is_symlink
  def pretend(p):return p==self.path or orig(p)
  with mock.patch.object(Path,'is_symlink',pretend):
   with self.assertRaisesRegex(ValueError,'Symlink'):snap.inspect(str(self.path),self.rid,self.digest)
 def test_strict_case_collision_rejected(self):
  with zipfile.ZipFile(self.path,'w') as z:z.writestr('Foo.txt','a');z.writestr('foo.txt','a')
  digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
  newpath=self.path.with_name(self.rid.replace(':','-')+'--'+digest+'.jar');self.path.rename(newpath);self.path=newpath
  with self.assertRaisesRegex(ValueError,'case-colliding'):snap.inspect(str(self.path),self.rid,digest)
if __name__=='__main__':unittest.main()
