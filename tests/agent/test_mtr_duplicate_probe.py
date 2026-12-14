import contextlib,hashlib,importlib.util,io,json,sys,tempfile,unittest,warnings,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
path=ROOT/'tools/agent/mtr_duplicate_probe.py'
if not path.exists():path=ROOT/'.tmp/research-batches/mtr_duplicate_probe.py'
spec=importlib.util.spec_from_file_location('mtr_probe',path);probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)

def tiny_class(value):
 text=value.encode('utf-8')
 return b'\xca\xfe\xba\xbe\x00\x00\x00\x3d\x00\x02\x01'+len(text).to_bytes(2,'big')+text

class ProbeTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True);self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.jar=Path(self.temp.name)/'fixture.jar'
 def tearDown(self):self.temp.cleanup()
 def make(self,extra=(),bad_class=False):
  with warnings.catch_warnings():
   warnings.simplefilter('ignore',UserWarning)
   with zipfile.ZipFile(self.jar,'w') as z:
    z.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\n[[mods]]\nmodId="mtr"\nversion="1"\n')
    for n in sorted(probe.DUPLICATES):
     if n.endswith('.class'):
      z.writestr(n,tiny_class('java/io/File'));z.writestr(n,b'bad' if bad_class else tiny_class('java/io/File'))
     else:z.writestr(n,b'first');z.writestr(n,b'second')
    for name,data in extra:z.writestr(name,data)
  raw=self.jar.read_bytes();return hashlib.sha256(raw).hexdigest(),hashlib.sha512(raw).hexdigest()
 def test_hashes_exact_duplicate_members_and_scans_without_extraction(self):
  a,b=self.make()
  with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extracted')),patch.object(zipfile.ZipFile,'extractall',side_effect=AssertionError('extracted')):
   r=probe.inspect(self.jar,a,b)
  self.assertEqual(len(r['duplicates']),7);self.assertEqual(r['scanned'],4);self.assertEqual(len(r['errors']),0)
  self.assertEqual(r['neoforge_metadata']['mods'][0]['modId'],'mtr');self.assertIn('Excluded',r['scope'])
  self.assertEqual(sum(x['relation']=='identical_bytes' for x in r['duplicates']),2)
  self.assertEqual(r['shared_local_header_groups'],0);self.assertTrue(r['scan_incomplete'])
  with self.assertRaisesRegex(ValueError,'duplicate or case-colliding'):probe.jar_audit.inspect(self.jar)
 def test_rejects_unexpected_or_case_variant_duplicates(self):
  for extra in [(('new/path.bin',b'x'),('new/path.bin',b'y')), (('META-INF/KOTLIN-STDLIB-JDK7.SHADOW.KOTLIN_MODULE',b'x'),)]:
   a,b=self.make(extra)
   with self.assertRaisesRegex(ValueError,'unexpected duplicate'):probe.inspect(self.jar,a,b)
 def test_bad_digest_prevents_archive_open(self):
  a,b=self.make()
  with patch.object(probe.zipfile,'ZipFile',side_effect=AssertionError('ZIP opened')):
   with self.assertRaisesRegex(ValueError,'digest mismatch'):probe.inspect(self.jar,'0'*64,b)
  with self.assertRaisesRegex(ValueError,'digest mismatch'):probe.inspect(self.jar,a,'0'*128)
 def test_class_errors_and_limits_are_reported(self):
  a,b=self.make(bad_class=True);r=probe.inspect(self.jar,a,b);self.assertGreater(len(r['errors']),0);self.assertTrue(r['scan_incomplete'])
  a,b=self.make()
  with patch.object(probe,'MAX_CLASSES',1):r=probe.inspect(self.jar,a,b)
  self.assertEqual(r['skipped'],3);self.assertTrue(r['scan_incomplete'])
 def test_check_matches_and_rejects_stale_output(self):
  out=Path(self.temp.name)/'evidence.json';data={'fixture':'yes'};out.write_text(json.dumps(data),encoding='utf-8')
  with patch.object(probe,'OUTPUT',out),patch.object(probe,'inspect',return_value=data),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
   self.assertEqual(probe.main(['--check']),0);out.write_text('{}',encoding='utf-8');self.assertEqual(probe.main(['--check']),1)
if __name__=='__main__':unittest.main()
