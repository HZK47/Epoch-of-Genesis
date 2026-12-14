import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('nemotron_scheduler',ROOT/'tools/agent/nemotron_scheduler.py')
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class SchedulerTests(unittest.TestCase):
 def test_slug_rejects_other_hosts_paths_and_queries(self):
  self.assertTrue(s.SLUG.fullmatch('https://modrinth.com/mod/some-mod'))
  for bad in ('http://modrinth.com/mod/some-mod','https://modrinth.com.evil.test/mod/some-mod','https://modrinth.com/mod/../a','https://modrinth.com/mod/a?key=x'):
   self.assertIsNone(s.SLUG.fullmatch(bad))
 def test_model_json_parsing_requires_object(self):
  self.assertEqual(s.extract_json('```json\n{"record_id":"manifest:000001"}\n```')['record_id'],'manifest:000001')
  self.assertIsNone(s.extract_json('[]')); self.assertIsNone(s.extract_json('{"bad":'))
 def test_held_record_does_not_fetch(self):
  item={'record_id':'manifest:000001','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=({'manifest:000001'},set())),mock.patch.object(s,'project_evidence') as fetch:
   self.assertEqual(s.analyze(item)['status'],'rights_held'); fetch.assert_not_called()
 def test_held_slug_does_not_fetch(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),{'example'})),mock.patch.object(s,'project_evidence') as fetch:
   self.assertEqual(s.analyze(item)['status'],'rights_held'); fetch.assert_not_called()
 def test_missing_source_never_calls_model(self):
  item={'record_id':'manifest:000002','source_link':'https://example.com/foo','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.nvidia_mcp,'query') as query:
   self.assertEqual(s.analyze(item)['status'],'needs_non_modrinth_source'); query.assert_not_called()
 def test_truncated_model_output_is_not_success(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  model={'ok':True,'finish_reason':'length','content':'{"record_id":"manifest:000002"}'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.discovery,'held_projects',return_value=set()),mock.patch.object(s,'project_evidence',return_value=({'status':'ok','url':'x'},None)),mock.patch.object(s.nvidia_mcp,'settings',return_value=['test']),mock.patch.object(s.nvidia_mcp,'query',return_value=model):
   result=s.analyze(item); self.assertEqual(result['status'],'invalid_or_truncated'); self.assertIn('unverified',result['limitations'][0])
 def test_resolved_held_project_alias_never_calls_model(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.discovery,'held_projects',return_value={'heldId00'}),mock.patch.object(s,'get_json',return_value={'status':'ok','url':'x','data':{'id':'heldId00'}}),mock.patch.object(s.nvidia_mcp,'query') as query:
   self.assertEqual(s.analyze(item)['status'],'rights_held_alias'); query.assert_not_called()
 def test_atomic_write(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   path=Path(d)/'x.json'; s.atomic(path,{'n':1}); s.atomic(path,{'n':2}); self.assertEqual(json.loads(path.read_text())['n'],2)

if __name__=='__main__': unittest.main()
