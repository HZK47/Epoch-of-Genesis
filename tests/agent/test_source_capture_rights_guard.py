import contextlib,importlib.util,os,sys,unittest
import json
from pathlib import Path
from unittest.mock import patch

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
sys.path.insert(0,str(ROOT/'tests/agent'))
spec=importlib.util.spec_from_file_location('staged_source_capture',ROOT/'tools/agent/modrinth_source_capture.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)


class Tests(unittest.TestCase):
 def snapshot(self,status='allowed',scope='original_source',known=None,held=None):
  return {'statuses':{'manifest:000001':status},'scopes':{'manifest:000001':scope},
          'project_candidates':{'manifest:000001':known or []},'held_keys':held or []}
 def run_check(self,snapshot,pid='AbCd1234'):
  with patch.object(c,'identity',return_value={'identity':'fixture'}),patch.object(c.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),patch.object(c.rights_prefilter,'guarded_metadata',side_effect=lambda *a:contextlib.nullcontext(snapshot)),patch.object(c.rights_prefilter,'check_unchanged'):
   return c.check_candidate('manifest:000001',pid)
 def test_known_held_and_ambiguous_projects_are_deferred(self):
  for snap,reason in [(self.snapshot(status='held',scope='known_held_alias'),'rights_held'),
                      (self.snapshot(status='unverified',scope='ambiguous_identity_or_related_held_source'),'rights_identity_unverified'),
                      (self.snapshot(held=['modrinth:abcd1234']),'rights_held'),
                      (self.snapshot(known=['modrinth:other123']),'candidate_project_ambiguous')]:
   with self.subTest(reason=reason):
    with self.assertRaisesRegex(ValueError,reason):self.run_check(snap)
 def test_exact_unmapped_candidate_remains_source_only(self):
  self.assertEqual(self.run_check(self.snapshot(status='unverified',scope='unmapped_modrinth_project')),{ 'identity':'fixture' })
 def test_unresolved_held_mapping_blocks_candidate(self):
  with self.assertRaisesRegex(ValueError,'rights_identity_unverified'):
   self.run_check(self.snapshot(status='unverified',scope='held_project_mapping_unresolved'))
 def test_changed_metadata_is_rejected(self):
  snap=self.snapshot()
  with patch.object(c,'identity',return_value={'identity':'fixture'}),patch.object(c.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),patch.object(c.rights_prefilter,'guarded_metadata',side_effect=lambda *a:contextlib.nullcontext(snap)),patch.object(c.rights_prefilter,'check_unchanged',side_effect=ValueError('rights_inputs_changed')):
   with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):c.check_candidate('manifest:000001','AbCd1234')
 def test_real_joint_alias_chain_blocks_capture_before_network(self):
  import test_nemotron_terminal_receipt as fixture
  f=fixture.Tests(methodName='test_held_and_unverified_results_are_never_opened');f.setUp()
  try:
   row5=f.row(5,'https://modrinth.com/mod/source-alias');row6=f.row(6,'https://modrinth.com/mod/hash-alias');f.rows.extend([row5,row6]);f.write_jsonl(f.docs/'research-findings.jsonl',f.rows)
   q=json.loads(f.p['queue'].read_text());q['records'].extend([{k:r[k] for k in ('record_id','name','research_list','source_link')} for r in (row5,row6)]);f.write_json(f.p['queue'],q)
   catalog=[json.loads(x) for x in (f.docs/'artifact-catalog.jsonl').read_text().splitlines()]
   catalog.extend([{'record_id':'manifest:000005','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other555/versions/ZyXw9876/a.jar'},
                   {'record_id':'manifest:000006','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other666/versions/ZyXw9876/a.jar'}]);f.write_jsonl(f.docs/'artifact-catalog.jsonl',catalog)
   directory=f.root/'.cache/mod-research/source-captures/modrinth/state';directory.mkdir(parents=True)
   (directory/'manifest-000005--AbCd1234--ZyXw9876.json').write_bytes(b'opaque held source metadata')
   with patch.object(c,'ROOT',f.root),patch.object(c,'identity',return_value={'identity':'fixture'}),patch.object(c,'fetch') as fetch:
    with self.assertRaisesRegex(ValueError,'rights_held'):c.check_candidate('manifest:000006','Other666')
    fetch.assert_not_called()
  finally:f.doCleanups()

if __name__=='__main__':unittest.main()
