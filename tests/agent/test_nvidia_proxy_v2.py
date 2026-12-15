import contextlib, importlib.util, io, json, os, pathlib, sys, tempfile, types, unittest, urllib.error
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',pathlib.Path(__file__).resolve().parents[2]))
DIR=pathlib.Path(os.environ.get('EOG_TEST_BRIDGE_DIR',ROOT/'tools'/'agent'))
sys.path.insert(0,str(DIR))
import nvidia_mcp as bridge
import opencode_agent as agent

class Response:
 def __init__(self,raw=b'',content_type='application/json',declared=None,chunks=None):
  self.raw=raw; self.chunks=iter(chunks or []); self.status=200; self.headers={'Content-Type':content_type}
  if declared is not None:self.headers['Content-Length']=declared
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,n):return self.raw[:n]
 def read1(self,n):return next(self.chunks,b'')

class ProxyV2(unittest.TestCase):
 def invoke(self,response):
  body=json.dumps({'model':bridge.MODEL,'messages':[]}).encode(); lease=mock.MagicMock()
  h=object.__new__(agent.make_handler(bridge,['key-one'],'fixture-token',lease));h.path='/v1/chat/completions';h.headers={'Authorization':'Bearer fixture-token','Content-Length':str(len(body))};h.rfile=io.BytesIO(body);h.wfile=io.BytesIO();h.server=types.SimpleNamespace();status=[]
  h.send_response=lambda code:status.append(code);h.send_header=lambda *a:None;h.end_headers=lambda:None
  with mock.patch.object(bridge,'request_slot',side_effect=contextlib.nullcontext),mock.patch.object(bridge,'metered_open',side_effect=response if isinstance(response,Exception) else None,return_value=None if isinstance(response,Exception) else response):h.do_POST()
  return status,h.wfile.getvalue(),h.server
 def test_stream_split_done_and_incomplete(self):
  for chunks,broken in [([b'data: [DO',b'NE]\n\n'],False),([b'data: partial\n\n'],True)]:
   with self.subTest(broken=broken):
    status,_,server=self.invoke(Response(content_type='text/event-stream',chunks=chunks));self.assertEqual(status,[200]);self.assertEqual(getattr(server,'stream_interrupted',False),broken)
 def test_json_length_and_type_validation(self):
  for raw,declared,want in [(b'{"choices":[]}','14',200),(b'{"choices":[]}','100',502),(b'{"choices":',None,502),(b'[]',None,502),(b'{}','bogus',502)]:
   with self.subTest(raw=raw,declared=declared):
    status,_,server=self.invoke(Response(raw,declared=declared));self.assertEqual(status,[want]);self.assertEqual(getattr(server,'stream_interrupted',False),want!=200)
 def test_redirect_is_not_followed(self):
  status,body,server=self.invoke(urllib.error.HTTPError(bridge.URL,302,'redirect',{'Location':'https://attacker.invalid/'},None));self.assertEqual(status,[400]);self.assertTrue(server.all_keys_failed);self.assertNotIn(b'key-one',body)
 def test_private_path_filters_and_staging(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   for path in ('.env','.env.local','.claude/settings.local.json','cert.pem','.cache/secret.txt','.tools/secret','../outside'):
    with self.subTest(path=path),self.assertRaises(ValueError):agent.stage_files(ROOT,pathlib.Path(d),[path])
   self.assertEqual(agent.stage_files(ROOT,pathlib.Path(d),['LICENSE']),['LICENSE'])
   rules=agent.read_permissions(pathlib.Path(d),['LICENSE']);self.assertEqual(rules['*'],'deny');self.assertEqual(rules['LICENSE'],'allow');self.assertNotIn('docs/other.txt',rules)

if __name__=='__main__':unittest.main(verbosity=2)
