import importlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights as rights
import artifact_catalog_ingest as ingest
import jar_audit

class OuterBacklogAliasTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.sha='a'*64;self.backlog=self.root/'backlog.jsonl';self.backlog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.sha})+'\n',encoding='utf-8')
  self.alias={'record_id':'manifest:000001','sha256':self.sha,'name':'alias','source_url':'https://example.org/alias.jar','path':'not-accessed.jar'}
 def test_primary_scanners_never_open_backlog_held_alias(self):
  modules=('artifact_resources','artifact_mixin_targets','artifact_recipe_namespaces','artifact_class_overlaps','artifact_data_inventory','artifact_java_headers','artifact_legacy_datapack_paths')
  with patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(jar_audit,'local_path',side_effect=AssertionError('held alias was opened')):
   for name in modules:
    with self.subTest(scanner=name):
     m=importlib.import_module(name)
     if name=='artifact_java_headers': result=m.scan([self.alias],'fixture')
     elif name in ('artifact_class_overlaps','artifact_legacy_datapack_paths'): result=m.build([self.alias],'fixture')
     else: result=m.build([self.alias])
     self.assertIn('rights',json.dumps(result).lower())
 def test_direct_data_readers_reject_backlog_alias_before_path(self):
  import artifact_data_map_analysis as datamap
  import artifact_recipe_overlap as recipe
  import artifact_tag_replacement as tag
  with patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(jar_audit,'local_path',side_effect=AssertionError('held alias was opened')):
   for fn,args in ((datamap.read_map,(self.alias,'x')),(recipe.read_recipe,(self.alias,'x',{})),(tag.read_tag,(self.alias,'x'))):
    with self.subTest(reader=fn.__name__),self.assertRaises(rights.RightsHoldError):fn(*args)
 def test_ingestion_rejects_alias_before_audit_or_jar_access(self):
  cache=self.root/ingest.CACHE;cache.mkdir(parents=True);receipt=cache/'candidate.json';receipt.write_text(json.dumps(self.alias),encoding='utf-8')
  with patch.object(rights,'BACKLOG_PATH',self.backlog):
   with self.assertRaises(rights.RightsHoldError):ingest.candidate(self.root,receipt,{})
 def test_missing_or_malformed_backlog_fails_before_scanner_path(self):
  import artifact_mixin_targets as scanner
  for content in (None,'{"record_id":"excluded:000161"}\n','{"record_id":"a","record_id":"b"}\n'):
   with self.subTest(content=content):
    if content is None:self.backlog.unlink(missing_ok=True)
    else:self.backlog.write_text(content,encoding='utf-8')
    with patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(jar_audit,'local_path',side_effect=AssertionError('held alias was opened')):
     with self.assertRaisesRegex(ValueError,'backlog'):scanner.build([self.alias])
 def test_standalone_audit_rejects_renamed_held_digest_before_zip_open(self):
  import hashlib, zipfile
  jar=self.root/'renamed.jar'
  with zipfile.ZipFile(jar,'w') as z:z.writestr('payload','not inspected')
  digest=hashlib.sha256(jar.read_bytes()).hexdigest();catalog=self.root/'catalog.jsonl'
  for held_source in ('catalog','backlog'):
   with self.subTest(held_source=held_source):
    held=json.dumps({'record_id':'excluded:000161','sha256':digest})+'\n'
    catalog.write_text(held if held_source=='catalog' else '',encoding='utf-8')
    self.backlog.write_text(held if held_source=='backlog' else '',encoding='utf-8')
    with patch.object(rights,'CATALOG_PATH',catalog),patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(jar_audit.zipfile,'ZipFile',side_effect=AssertionError('held archive opened')):
     with self.assertRaises(rights.RightsHoldError):jar_audit.inspect(jar)
 def test_named_backlog_alias_is_rejected_before_path_lookup(self):
  with patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(Path,'is_file',side_effect=AssertionError('path lookup happened')):
   with self.assertRaises(rights.RightsHoldError):jar_audit.local_path('manifest-000001--'+self.sha+'.jar')
 def test_standalone_audit_missing_catalog_fails_closed(self):
  with patch.object(rights,'CATALOG_PATH',self.root/'missing.jsonl'):
   with self.assertRaisesRegex(ValueError,'catalog'):rights.load_current_policy()
 def test_direct_helpers_reject_catalog_only_alias_before_access(self):
  import artifact_data_inventory as inventory
  import artifact_data_map_analysis as datamap
  import artifact_recipe_overlap as recipe
  import artifact_tag_replacement as tag
  import nested_jar_audit as nested
  import uncatalogued_container_audit as uncatalogued
  catalog=self.root/'catalog.jsonl';catalog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.sha})+'\n',encoding='utf-8');self.backlog.write_text('',encoding='utf-8')
  calls=((inventory.inspect,(self.alias,)),(nested.inspect_parent,(self.alias,)),(datamap.read_map,(self.alias,'x')),(recipe.read_recipe,(self.alias,'x',{})),(tag.read_tag,(self.alias,'x')),(uncatalogued.inspect_one,(self.root,self.alias['record_id'],self.sha,{},set())))
  with patch.object(rights,'CATALOG_PATH',catalog),patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(jar_audit,'local_path',side_effect=AssertionError('held path was opened')),patch.object(ingest,'under',side_effect=AssertionError('held receipt accessed')):
   for fn,args in calls:
    with self.subTest(helper=fn.__name__),self.assertRaises(rights.RightsHoldError):fn(*args)
 def test_shared_default_excludes_catalog_only_held_child_and_explicit_policy_works(self):
  import nested_jar_audit as nested
  catalog=self.root/'catalog.jsonl';catalog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.sha})+'\n',encoding='utf-8');self.backlog.write_text('',encoding='utf-8')
  declaration={'identifier':{'group':'example','artifact':'lib'},'version':{'artifactVersion':'1','range':'[1,)'}};child={'path':'held.jar','sha256':self.sha,'declaration':declaration}
  rows=[{'record_id':'manifest:000001','parent_sha256':'b'*64,'nested':[child]},{'record_id':'manifest:000002','parent_sha256':'c'*64,'nested':[child]}]
  with patch.object(rights,'CATALOG_PATH',catalog),patch.object(rights,'BACKLOG_PATH',self.backlog):self.assertEqual([],nested.find_shared(rows))
  permissive={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
  with patch.object(rights,'load_current_policy',side_effect=AssertionError('should use explicit policy')):self.assertEqual(1,len(nested.find_shared(rows,permissive)))
 def test_bbe_and_sodium_direct_readers_reject_held_parent_before_zip(self):
  import hashlib
  import bbe_sodium_mixin_probe as bbe
  data=b"held parent bytes";digest=hashlib.sha256(data).hexdigest()
  policy={"record_ids":frozenset(),"sha256":frozenset([digest]),"reason":"fixture"}
  with patch.object(bbe,"read_archive",side_effect=AssertionError("held parent opened")):
   for fn,args in ((bbe.bbe_targets,(data,policy)),(bbe.sodium_hashes,(data,"0.8.13",[],policy))):
    with self.subTest(helper=fn.__name__),self.assertRaises(rights.RightsHoldError):fn(*args)
 def test_sodium_default_rejects_catalog_only_held_child_before_opening(self):
  import hashlib,io,zipfile
  import bbe_sodium_mixin_probe as bbe
  def make(files):
   out=io.BytesIO()
   with zipfile.ZipFile(out,'w') as z:
    for name,data in files.items():z.writestr(name,data)
   return out.getvalue()
  child=make({'entry':'not inspected'});digest=hashlib.sha256(child).hexdigest();name='META-INF/jarjar/net.caffeinemc.sodium-neoforge-0.8.13+mc1.21.1-mod.jar';outer=make({name:child})
  catalog=self.root/'catalog.jsonl';catalog.write_text(json.dumps({'record_id':'excluded:000161','sha256':digest})+'\n',encoding='utf-8');self.backlog.write_text('',encoding='utf-8');original=bbe.read_archive
  def guard(data):
   if hashlib.sha256(data).hexdigest()==digest:raise AssertionError('held child ZIP opened')
   return original(data)
  with patch.object(rights,'CATALOG_PATH',catalog),patch.object(rights,'BACKLOG_PATH',self.backlog),patch.object(bbe,'read_archive',side_effect=guard):
   with self.assertRaises(rights.RightsHoldError):bbe.sodium_hashes(outer,'0.8.13',[])
  permissive={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
  with patch.object(rights,'load_current_policy',side_effect=AssertionError('should use explicit policy')):self.assertEqual(digest,bbe.sodium_hashes(outer,'0.8.13',[],permissive)['embedded_sha256'])
 def test_qualified_screens_reject_cross_worktree_backlog_mismatch(self):
  parent=self.root/'parent';child=parent/'child';(parent/'.git').mkdir(parents=True)
  for path in (parent,child):
   directory=path/'docs/research';directory.mkdir(parents=True,exist_ok=True);(directory/'artifact-rights-hold.json').write_text('{"same":true}',encoding='utf-8')
  (parent/'docs/research/artifact-acquisition-backlog.jsonl').write_text('{}\n',encoding='utf-8');(child/'docs/research/artifact-acquisition-backlog.jsonl').write_text('{"different":true}\n',encoding='utf-8')
  for name in ('artifact_qualified_ranges','artifact_qualified_baseline'):
   with self.subTest(screen=name):
    m=importlib.import_module(name)
    with patch.object(m,'ROOT',child),self.assertRaisesRegex(ValueError,'backlog inputs differ'):m.build(parent)

if __name__=='__main__':unittest.main()
