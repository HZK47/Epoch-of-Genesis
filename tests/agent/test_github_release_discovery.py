import contextlib,importlib.util,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import github_release_discovery as d

class ReleaseDiscoveryTests(unittest.TestCase):
 def setUp(self):
  self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}
  self.row={'record_id':'excluded:000001','name':'Example','research_list':'excluded','source_link':'','status':'in_progress','findings':[]}
 def profile(self,repo='https://github.com/example/mod'):
  return {'field':'provider_project_discovery_profile','source_url':'https://api.modrinth.com/v2/project/AbCd1234',
          'summary':'Provider project metadata: '+json.dumps({'source_url':repo})+'.'}
 def candidate(self):
  return {'record_id':self.row['record_id'],'sha256':'b'*64,'source_url':'https://api.modrinth.com/maven/maven/modrinth/AbCd1234/EfGh5678/a.jar','upstream_checksum_algorithm':'sha512','upstream_checksum':'a'*128}
 def test_github_identity_rejects_issues_and_unsafe_urls(self):
  self.assertEqual(d.github_repo('https://github.com/example/mod'),('example','mod'))
  for url in ('https://github.com/example/mod/issues/2','https://github.com.evil.test/example/mod','http://github.com/example/mod','https://token@github.com/example/mod','https://github.com/example/mod?token=x'):
   self.assertIsNone(d.github_repo(url))
 def test_profile_requires_matching_catalog_candidate_and_rights(self):
  self.row['findings']=[self.profile()]
  self.assertIsNone(d.candidate_source(self.row,[],self.policy))
  found=d.candidate_source(self.row,[self.candidate()],self.policy)
  self.assertEqual(found['identity_scope'],'candidate_only_original_list_identity_unconfirmed')
  self.row['findings'].append({'field':'unrelated','source_url':'https://example.test','summary':'another finding'})
  self.assertEqual(found,d.candidate_source(self.row,[self.candidate()],self.policy))
  self.row['findings'][0]['summary']=self.row['findings'][0]['summary'].replace('"source_url"','"unrelated_field": 2, "source_url"')
  self.assertNotEqual(found['profile_finding_sha256'],d.candidate_source(self.row,[self.candidate()],self.policy)['profile_finding_sha256'])
  held={**self.policy,'sha256':frozenset({'b'*64})}
  self.assertIsNone(d.candidate_source(self.row,[self.candidate()],held))
  self.assertIsNone(d.candidate_source(self.row,[self.candidate()],self.policy,{'AbCd1234'}))
 def test_related_issue_link_is_not_project_identity(self):
  self.row['findings']=[{'source_url':'https://github.com/other/repo/issues/20','field':'reported_issue','summary':'example'}]
  source=d.candidate_source(self.row,[self.candidate()],self.policy)
  self.assertEqual(source['origin'],'unconfirmed_related_finding_link')
  self.assertEqual(source['identity_scope'],'related_source_only_original_identity_unconfirmed')
  original=source['supporting_findings'][0]['sha256']
  self.row['findings'][0]['summary']='changed evidence'
  self.assertNotEqual(original,d.candidate_source(self.row,[self.candidate()],self.policy)['supporting_findings'][0]['sha256'])
  self.row['findings'].append({'source_url':'https://github.com/different/repo/releases','field':'reported_issue','summary':'other'})
  self.assertIsNone(d.candidate_source(self.row,[self.candidate()],self.policy))
 def test_github_release_lead_path_is_scoped(self):
  self.assertEqual(d.github_related_repo('https://github.com/owner/repo/releases'),('owner','repo'))
  self.assertEqual(d.github_related_repo('https://github.com/owner/repo/releases/tag/v1.2'),('owner','repo'))
  self.assertIsNone(d.github_related_repo('https://github.com/owner/repo/actions'))
  self.assertIsNone(d.github_related_repo('https://github.com/owner/repo/releases?token=x'))
 def test_release_assets_are_scoped_and_sha256_only(self):
  base='https://github.com/example/mod/releases/'
  release={'html_url':base+'tag/v1','tag_name':'1.21.1-1','name':'x','prerelease':False,'assets':[
   {'name':'x.jar','browser_download_url':base+'download/v1/x.jar','size':42,'digest':'sha256:'+'a'*64},
   {'name':'wrong.jar','browser_download_url':'https://github.com/other/mod/releases/download/v1/x.jar','size':42,'digest':'sha256:'+'b'*64},
   {'name':'unknown.jar','browser_download_url':base+'download/v1/y.jar','size':5,'digest':'sha1:abcd'}]}
  out=d.compact_release(release,'example','mod');self.assertEqual(len(out['assets']),2)
  self.assertEqual(out['assets'][0]['github_reported_sha256'],'a'*64);self.assertIsNone(out['assets'][1]['github_reported_sha256'])
  self.assertIsNone(d.compact_release({**release,'html_url':'https://github.com/other/mod/releases/tag/v1'},'example','mod'))
 def test_rate_limit_and_empty_releases_never_become_negative_failure(self):
  row={**self.row,'source_link':'https://github.com/example/mod'}
  item={'record_id':row['record_id'],'name':row['name'],'research_list':row['research_list'],'original_source_link':row['source_link'],
        'source':{'owner':'example','repo':'mod','origin':'original_explicit_github_project','identity_scope':'original_link_only'},'deferred_reason':None}
  with mock.patch.object(d,'input_rows',return_value=(b'baseline',[row],[],self.policy)),mock.patch.object(d,'make_queue',return_value={'records':[item]}),mock.patch.object(d.artifact_rights,'load_current_policy',return_value=self.policy),mock.patch.object(d.RESEARCH.__class__,'read_bytes',return_value=b'baseline'):
   for response,expected in [({'status':'http_429','url':'https://api.github.com/x'},'source_unavailable'),({'status':'ok','url':'https://api.github.com/x','data':[]},'source_leads_only')]:
    with self.subTest(expected=expected),mock.patch.object(d,'github_request',return_value=response.copy()):
     out=d.work_item(item,d.sha(b'baseline'));self.assertEqual(out['status'],expected);self.assertEqual(out['distinct_definitive_negative_leads'],0);self.assertFalse(out['downloaded'])
 def test_creator_profile_mismatch_prevents_github_requests(self):
  self.row['findings']=[self.profile()];source=d.candidate_source(self.row,[self.candidate()],self.policy)
  item={'record_id':self.row['record_id'],'name':self.row['name'],'research_list':self.row['research_list'],'original_source_link':'','source':source,'deferred_reason':None}
  profile={'status':'ok','data':{'id':'AbCd1234','source_url':'https://github.com/other/repo'}}
  with mock.patch.object(d,'input_rows',return_value=(b'baseline',[self.row],[self.candidate()],self.policy)),mock.patch.object(d,'make_queue',return_value={'records':[item]}),mock.patch.object(d,'provider_request',return_value=profile),mock.patch.object(d,'github_request') as github:
   out=d.work_item(item,d.sha(b'baseline'));self.assertEqual(out['status'],'provider_identity_mismatch');github.assert_not_called()
 def test_later_page_failure_is_partial_not_complete_or_negative(self):
  row={**self.row,'source_link':'https://github.com/example/mod'}
  item={'record_id':row['record_id'],'name':row['name'],'research_list':row['research_list'],'original_source_link':row['source_link'],'source':{'owner':'example','repo':'mod','origin':'original_explicit_github_project','identity_scope':'original_link_only'},'deferred_reason':None}
  pages=[{'status':'ok','url':'https://api.github.com/one','data':[{}]*20},{'status':'http_429','url':'https://api.github.com/two'}]
  with mock.patch.object(d,'make_queue',return_value={'records':[item]}),mock.patch.object(d,'github_request',side_effect=pages):
   result=d.work_item(item,'a'*64)
  self.assertEqual(result['status'],'source_partial');self.assertEqual(result['distinct_github_project_leads'],1);self.assertEqual(result['distinct_definitive_negative_leads'],0)
 def test_provider_unavailable_and_partial_can_retry_once_with_history(self):
  for prior_status in ('provider_profile_unavailable','source_partial'):
   with self.subTest(status=prior_status),tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
    state=Path(directory);queue=state/'queue.json';results=state/'results';results.mkdir();progress=state/'progress.json';stop=state/'stop.requested'
    item={'record_id':'excluded:000001'};queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','research_sha256':'a'*64,'records':[item]}),encoding='utf8')
    old={'record_id':'excluded:000001','status':prior_status,'attempt_count':1};(results/'excluded-000001.json').write_text(json.dumps(old),encoding='utf8')
    result={'record_id':'excluded:000001','status':'source_leads_only'}
    with mock.patch.object(d,'STATE',state),mock.patch.object(d,'QUEUE',queue),mock.patch.object(d,'RESULTS',results),mock.patch.object(d,'PROGRESS',progress),mock.patch.object(d,'STOP',stop),mock.patch.object(d.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(d,'run_one',return_value=result) as worker:
     self.assertEqual(d.run_queue(retry_deferred=True),0);worker.assert_called_once_with(item,'a'*64,retry=True)
    self.assertEqual(json.loads((results/'excluded-000001.json').read_text())['attempt_count'],2)
    self.assertEqual(json.loads((state/'history/excluded-000001-attempt-1.json').read_text())['status'],prior_status)
 def test_normal_work_runs_one_automatic_retry_pass(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
   state=Path(directory);queue=state/'queue.json';results=state/'results';progress=state/'progress.json';stop=state/'stop.requested'
   items=[{'record_id':'excluded:000001'},{'record_id':'excluded:000002'}]
   queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','research_sha256':'a'*64,'records':items}),encoding='utf8')
   def run(item,baseline,retry=False):
    return {'record_id':item['record_id'],'status':'source_leads_only' if retry or item==items[1] else 'source_partial'}
   with mock.patch.object(d,'STATE',state),mock.patch.object(d,'QUEUE',queue),mock.patch.object(d,'RESULTS',results),mock.patch.object(d,'PROGRESS',progress),mock.patch.object(d,'STOP',stop),mock.patch.object(d.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(d,'run_one',side_effect=run) as worker:
    self.assertEqual(d.run_queue(),0);self.assertEqual(worker.call_count,3)
    self.assertEqual(worker.call_args_list[-1].kwargs,{'retry':True})
   self.assertEqual(json.loads((results/'excluded-000001.json').read_text())['attempt_count'],2)
   self.assertEqual(json.loads((state/'history/excluded-000001-attempt-1.json').read_text())['status'],'source_partial')
 def test_stop_during_initial_pass_prevents_automatic_retry(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
   state=Path(directory);queue=state/'queue.json';results=state/'results';progress=state/'progress.json';stop=state/'stop.requested';item={'record_id':'excluded:000001'}
   queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','research_sha256':'a'*64,'records':[item]}),encoding='utf8')
   def run(item,baseline,retry=False):stop.write_text('stop');return {'record_id':item['record_id'],'status':'source_unavailable'}
   with mock.patch.object(d,'STATE',state),mock.patch.object(d,'QUEUE',queue),mock.patch.object(d,'RESULTS',results),mock.patch.object(d,'PROGRESS',progress),mock.patch.object(d,'STOP',stop),mock.patch.object(d.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(d,'run_one',side_effect=run) as worker:
    self.assertEqual(d.run_queue(),0);self.assertEqual(worker.call_count,1)
   self.assertEqual(json.loads(progress.read_text())['state'],'stopped')
   self.assertFalse((state/'history').exists())
 def test_tampered_queue_stops_before_launching_workers(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
   state=Path(directory);queue=state/'queue.json';results=state/'results';progress=state/'progress.json';stop=state/'stop.requested'
   queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','research_sha256':'old','records':[{'record_id':'../../outside'}]}),encoding='utf8')
   current={'research_sha256':'current','records':[]}
   with mock.patch.object(d,'STATE',state),mock.patch.object(d,'QUEUE',queue),mock.patch.object(d,'RESULTS',results),mock.patch.object(d,'PROGRESS',progress),mock.patch.object(d,'STOP',stop),mock.patch.object(d,'make_queue',return_value=current),mock.patch.object(d.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(d,'run_one') as worker:
    with self.assertRaisesRegex(ValueError,'Invalid queue'):d.run_queue()
    worker.assert_not_called()
 def test_unrelated_overlay_append_does_not_invalidate_record(self):
  row={**self.row,'source_link':'https://github.com/example/mod'}
  item={'record_id':row['record_id'],'name':row['name'],'research_list':row['research_list'],'original_source_link':row['source_link'],'source':{'owner':'example','repo':'mod','origin':'original_explicit_github_project','identity_scope':'original_link_only'},'deferred_reason':None}
  response={'status':'ok','url':'https://api.github.com/x','data':[]}
  with mock.patch.object(d,'make_queue',return_value={'records':[item],'research_sha256':'new-unrelated-hash'}),mock.patch.object(d,'github_request',return_value=response):
   result=d.work_item(item,'old-overlay-hash')
  self.assertEqual(result['status'],'source_leads_only');self.assertEqual(result['queue_research_sha256'],'old-overlay-hash')
 def test_changed_rights_stops_before_next_request(self):
  row={**self.row,'source_link':'https://github.com/example/mod'}
  item={'record_id':row['record_id'],'name':row['name'],'research_list':row['research_list'],'original_source_link':row['source_link'],'source':{'owner':'example','repo':'mod','origin':'original_explicit_github_project','identity_scope':'original_link_only'},'deferred_reason':None}
  changed={**item,'source':None,'deferred_reason':'rights_held'}
  def request(url,**kwargs):
   self.assertFalse(kwargs['guard']());return {'status':'identity_or_rights_changed','url':url}
  with mock.patch.object(d,'make_queue',side_effect=[{'records':[item]},{'records':[changed]}]),mock.patch.object(d,'github_request',side_effect=request):
   result=d.work_item(item,'old')
  self.assertEqual(result['status'],'identity_or_rights_changed')
 def test_provider_rights_change_after_rate_wait_prevents_network(self):
  opener=mock.Mock()
  with mock.patch.object(d.nemotron_scheduler,'reserve_provider'),mock.patch.object(d,'build_opener',return_value=opener):
   result=d.provider_request('https://api.modrinth.com/v2/project/AbCd1234',mock.Mock(side_effect=[True,False]))
  self.assertEqual(result['status'],'identity_or_rights_changed');opener.open.assert_not_called()
 def test_worker_stdout_is_bounded_during_read(self):
  proc=mock.Mock();proc.stdin=io.BytesIO();proc.stdout=io.BytesIO(b'x'*100);proc.poll.return_value=0;proc.returncode=0
  with mock.patch.object(d,'MAX_PAGE',10),mock.patch.object(d.subprocess,'Popen',return_value=proc):
   result=d.run_one({'record_id':'manifest:000001'},'a'*64)
  self.assertEqual(result['status'],'worker_failed')
if __name__=='__main__':unittest.main()
