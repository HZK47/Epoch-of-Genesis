import contextlib, importlib.util, json, os, socket, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
DIR=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(DIR))
spec=importlib.util.spec_from_file_location('staged_nvidia_bridge',DIR/'nvidia_mcp.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class BridgeGuardTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.events=[];self.opens=[];self.state={'allowed':True,'budget':4,'failover':False,'change_on_body':False,'change_on_error':False,'change_before_request':False}
  class Response:
   def __init__(s,owner):s.owner=owner
   def __enter__(s):return s
   def __exit__(s,*args):return False
   def read(s,n):
    s.owner.events.append(('read',))
    if s.owner.state['change_on_body']:s.owner.state['allowed']=False
    return json.dumps({'choices':[{'message':{'content':'synthetic output'},'finish_reason':'stop'}]}).encode()
  class Opener:
   def __init__(s,owner):s.owner=owner
   def open(s,request,timeout):
    i=len(s.owner.opens);s.owner.opens.append(request.get_header('Authorization'));s.owner.events.append(('open',i))
    if s.owner.state['failover'] and i==0:
     if s.owner.state['change_on_error']:s.owner.state['allowed']=False
     raise HTTPError(m.URL,503,'synthetic',{},None)
    return Response(s.owner)
  @contextlib.contextmanager
  def slot():self.events.append(('slot',));yield
  def rate():self.events.append(('rate',))
  self.rate=rate
  def metered(request,key,before_send,timeout=90):
   self.rate();return m.meter.send(key,before_send,lambda:Opener(self).open(request,timeout),wait=10)
  self.patchers=[mock.patch.object(m.meter,'ROOT',self.root),mock.patch.object(m.meter,'STATE',self.root/'meter'),mock.patch.object(m,'metered_open',side_effect=metered),mock.patch.object(m,'request_slot',slot),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden'))]
  for p in self.patchers:p.start();self.addCleanup(p.stop)
 def guard(self,phase,index):
  self.events.append((phase,index))
  if phase=='before_request' and self.state['change_before_request']:self.state['allowed']=False
  return self.state['allowed']
 def budget(self,phase,index):
  self.events.append((phase,index));self.state['budget']-=1
  if self.state['budget']<0:raise ValueError('secret synthetic detail must not escape')
 def query(self,**kw):return m.query({'id':'fixture','prompt':'synthetic untrusted source'},['one','two'],**kw)
 def test_guard_runs_after_rate_and_budget_before_send_and_after_read(self):
  result=self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertTrue(result['ok']);self.assertEqual(self.events,[('slot',),('rate',),('before_reservation',0),('reserve',0),('before_request',0),('open',0),('read',),('after_request',0)])
 def test_ordered_failover_reserves_and_rechecks_each_attempt(self):
  self.state['failover']=True;result=self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertTrue(result['ok']);self.assertEqual(self.opens,['Bearer one','Bearer two']);self.assertEqual(self.state['budget'],2)
  self.assertIn(('after_request',0),self.events);self.assertIn(('before_request',1),self.events)
 def test_guard_failure_before_send_aborts_without_failover(self):
  self.state['change_before_request']=True
  with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(self.opens,[]);self.assertEqual(self.state['budget'],3)
 def test_policy_change_during_response_discards_output(self):
  self.state['change_on_body']=True
  with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(len(self.opens),1)
 def test_policy_change_on_http_error_prevents_next_key(self):
  self.state.update(failover=True,change_on_error=True)
  with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(len(self.opens),1)
 def test_failed_budget_does_not_send_or_leak_error(self):
  self.state['budget']=0
  with self.assertRaises(m.GuardedAttemptAbort) as caught:self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(self.opens,[]);self.assertNotIn('secret synthetic detail',str(caught.exception))
 def test_half_configured_guard_is_rejected_before_request(self):
  with self.assertRaises(ValueError):self.query(attempt_guard=self.guard)
  self.assertFalse(self.opens)
 def test_legacy_query_unchanged_and_limit_constants_preserved(self):
  self.assertTrue(self.query()['ok']);self.assertFalse(any(e[0]=='reserve' for e in self.events));self.assertEqual((m.MAX_TASKS,m.MAX_RPM),(16,80))
 def test_policy_change_during_slot_wait_prevents_send_and_budget(self):
  @contextlib.contextmanager
  def delayed_slot():
   self.state['allowed']=False
   yield
  with mock.patch.object(m,'request_slot',delayed_slot):
   with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(self.opens,[]);self.assertEqual(self.state['budget'],4)
 def test_policy_change_during_rate_wait_prevents_send_and_budget(self):
  def delayed_rate():self.state['allowed']=False
  with mock.patch.object(self,'rate',side_effect=delayed_rate):
   with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(self.opens,[]);self.assertEqual(self.state['budget'],4)
 def test_policy_change_during_second_key_rate_wait_prevents_failover(self):
  self.state['failover']=True;rates=[]
  def rate():
   rates.append(1)
   if len(rates)==2:self.state['allowed']=False
  with mock.patch.object(self,'rate',side_effect=rate):
   with self.assertRaises(m.GuardedAttemptAbort):self.query(attempt_guard=self.guard,attempt_reserve=self.budget)
  self.assertEqual(len(self.opens),1);self.assertEqual(self.state['budget'],3)
if __name__=='__main__':unittest.main()