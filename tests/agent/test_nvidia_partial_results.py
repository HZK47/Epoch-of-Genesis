import importlib.util,json,socket,sys,unittest
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parents[2]/'tools/agent';sys.path.insert(0,str(base))
spec=importlib.util.spec_from_file_location('staged_bridge',base/'nvidia_mcp.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class MixedTests(unittest.TestCase):
 def test_exceptions_keep_peer_and_are_sanitized(self):
  def fake(payload,timeout):
   if payload['task']['id']=='bad':raise OSError('secret sentinel')
   return {'id':'good','ok':True,'content':'synthetic'}
  with patch.object(socket.socket,'connect',side_effect=AssertionError('network forbidden')),patch.object(m,'bounded_role',side_effect=fake):
   out=m.delegate({'tasks':[{'id':'bad','prompt':'x'},{'id':'good','prompt':'x'}]})
  self.assertEqual([x['id'] for x in out],['bad','good']);self.assertFalse(out[0]['ok']);self.assertEqual(out[0]['error_code'],'NVIDIA_ROLE_START_FAILED');self.assertTrue(out[1]['ok']);self.assertNotIn('secret sentinel',json.dumps(out))
 def test_invalid_role_result_does_not_discard_peer(self):
  with patch.object(socket.socket,'connect',side_effect=AssertionError('network forbidden')),patch.object(m,'bounded_role',side_effect=lambda payload,timeout: None if payload['task']['id']=='bad' else {'id':'good','ok':True}):
   out=m.delegate({'tasks':[{'id':'bad','prompt':'x'},{'id':'good','prompt':'x'}]})
  self.assertFalse(out[0]['ok']);self.assertTrue(out[1]['ok'])
if __name__=='__main__':unittest.main(verbosity=2)
