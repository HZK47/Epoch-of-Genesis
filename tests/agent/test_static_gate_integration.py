import contextlib,hashlib,importlib.util,io,json,os,sys,types,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('gate_adapter_fixture',ROOT/'tests/agent/test_static_import_adapter.py');fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
class Tests(unittest.TestCase):
 setUp=fx.Tests.setUp
 def test_real_synthetic_jar_cli_merges_fixture_under_replacement_scope(self):
  f=self.fx;rid=f.rid;attempt={'attempt_id':'existing','method':'provider','target':f.src,'observed_at':'2026-12-15T00:00:00+00:00','outcome':'success','evidence':'fixture'}
  finding={'attempt_id':'existing','field':'artifact_candidate','source_url':f.src,'summary':'candidate '+f.sha,'scope':'fixture','observed_at':attempt['observed_at']}
  f.row['attempts']=[attempt];f.row['findings']=[finding];f.research.write_text(json.dumps(f.row)+'\n',encoding='utf8');baseline=hashlib.sha256(f.research.read_bytes()).hexdigest()
  subject={'record_id':rid,'name':'Example','research_list':'manifest','list_entry':{'fields':{'Link':''}}};original=fx.m.mod_index._replace_research_overlay
  self.candidate.update(name='Example',artifact_size_bytes=f.jar.stat().st_size)
  item={'record_id':rid,'name':'Example','sha256':f.sha,'source_url':f.src,'size_bytes':f.jar.stat().st_size,'path':f.jar.relative_to(f.root).as_posix()}
  catalog=f.root/'docs/research/artifact-catalog.jsonl';catalog.write_text(json.dumps(item)+'\n',encoding='utf8')
  snapshot={'binding':{'policy_sha256':'a'*64,'statuses_sha256':'b'*64},'content_sha256':{},'statuses':{rid:'allowed'},'scopes':{},'project_candidates':{},'held_keys':[],'unresolved_held_project':False,'artifact_names_sha256':'a','capture_names_sha256':'b','capture_state_versions':{},'receipt_files':{},'capture_files':{}}
  rights=types.SimpleNamespace(metadata=lambda root:snapshot,guarded_metadata=lambda root:contextlib.nullcontext(snapshot),check_unchanged=lambda root,snapshot,rid=None:None)
  with mock.patch.dict(sys.modules,{'nemotron_rights_prefilter':rights}),mock.patch.object(fx.a.batch,'ROOT',f.root),mock.patch.object(fx.a.batch,'CATALOG',catalog),mock.patch.object(fx.a.batch,'RESEARCH',f.research),mock.patch.object(sys,'argv',['adapter',rid,'--merge','--expected-sha256',baseline]),mock.patch.object(fx.m.mod_index,'ROOT',f.root),mock.patch.object(fx.m.mod_index,'OUT',f.research.parent),mock.patch.object(fx.m.mod_index,'research_subjects',return_value={rid:subject}),mock.patch.object(fx.m.mod_index,'read_research',new=fx.REAL_READ),mock.patch.object(fx.m,'INSPECTIONS',f.root/'docs/research/inspections'),mock.patch('sys.stdout',new_callable=io.StringIO) as output:
   rc=fx.a.main();self.assertEqual(rc,0,output.getvalue())
  self.assertEqual(json.loads(output.getvalue())['status'],'verified_merge');self.assertEqual(len(json.loads(f.research.read_text())['findings']),2);self.assertIs(fx.m.mod_index._replace_research_overlay,original)
 def test_prepared_source_bindings_are_rechecked_before_replace(self):
  f=self.fx;rid=f.rid;f.research.write_text(json.dumps(f.row)+'\n',encoding='utf8');self.candidate.update(name='Example',artifact_size_bytes=f.jar.stat().st_size)
  item={'record_id':rid,'name':'Example','sha256':f.sha,'source_url':f.src,'size_bytes':f.jar.stat().st_size,'path':f.jar.relative_to(f.root).as_posix()}
  catalog=f.root/'docs/research/artifact-catalog.jsonl';catalog.write_text(json.dumps(item)+'\n',encoding='utf8')
  with mock.patch.object(fx.a.batch,'ROOT',f.root),mock.patch.object(fx.a.batch,'CATALOG',catalog),mock.patch.object(fx.a.batch,'RESEARCH',f.research):
   with fx.a.adapted([rid]):
    payload,manifest=fx.m.prepare([rid]);self.assertTrue(payload);fx.a.check_prepared_bindings([rid])
    for path in (self.path,f.jar.with_suffix('.json'),f.report,f.jar,f.root/'docs/spec/csv'/fx.m.mod_index.INPUTS['manifest']):
     original=path.read_bytes();mutated=(b'X'+original[1:]) if original else b'X';path.write_bytes(mutated)
     try:
      with self.assertRaises((ValueError,KeyError)):fx.a.check_prepared_bindings([rid])
     finally:path.write_bytes(original)
if __name__=='__main__':unittest.main(verbosity=2)
