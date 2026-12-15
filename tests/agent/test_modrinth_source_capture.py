import contextlib, importlib.util, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

ROOT=Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])))
spec=importlib.util.spec_from_file_location('modrinth_source_capture',ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/os.environ.get('EOG_TEST_CAPTURE','modrinth_source_capture.py'))
c=importlib.util.module_from_spec(spec); spec.loader.exec_module(c)

class Response:
 def __init__(self,url,value): self.url=url; self.raw=json.dumps(value).encode(); self.offset=0
 def __enter__(self): return self
 def __exit__(self,*args): pass
 def geturl(self): return self.url
 def read(self,n): block=self.raw[self.offset:self.offset+n]; self.offset+=len(block); return block

class Opener:
 def __init__(self,project=None,version=None,error=None):
  self.project=project or {'id':'AbCd1234','slug':'sample-mod'}
  self.version=version or {'id':'Vrsn1234','project_id':'AbCd1234','game_versions':['1.21.1'],'loaders':['neoforge']}
  self.index=[{'id':'Vrsn1234','project_id':'AbCd1234','game_versions':['1.21.1'],'loaders':['neoforge']}]
  self.error=error; self.calls=[]
 def open(self,request,timeout):
  url=request.full_url; self.calls.append(url)
  if self.error and '/version/' in url:
   code=self.error; self.error=None; raise HTTPError(url,code,'fixture',{},None)
  return Response(url,self.index if '/version?' in url else (self.project if '/project/' in url else self.version))

class CaptureTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.addCleanup(self.temp.cleanup)
  self.cache=Path(self.temp.name)/'cache'; self.ident={'record_id':'manifest:000001','name':'Sample','research_list':'manifest',
   'source_link':'https://modrinth.com/mod/sample-mod','source_slug':'sample-mod','policy':'a'*64}
  self.patchers=[mock.patch.object(c.state_gate,'PATH',Path(self.temp.name)/'rights-state.lock'),mock.patch.object(c,'CACHE',self.cache),mock.patch.object(c,'identity',return_value=self.ident),
   mock.patch.object(c,'check_candidate'),mock.patch.object(c.scheduler,'reserve_provider'),mock.patch.object(c.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext())]
  for p in self.patchers:p.start();self.addCleanup(p.stop)
 def capture(self,opener): return c.capture('manifest:000001','AbCd1234','Vrsn1234',opener)
 def test_retains_bytes_and_receipts_and_resumes_without_network(self):
  opener=Opener(); result=self.capture(opener); self.assertEqual(result['status'],'captured'); self.assertEqual(len(opener.calls),3)
  for stage in result['stages'].values():
   digest=stage['sha256']; data=(self.cache/'objects'/digest[:2]/(digest+'.json')).read_bytes(); self.assertEqual(c.sha(data),digest)
   digest=stage['receipt_sha256']; data=(self.cache/'receipts'/digest[:2]/(digest+'.json')).read_bytes(); self.assertEqual(c.sha(data),digest)
  self.capture(opener); self.assertEqual(len(opener.calls),3)
 def test_rate_limit_deferred_and_project_resume(self):
  opener=Opener(error=429)
  with self.assertRaisesRegex(ValueError,'provider_rate_limited'): self.capture(opener)
  self.assertEqual(len(opener.calls),3); self.capture(opener)
  self.assertEqual(len(opener.calls),4); self.assertIn('/version/',opener.calls[-1])
 def test_403_deferred_without_failure_or_retry(self):
  opener=Opener(error=403)
  with self.assertRaisesRegex(ValueError,'provider_blocked'):self.capture(opener)
  self.assertEqual(len(opener.calls),3)
 def test_spoofed_project_is_never_captured(self):
  with self.assertRaisesRegex(ValueError,'project_identity_mismatch'): self.capture(Opener(project={'id':'BADx1234','slug':'sample-mod'}))
  self.assertFalse(self.cache.exists())
 def test_spoofed_version_or_target_scope_is_rejected(self):
  bad={'id':'Vrsn1234','project_id':'BADx1234','game_versions':['1.21.1'],'loaders':['neoforge']}
  with self.assertRaisesRegex(ValueError,'version_identity_mismatch'): self.capture(Opener(version=bad))
  bad['project_id']='AbCd1234'; bad['loaders']=['fabric']
  with self.assertRaisesRegex(ValueError,'version_loader_mismatch'): self.capture(Opener(version=bad))
  bad['loaders']=['neoforge']; bad['game_versions']=['1.20.1']
  with self.assertRaisesRegex(ValueError,'version_game_mismatch'): self.capture(Opener(version=bad))
 def test_untrusted_version_is_never_requested_without_project_listing_binding(self):
  opener=Opener();opener.index=[{'id':'Vrsn1234','project_id':'Held9999','game_versions':['1.21.1'],'loaders':['neoforge']}]
  with self.assertRaisesRegex(ValueError,'candidate_version_unattested'):self.capture(opener)
  self.assertEqual(len(opener.calls),2);self.assertFalse(any('/v2/version/' in url for url in opener.calls))
  state=json.loads(next((self.cache/'state').glob('*.json')).read_text());self.assertEqual(set(state['stages']),{'project'})
 def test_legacy_cached_version_is_not_read_without_listing_binding(self):
  opener=Opener();result=self.capture(opener);version_sha=result['stages']['version']['sha256']
  state_path=next((self.cache/'state').glob('*.json'));state=json.loads(state_path.read_text());del state['stages']['version_index'];state_path.write_text(json.dumps(state))
  version_path=self.cache/'objects'/version_sha[:2]/(version_sha+'.json');original=Path.read_bytes
  def guarded(path):
   if path==version_path:self.fail('unattested cached version was opened')
   return original(path)
  opener.index=[]
  with mock.patch.object(Path,'read_bytes',guarded):
   with self.assertRaisesRegex(ValueError,'candidate_version_unattested'):self.capture(opener)
 def test_hash_mismatch_on_resumption_fails_closed(self):
  opener=Opener(); result=self.capture(opener); digest=result['stages']['project']['sha256']
  (self.cache/'objects'/digest[:2]/(digest+'.json')).write_bytes(b'corrupt')
  with self.assertRaisesRegex(ValueError,'cache_hash_mismatch'):self.capture(opener)
  self.assertEqual(len(opener.calls),3)
 def test_receipt_tampering_fails_closed(self):
  opener=Opener(); result=self.capture(opener); digest=result['stages']['project']['receipt_sha256']
  (self.cache/'receipts'/digest[:2]/(digest+'.json')).write_bytes(b'{}')
  with self.assertRaisesRegex(ValueError,'invalid_receipt'):self.capture(opener)
 def test_identity_or_policy_change_prevents_cached_reuse(self):
  opener=Opener(); self.capture(opener)
  changed=dict(self.ident,policy='b'*64)
  with mock.patch.object(c,'identity',return_value=changed):
   with self.assertRaisesRegex(ValueError,'capture_identity_changed'):self.capture(opener)
  self.assertEqual(len(opener.calls),3)
 def test_shared_provider_reservation_before_each_request(self):
  self.capture(Opener()); self.assertEqual(c.scheduler.reserve_provider.call_count,3)
 def test_policy_change_after_retryable_http_error_blocks_retry(self):
  changed=[False]; opener=Opener(error=500); original_open=opener.open
  def current_identity(rid,project):
   return dict(self.ident,policy=('b' if changed[0] else 'a')*64)
  def change_during_failed_attempt(request,timeout):
   if '/version/' in request.full_url: changed[0]=True
   return original_open(request,timeout)
  opener.open=change_during_failed_attempt
  with mock.patch.object(c,'identity',side_effect=current_identity):
   with self.assertRaisesRegex(ValueError,'capture_identity_changed'): self.capture(opener)
  self.assertEqual(len(opener.calls),3)
  state=json.loads(next((self.cache/'state').glob('*.json')).read_text())
  self.assertEqual(set(state['stages']),{'project','version_index'})
 def test_policy_change_during_rate_wait_blocks_network(self):
  changed=[False]; opener=Opener()
  def current_identity(rid,project): return dict(self.ident,policy=('b' if changed[0] else 'a')*64)
  def rate_wait(): changed[0]=True
  with mock.patch.object(c,'identity',side_effect=current_identity),mock.patch.object(c.scheduler,'reserve_provider',side_effect=rate_wait):
   with self.assertRaisesRegex(ValueError,'capture_identity_changed'): self.capture(opener)
  self.assertEqual(opener.calls,[])
 def test_policy_change_during_successful_attempt_discards_bytes(self):
  changed=[False]; opener=Opener(); original_open=opener.open
  def current_identity(rid,project): return dict(self.ident,policy=('b' if changed[0] else 'a')*64)
  def change_during_attempt(request,timeout):
   response=original_open(request,timeout); changed[0]=True; return response
  opener.open=change_during_attempt
  with mock.patch.object(c,'identity',side_effect=current_identity):
   with self.assertRaisesRegex(ValueError,'capture_identity_changed'): self.capture(opener)
  self.assertFalse(self.cache.exists())
 def test_rights_block_before_network(self):
  opener=Opener()
  with mock.patch.object(c,'identity',side_effect=ValueError('rights_held')):
   with self.assertRaisesRegex(ValueError,'rights_held'):self.capture(opener)
  self.assertEqual(opener.calls,[])
 def test_real_identity_requires_explicit_link_and_checks_held_aliases(self):
  row={'record_id':'manifest:000001','name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample-mod'}
  policy={'record_ids':set(),'sha256':set(),'reason':'fixture'}
  # Stop the method patch from setUp to exercise real policy and alias gating.
  self.patchers[2].stop()
  with mock.patch.object(c.scheduler,'read_rows',side_effect=[[row],[],[]]),mock.patch.object(c.artifact_rights,'load_current_policy',return_value=policy),mock.patch.object(c.scheduler,'held_records',return_value=(set(),set())),mock.patch.object(c.discovery,'held_projects',return_value={'AbCd1234'}):
   with self.assertRaisesRegex(ValueError,'rights_held'):c.identity('manifest:000001','AbCd1234')
  with mock.patch.object(c.scheduler,'read_rows',return_value=[dict(row,source_link='https://example.com/mod')]):
   with self.assertRaisesRegex(ValueError,'explicit_modrinth_source_required'):c.identity('manifest:000001','AbCd1234')

 def test_explicit_index_only_is_distinct_and_never_calls_direct_version(self):
  opener=Opener();result=c.capture('manifest:000001','AbCd1234','Vrsn1234',opener,index_only=True)
  self.assertEqual(result['status'],'index_only');self.assertEqual(result['scope'],'provider_project_version_list_only')
  self.assertEqual(len(opener.calls),2);self.assertFalse(any('/v2/version/' in url for url in opener.calls))
  state=json.loads(next((self.cache/'state').glob('*.json')).read_text())
  self.assertEqual(set(state['stages']),{'project','version_index'});self.assertNotIn('stages',result)
  c.capture('manifest:000001','AbCd1234','Vrsn1234',opener,index_only=True);self.assertEqual(len(opener.calls),2)

 def test_index_only_rejects_unbound_or_ambiguous_versions(self):
  for versions in ([],[{'id':'Vrsn1234','project_id':'Held9999','game_versions':['1.21.1'],'loaders':['neoforge']}],
                   [{'id':'Vrsn1234','project_id':'AbCd1234','game_versions':['1.21.1'],'loaders':['neoforge']}]*2):
   opener=Opener();opener.index=versions
   with self.assertRaisesRegex(ValueError,'candidate_version_unattested'):c.capture('manifest:000001','AbCd1234','Vrsn1234',opener,index_only=True)
   self.assertFalse(any('/v2/version/' in url for url in opener.calls))

 def test_index_only_does_not_remove_or_relabel_existing_direct_capture(self):
  opener=Opener();self.capture(opener);state_path=next((self.cache/'state').glob('*.json'));before=state_path.read_bytes()
  result=c.capture('manifest:000001','AbCd1234','Vrsn1234',opener,index_only=True)
  self.assertEqual(result['status'],'index_only');self.assertEqual(state_path.read_bytes(),before);self.assertEqual(len(opener.calls),3)


if __name__=='__main__':unittest.main()
