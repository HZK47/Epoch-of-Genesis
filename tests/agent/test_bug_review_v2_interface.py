import importlib.util,json,os,pathlib,socket,sys,unittest
from unittest import mock

project=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
stage=pathlib.Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(project/'tools/agent')))
fixtures=pathlib.Path(os.environ.get('EOG_TEST_FIXTURE_DIR',str(project/'tests/agent')))
sys.path.insert(0,str(stage))
spec=importlib.util.spec_from_file_location('review_tests',fixtures/'test_nvidia_bug_review.py')
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
bridge_spec=importlib.util.spec_from_file_location('actual_v2_bridge',stage/'nvidia_mcp.py')
v2=importlib.util.module_from_spec(bridge_spec);bridge_spec.loader.exec_module(v2)
m=fixture.m

class Interface(fixture.Tests):
 def test_real_v2_bridge_reuses_role_lease_and_guards_before_fake_send(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);m.ensure_board()
  limits=self.root/'.cache/agent/nvidia-private/limits';limits.mkdir(parents=True)
  events=[];requests=[];original=v2.meter.acquire
  def acquire(path,wait):
   if pathlib.Path(path).name.startswith('agent-'):events.append('agent')
   return original(path,wait)
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):
    content={'review_status':'complete','review_summary':'Reviewed selected source.','findings':[],'verified_fixed':[],'impacts':[]}
    return json.dumps({'choices':[{'message':{'content':json.dumps(content)},'finish_reason':'stop'}]}).encode()
  def fake_open(request,key,before_send,timeout):
   task=json.loads(request.data);requests.append((task['reasoning_effort'],task['max_tokens']))
   v2.meter.send(key,before_send,lambda:events.append('fake-send'))
   return Response()
  with mock.patch.object(m,'bridge',v2),mock.patch.object(v2,'STATE',limits),mock.patch.object(v2.meter,'STATE',limits),mock.patch.object(v2.meter,'ROOT',self.root),mock.patch.object(v2.meter,'acquire',side_effect=acquire),mock.patch.object(v2,'metered_open',side_effect=fake_open),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   result=m.call_role('reviewer',snap,[],keys=['synthetic-key'])
   crawler=m.call_role('crawler_a',snap,[],keys=['synthetic-key'])
  self.assertEqual(result['review_status'],'complete');self.assertEqual(crawler['review_status'],'complete')
  self.assertEqual(requests,[('medium',8192),('none',2048)]);self.assertEqual(events.count('agent'),2);self.assertEqual(events.count('fake-send'),2)
  budgets=list((self.state/'request-budgets').glob('*.json'));self.assertEqual(len(budgets),2)
  self.assertTrue(all(json.loads(path.read_text())['attempts']==1 for path in budgets))
 def test_changed_source_after_wait_aborts_before_reservation_and_send(self):
  path=self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);m.ensure_board()
  limits=self.root/'.cache/agent/nvidia-private/limits';limits.mkdir(parents=True)
  def fake_open(request,key,before_send,timeout):
   path.write_text('x=2\n')
   return v2.meter.send(key,before_send,lambda:self.fail('must not send'))
  with mock.patch.object(m,'bridge',v2),mock.patch.object(v2,'STATE',limits),mock.patch.object(v2.meter,'STATE',limits),mock.patch.object(v2.meter,'ROOT',self.root),mock.patch.object(v2,'metered_open',side_effect=fake_open),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   with self.assertRaises(v2.GuardedAttemptAbort):m.call_role('reviewer',snap,[],keys=['synthetic-key'])
  self.assertFalse((self.state/'request-budgets').exists())

if __name__=='__main__':unittest.main(defaultTest=['Interface.test_real_v2_bridge_reuses_role_lease_and_guards_before_fake_send','Interface.test_changed_source_after_wait_aborts_before_reservation_and_send'])
