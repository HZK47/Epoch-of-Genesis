import importlib.util,os,re,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
spec=importlib.util.spec_from_file_location('slice_census_fixture',ROOT/'tests/agent/test_research_slice_coordinator.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base);m=base.m
class CensusTests(unittest.TestCase):
 def test_known_related_worker_commands_are_recognized(self):
  names=('nvidia_driver_supervisor.py','nvidia_bridge_worker.py','nvidia_batch_driver.py','nemotron_scheduler.py','modrinth_supplemental_queue.py','github_release_discovery.py','nvidia_source_bound_scheduler.py','nvidia_source_bound_child.py','static_import_supervisor.py','static_import_queue.py','modrinth_source_only_merge.py','modrinth_supplemental_merge_coordinator.py','github_readme_phase.py','nonmod_github_canary.py','snapshot_jar_audit.py','resume_stable_handoff_000001.py')
  for name in names:
   with self.subTest(name=name):self.assertIsNotNone(re.search(m.RELATED_WORKER_PATTERN,'python.exe -I -B C:/EoG/tools/agent/'+name,re.I))
  self.assertIsNone(re.search(m.RELATED_WORKER_PATTERN,'python.exe C:/EoG/tools/agent/research_slice_coordinator.py',re.I))
 def test_census_blocks_live_or_unknown_results(self):
  for output,expected in [('0',True),('1',False),('42',False)]:
   with self.subTest(output=output),mock.patch.object(m.subprocess,'run',return_value=SimpleNamespace(stdout=output)) as run:
    self.assertEqual(m.no_matching_processes(),expected);self.assertIn(m.RELATED_WORKER_PATTERN,run.call_args.args[0][-1])
  with mock.patch.object(m.subprocess,'run',return_value=SimpleNamespace(stdout='unknown')):
   with self.assertRaisesRegex(ValueError,'process_inventory_unavailable'):m.no_matching_processes()
if __name__=='__main__':unittest.main(verbosity=2)