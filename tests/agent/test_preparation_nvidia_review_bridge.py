import importlib.util,json,os,pathlib,socket,sys,unittest
from unittest import mock

PROJECT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
BRIDGE=pathlib.Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(PROJECT/'tools/agent')))
FIXTURES=pathlib.Path(os.environ.get('EOG_TEST_FIXTURE_DIR',str(PROJECT/'tests/agent')))
sys.path.insert(0,str(BRIDGE))
spec=importlib.util.spec_from_file_location('preparation_tests',FIXTURES/'test_preparation_nvidia_review.py')
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture);m=fixture.m
spec=importlib.util.spec_from_file_location('actual_preparation_bridge',BRIDGE/'nvidia_mcp.py')
v2=importlib.util.module_from_spec(spec);spec.loader.exec_module(v2)

class RealBridgeFixture(fixture.PreparationReviewTests):
 def test_guarded_routine_payload_and_changed_source(self):
  limits=self.root/'.cache/agent/nvidia-private/limits';limits.mkdir(parents=True)
  state=self.root/'role-state';state.mkdir();events=[];snap=self.snapshot()
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps({'choices':[{'message':{'content':'Unverified hypothesis.'},'finish_reason':'stop'}]}).encode()
  def fake_open(request,key,before_send,timeout):
   payload=json.loads(request.data);self.assertEqual((payload['reasoning_effort'],payload['max_tokens']),('none',2048))
   v2.meter.send(key,before_send,lambda:events.append('fake-send'));return Response()
  task={'id':'instructions','prompt':'fixture','reasoning_effort':'none','max_tokens':2048}
  with mock.patch.object(m,'bridge',v2),mock.patch.object(v2,'STATE',limits),mock.patch.object(v2.meter,'STATE',limits),mock.patch.object(v2.meter,'ROOT',self.root),mock.patch.object(v2,'metered_open',side_effect=fake_open),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   self.assertTrue(m.run_role(task,['synthetic-key'],snap,state)['ok'])
   (self.root/self.files['instructions'][0]).write_text('changed = True\n')
   self.assertEqual(m.run_role(task,['synthetic-key'],snap,state)['error_code'],'REVIEW_DEFERRED')
  self.assertEqual(events,['fake-send']);self.assertEqual(json.loads((state/'instructions.json').read_text())['attempts'],1)

if __name__=='__main__':unittest.main(defaultTest='RealBridgeFixture.test_guarded_routine_payload_and_changed_source')
