import importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
FILE=Path(os.environ.get('EOG_TEST_SHARD_FILE',str(ROOT/'tools/toolchain/preflight_test_shards.py')))
sys.path.insert(0,str(ROOT/'tools/agent'))
import run_bounded
spec=importlib.util.spec_from_file_location('preflight_shards_fixture',FILE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ShardTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='preflight-shards-test-',dir=ROOT/'.tmp');self.addCleanup(self.cleanup_fixture);self.root=Path(self.temp.name);self.suite=self.root/'tests/agent';self.suite.mkdir(parents=True)
 def cleanup_fixture(self):
  import time
  for attempt in range(10):
   try:self.temp.cleanup();return
   except PermissionError:
    if attempt==9:raise
    time.sleep(.2)
 def write(self,name,body): (self.suite/name).write_text(body,encoding='utf-8')
 def run_all(self,**kwargs):return m.run_agent_shards(self.root,sys.executable,run_bounded.stop_tree,**kwargs)
 def test_pass_failure_timeout_and_zero_discovery_are_separate_and_reported(self):
  self.write('test_a_pass.py','import unittest\nclass T(unittest.TestCase):\n def test_it(self): self.assertEqual(1,1)\n')
  self.write('test_b_fail.py','import unittest\nclass T(unittest.TestCase):\n def test_it(self): self.fail("synthetic failure")\n')
  self.write('test_c_timeout.py','import time\ntime.sleep(10)\n')
  self.write('test_d_empty.py','VALUE=1\n')
  report,path=self.run_all(timeout=1)
  self.assertEqual(report['state'],'completed');self.assertEqual((report['module_count'],report['passed'],report['failed']),(4,1,3))
  self.assertEqual([r['reason'] for r in report['records']],[None,'test_failure','timeout','no_tests_observed'],(self.root/report['records'][-1]['log']).read_text())
  self.assertEqual(json.loads(path.read_text())['state'],'completed')
  for item in report['records']:self.assertTrue((self.root/item['log']).is_file())
  self.assertIn('synthetic failure',(self.root/report['records'][1]['log']).read_text())
 def test_shards_import_only_explicit_project_module_roots(self):
  agent=self.root/'tools/agent';agent.mkdir(parents=True);toolchain=self.root/'tools/toolchain';toolchain.mkdir(parents=True)
  (agent/'fixture_agent_dep.py').write_text('VALUE="project-agent"\n');(toolchain/'fixture_tool_dep.py').write_text('VALUE="project-toolchain"\n')
  external=self.root/'untrusted';external.mkdir()
  (external/'fixture_agent_dep.py').write_text('VALUE="external"\n')
  self.write('test_imports.py','import unittest,fixture_agent_dep,fixture_tool_dep\nclass T(unittest.TestCase):\n def test_sources(self):\n  self.assertEqual(fixture_agent_dep.VALUE,"project-agent")\n  self.assertEqual(fixture_tool_dep.VALUE,"project-toolchain")\n')
  with mock.patch.dict(os.environ,{'PYTHONPATH':str(external)}):report,_=self.run_all(timeout=5)
  self.assertEqual(report['failed'],0,report['records']);self.assertEqual(report['records'][0]['tests_observed'],1)
 def test_bounded_output_is_marked_and_truncated(self):
  self.write('test_noisy.py','import sys\nsys.stdout.write("x"*2000000);sys.stdout.flush()\n')
  with mock.patch.object(m,'MAX_LOG_BYTES',1024):report,_=self.run_all(timeout=5,poll_seconds=.01)
  record=report['records'][0];self.assertEqual(record['reason'],'output_limit');self.assertLessEqual((self.root/record['log']).stat().st_size,1024)
 def test_skips_and_expected_failures_are_reported_incomplete(self):
  self.write('test_skip.py','import unittest\nclass T(unittest.TestCase):\n @unittest.skip("fixture")\n def test_skip(self): pass\n')
  self.write('test_expected.py','import unittest\nclass T(unittest.TestCase):\n @unittest.expectedFailure\n def test_fail(self): self.fail("fixture")\n')
  report,_=self.run_all(timeout=5);rows={r['module']:r for r in report['records']}
  self.assertEqual(rows['test_skip.py']['reason'],'tests_incomplete');self.assertEqual(rows['test_skip.py']['skipped'],1)
  self.assertEqual(rows['test_expected.py']['reason'],'tests_incomplete');self.assertEqual(rows['test_expected.py']['expected_failures'],1)
 def test_interrupted_run_never_claims_complete(self):
  self.write('test_wait.py','import time\ntime.sleep(10)\n')
  with mock.patch.object(m,'poll_wait',side_effect=RuntimeError('fixture interruption')):
   with self.assertRaisesRegex(RuntimeError,'fixture interruption'):
    m.run_agent_shards(self.root,sys.executable,run_bounded.stop_tree,timeout=.3)
  reports=list((self.root/'.cache/toolchain/preflight-test-runs').glob('*/summary.json'))
  self.assertEqual(len(reports),1);report=json.loads(reports[0].read_text())
  self.assertEqual(report['state'],'running');self.assertEqual(report['current_module'],'test_wait.py');self.assertEqual(report['records'],[])
 @unittest.skipUnless(os.name=='nt','Windows Job fixture')
 def test_timed_out_shard_cannot_leave_descendant(self):
  import time
  marker=self.root/'descendant-survived'
  child='import pathlib,time;time.sleep(2);pathlib.Path('+repr(str(marker))+').write_text("bad")'
  code='import subprocess,sys,time\nsubprocess.Popen([sys.executable,"-c",'+repr(child)+'])\ntime.sleep(10)\n'
  self.write('test_child.py',code)
  report,_=self.run_all(timeout=.7)
  self.assertEqual(report['records'][0]['reason'],'timeout');time.sleep(2.3);self.assertFalse(marker.exists())
 @unittest.skipUnless(os.name=='nt','Windows nested Job fixture')
 def test_shard_runner_works_inside_an_existing_job(self):
  testfile=str(Path(__file__).resolve());runner=str(FILE)
  code=("import os,subprocess,sys,unittest\nclass T(unittest.TestCase):\n"
        " def test_nested(self):\n"
        "  env=os.environ.copy();env['EOG_TEST_ROOT']="+repr(str(ROOT))+";env['EOG_TEST_SHARD_FILE']="+repr(runner)+"\n"
        "  p=subprocess.run([sys.executable,"+repr(testfile)+",'ShardTests.test_bounded_output_is_marked_and_truncated'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=20)\n"
        "  self.assertEqual(p.returncode,0,p.stdout.decode(errors='replace'))\n")
  self.write('test_nested.py',code)
  report,_=self.run_all(timeout=25);self.assertEqual(report['failed'],0,report['records'])
 @unittest.skipUnless(os.name=='nt','Windows Job cleanup fixture')
 def test_job_termination_error_still_joins_reader_and_fails_shard(self):
  self.write('test_wait.py','import time\ntime.sleep(10)\n')
  with mock.patch.object(m,'end_job',side_effect=OSError('fixture job error')):
   report,_=self.run_all(timeout=.4)
  self.assertEqual(report['records'][0]['reason'],'launch_or_log_error')
  self.assertEqual(report['records'][0]['status'],'FAIL')
 def test_rejects_empty_suite_and_bad_timeout(self):
  with self.assertRaisesRegex(ValueError,'empty_agent_suite'):self.run_all(timeout=2)
  self.write('test_a.py','pass\n')
  with self.assertRaisesRegex(ValueError,'invalid_shard_timeout'):self.run_all(timeout=0)
 @unittest.skipUnless(os.name=='nt','Windows junction fixture')
 def test_rejects_reparse_output_before_writing(self):
  import subprocess
  self.write('test_one.py','import unittest\nclass T(unittest.TestCase):\n def test_ok(self): pass\n')
  target=self.root/'outside-target';target.mkdir();cache=self.root/'.cache';cache.mkdir();link=cache/'toolchain'
  result=subprocess.run(['cmd.exe','/c','mklink','/J',str(link),str(target)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
  self.assertEqual(result.returncode,0)
  try:
   with self.assertRaisesRegex(ValueError,'unsafe_reparse_path'):self.run_all(timeout=5)
   self.assertEqual(list(target.iterdir()),[])
  finally:os.rmdir(link)
 def test_unsupported_test_module_name_cannot_disappear(self):
  self.write('test_bad-name.py','pass\n')
  with self.assertRaisesRegex(ValueError,'invalid_test_module'):self.run_all(timeout=2)
 def test_excludes_non_test_files_and_uses_selected_interpreter(self):
  self.write('ignored.py','raise Exception("must not run")\n')
  self.write('test_python.py','import sys,unittest\nclass T(unittest.TestCase):\n def test_exec(self): self.assertTrue(sys.executable)\n')
  report,_=self.run_all(timeout=5);self.assertEqual([r['module'] for r in report['records']],['test_python.py']);self.assertEqual(report['failed'],0)
class PreflightIntegrationTests(unittest.TestCase):
 def setUp(self):
  import shutil
  self.temp=tempfile.TemporaryDirectory(prefix='preflight-integration-',dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  directory=self.root/'tools/toolchain';directory.mkdir(parents=True);(self.root/'tools/agent').mkdir(parents=True)
  preflight=directory/'preflight.py';shutil.copyfile(Path(os.environ.get('EOG_TEST_PREFLIGHT_FILE',str(ROOT/'tools/toolchain/preflight.py'))),preflight)
  shutil.copyfile(ROOT/'tools/toolchain/lock.json',directory/'lock.json')
  patcher=mock.patch.dict(sys.modules,{'preflight_test_shards':m});patcher.start();self.addCleanup(patcher.stop)
  spec=importlib.util.spec_from_file_location('staged_preflight_fixture',preflight);self.preflight=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.preflight)
 def test_project_scope_executes_sibling_python_and_powershell_suites(self):
  test='import unittest\nclass T(unittest.TestCase):\n def test_ok(self): pass\n'
  names=('tests/agent/test_a.py','tests/validation/test_x.py','tests/test_nvidia_mcp.py','tests/agent/test_shell.ps1','tests/toolchain/test_empty.ps1','tests/jar_audit/test_x.py','tools/claude-jdtls-plugin/test_install_jdtls.py')
  for name in names:
   path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
   path.write_text(('' if path.name=='test_empty.ps1' else "if ($env:EOG_TEST_TAG -ne 'fixture') { exit 4 }") if path.suffix=='.ps1' else test,encoding='utf8')
  report,_=m.run_agent_shards(self.root,sys.executable,run_bounded.stop_tree,scope='project',python_tag='fixture',timeout=10)
  self.assertEqual(set(r['module'] for r in report['records']),set(names));self.assertEqual(report['failed'],0)
  empty=next(r for r in report['records'] if r['module']=='tests/toolchain/test_empty.ps1')
  self.assertEqual((empty['kind'],empty['status'],empty['tests_observed']),('powershell_script','PASS',None))
 def test_project_check_reports_module_failure_and_local_report(self):
  suite=self.root/'tests/agent';suite.mkdir(parents=True)
  (suite/'test_bad.py').write_text('import unittest\nclass T(unittest.TestCase):\n def test_bad(self): self.fail("fixture")\n',encoding='utf8')
  plugin=self.root/'tools/claude-jdtls-plugin/test_install_jdtls.py';plugin.parent.mkdir(parents=True)
  plugin.write_text('import unittest\nclass T(unittest.TestCase):\n def test_ok(self): pass\n',encoding='utf8')
  with self.assertRaisesRegex(RuntimeError,r'tests/agent/test_bad.py:test_failure; details: \.cache/toolchain/preflight-test-runs/'):
   self.preflight.project_tests(sys.executable,None)
if __name__=='__main__':unittest.main(verbosity=2)
