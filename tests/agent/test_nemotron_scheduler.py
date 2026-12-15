import contextlib,hashlib,importlib.util,io,json,tempfile,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('nemotron_scheduler',ROOT/'tools/agent/nemotron_scheduler.py')
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class SchedulerTests(unittest.TestCase):
 def test_slug_rejects_other_hosts_paths_and_queries(self):
  self.assertTrue(s.SLUG.fullmatch('https://modrinth.com/mod/some-mod'))
  self.assertTrue(s.SLUG.fullmatch('https://modrinth.com/mod/minecraft-1.21.1'))
  for slug in ('.abc','abc.','a..bc'): self.assertIsNone(s.SLUG.fullmatch('https://modrinth.com/mod/'+slug))
  for bad in ('http://modrinth.com/mod/some-mod','https://modrinth.com.evil.test/mod/some-mod','https://modrinth.com/mod/../a','https://modrinth.com/mod/a?key=x'):
   self.assertIsNone(s.SLUG.fullmatch(bad))
 def test_model_json_parsing_requires_object(self):
  self.assertEqual(s.extract_json('```json\n{"record_id":"manifest:000001"}\n```')['record_id'],'manifest:000001')
  self.assertIsNone(s.extract_json('[]')); self.assertIsNone(s.extract_json('{"bad":'))
 def test_held_record_does_not_fetch(self):
  item={'record_id':'manifest:000001','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=({'manifest:000001'},set())),mock.patch.object(s,'project_evidence') as fetch:
   self.assertEqual(s.analyze(item)['status'],'rights_held'); fetch.assert_not_called()
 def test_held_slug_does_not_fetch(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),{'example'})),mock.patch.object(s,'project_evidence') as fetch:
   self.assertEqual(s.analyze(item)['status'],'rights_held'); fetch.assert_not_called()
 def test_missing_source_never_calls_model(self):
  item={'record_id':'manifest:000002','source_link':'https://example.com/foo','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.nvidia_mcp,'query') as query:
   self.assertEqual(s.analyze(item)['status'],'needs_non_modrinth_source'); query.assert_not_called()
 def test_truncated_model_output_is_not_success(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  model={'ok':True,'finish_reason':'length','content':'{"record_id":"manifest:000002"}'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.discovery,'held_projects',return_value=set()),mock.patch.object(s,'project_evidence',return_value=({'status':'ok','url':'x'},None)),mock.patch.object(s.nvidia_mcp,'settings',return_value=['test']),mock.patch.object(s.nvidia_mcp,'query',return_value=model):
   result=s.analyze(item); self.assertEqual(result['status'],'invalid_or_truncated'); self.assertIn('unverified',result['limitations'][0])
 def test_resolved_held_project_alias_never_calls_model(self):
  item={'record_id':'manifest:000002','source_link':'https://modrinth.com/mod/example','name':'x'}
  with mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s,'held_records',return_value=(set(),set())),mock.patch.object(s.discovery,'held_projects',return_value={'heldId00'}),mock.patch.object(s,'get_json',return_value={'status':'ok','url':'x','data':{'id':'heldId00'}}),mock.patch.object(s.nvidia_mcp,'query') as query:
   self.assertEqual(s.analyze(item)['status'],'rights_held_alias'); query.assert_not_called()
 def test_worker_unicode_round_trip_on_cp1252_pipe(self):
  item={'record_id':'manifest:000001','name':'Caf\u00e9 \u2728'}
  raw=io.BytesIO(); output=io.TextIOWrapper(raw,encoding='cp1252',write_through=True)
  with mock.patch.object(s,'analyze',side_effect=lambda x:{'record_id':x['record_id'],'status':'reviewed_unverified','name':x['name']}):
   s.worker_main(io.StringIO(json.dumps(item,ensure_ascii=True)),output)
  self.assertEqual(json.loads(raw.getvalue().decode('ascii'))['name'],item['name'])
 def test_worker_exception_never_emits_message_or_loses_id(self):
  item={'record_id':'manifest:000001'}; output=io.StringIO()
  with mock.patch.object(s,'analyze',side_effect=RuntimeError('secret-exception-text')):
   s.worker_main(io.StringIO(json.dumps(item)),output)
  result=json.loads(output.getvalue()); self.assertEqual(result['record_id'],item['record_id'])
  self.assertEqual(result['error_category'],'RuntimeError'); self.assertNotIn('secret-exception-text',output.getvalue())
 def test_real_worker_subprocess_accepts_unicode_input(self):
  result=s.run_one({'record_id':'manifest:000001','name':'Caf\u00e9 \u2728','source_link':'https://example.com/test'})
  self.assertEqual(result['record_id'],'manifest:000001')
  self.assertEqual(result['status'],'needs_non_modrinth_source')
 def test_atomic_write(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   path=Path(d)/'x.json'; s.atomic(path,{'n':1}); s.atomic(path,{'n':2}); self.assertEqual(json.loads(path.read_text())['n'],2)

class EnrichmentTests(unittest.TestCase):
 def test_missing_source_and_artifact_does_not_call_model(self):
  import nemotron_evidence as ev
  with mock.patch.object(s,'queue_identity_matches',return_value=True), tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, mock.patch.object(s,'RUN_DIR',Path(d)), mock.patch.object(ev,'gather',return_value={'status':'partial_static_evidence','source_excerpts':[],'artifacts':[]}), mock.patch.object(s.nvidia_mcp,'query') as query:
   result=s.analyze_enriched({'record_id':'manifest:000001','name':'example'})
   self.assertEqual(result['status'],'needs_source_or_artifact'); query.assert_not_called()
 def test_held_record_is_not_sent_to_model(self):
  import nemotron_evidence as ev
  with mock.patch.object(s,'queue_identity_matches',return_value=True), mock.patch.object(ev,'gather',return_value={'status':'rights_held'}),mock.patch.object(s.nvidia_mcp,'query') as query:
   result=s.analyze_enriched({'record_id':'manifest:000001','name':'example'})
   self.assertEqual(result['status'],'rights_held'); query.assert_not_called()
 def test_source_excerpt_and_static_audit_are_passed_as_untrusted_data(self):
  import nemotron_evidence as ev
  data={'status':'partial_static_evidence','source_excerpts':[{'status':'fetched_unverified_source_excerpt','source_url':'https://github.com/a/b','excerpt':{'title':'example'}}], 'artifacts':[{'status':'reused_static_outer_audit','artifact_sha256':'a'*64,'source_url':'https://example.com/mod.jar'}]}
  answer={'ok':True,'finish_reason':'stop','content':'{"record_id":"manifest:000001"}','model':'mock'}
  with mock.patch.object(s,'queue_identity_matches',return_value=True), tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, mock.patch.object(s,'RUN_DIR',Path(d)),mock.patch.object(ev,'gather',return_value=data),mock.patch.object(s.nvidia_mcp,'settings',return_value=['dummy']),mock.patch.object(s.nvidia_mcp,'query',return_value=answer) as query:
   result=s.analyze_enriched({'record_id':'manifest:000001','name':'example'})
   self.assertEqual(result['status'],'reviewed_unverified'); prompt=query.call_args.args[0]['prompt']
   self.assertIn('https://github.com/a/b',prompt); self.assertIn('reused_static_outer_audit',prompt); self.assertIn('untrusted',prompt)
 def test_model_result_with_wrong_id_is_not_accepted(self):
  import nemotron_evidence as ev
  data={'status':'partial_static_evidence','source_excerpts':[{'status':'fetched_unverified_source_excerpt','source_url':'https://github.com/a/b'}],'artifacts':[]}
  answer={'ok':True,'finish_reason':'stop','content':'{"record_id":"manifest:999999"}'}
  with mock.patch.object(s,'queue_identity_matches',return_value=True), tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, mock.patch.object(s,'RUN_DIR',Path(d)),mock.patch.object(ev,'gather',return_value=data),mock.patch.object(s.nvidia_mcp,'settings',return_value=['dummy']),mock.patch.object(s.nvidia_mcp,'query',return_value=answer):
   self.assertEqual(s.analyze_enriched({'record_id':'manifest:000001','name':'example'})['status'],'invalid_or_truncated')

class DeferredPassTests(unittest.TestCase):
 def test_prior_provider_held_alias_is_not_sent(self):
  import nemotron_evidence as ev
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   base=Path(d); (base/'results').mkdir(); (base/'results/manifest-000001.json').write_text(json.dumps({'record_id':'manifest:000001','source':{'project':{'status':'ok','evidence':{'id':'Held0001'}}}}),encoding='utf-8')
   (base/'queue.json').write_text(json.dumps({'records':[{'record_id':'manifest:000001','name':'x','source_link':None,'research_list':None}]}),encoding='utf-8')
   with mock.patch.object(s,'queue_identity_matches',return_value=True),mock.patch.object(s,'RUN_DIR',base),mock.patch.object(ev,'gather',return_value={'status':'partial_static_evidence','source_excerpts':[],'artifacts':[]}),mock.patch.object(s,'read_rows',return_value=[]),mock.patch.object(s.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(s.discovery,'held_projects',return_value={'Held0001'}),mock.patch.object(s.nvidia_mcp,'query') as query:
    self.assertEqual(s.analyze_enriched({'record_id':'manifest:000001','name':'x'})['status'],'needs_source_or_artifact'); query.assert_not_called()
 def test_enrichment_retries_rate_deferred_once_and_preserves_history(self):
  digest=hashlib.sha256((ROOT/'docs/research/research-findings.jsonl').read_bytes()).hexdigest()
  queue={'source_sha256':digest,'records':[{'record_id':'manifest:000001','name':'x','source_link':'','research_list':'manifest'}]}; calls=[]
  def fake(item):
   calls.append(item.copy()); status='fetched_unverified_source_excerpt' if item.get('_wait_sources') else 'provider_rate_deferred'
   return {'record_id':item['record_id'],'status':'reviewed_unverified','evidence':{'source_excerpts':[{'status':status}]}}
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   base=Path(d)
   with mock.patch.object(s,'RUN_DIR',base),mock.patch.object(s,'RESULTS',base/'results'),mock.patch.object(s,'PROGRESS',base/'progress.json'),mock.patch.object(s,'STOP',base/'stop.requested'),mock.patch.object(s,'make_queue',return_value=queue),mock.patch.object(s.nvidia_mcp,'settings',return_value=['dummy']),mock.patch.object(s.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(s,'run_one',side_effect=fake):
    self.assertEqual(s.main(enrich=True),0)
    saved=json.loads((base/'enriched-results/manifest-000001.json').read_text(encoding='utf-8'))
    self.assertEqual(saved['attempt_count'],2); self.assertTrue((base/'enriched-history/manifest-000001-attempt-1.json').exists())
    self.assertEqual(len(calls),2); self.assertTrue(calls[1]['_wait_sources'])
    self.assertEqual(json.loads((base/'progress-enriched.json').read_text(encoding='utf-8'))['phase'],'provider_retry')

class RetryPreservationTests(unittest.TestCase):
 def test_retry_preserves_earlier_success_and_model_output(self):
  old={'model_output':'prior-review','evidence':{'source_excerpts':[{'source_url':'https://github.com/a/b','status':'fetched_unverified_source_excerpt','excerpt':{'title':'old'}}], 'artifacts':[{'status':'reused_static_outer_audit','artifact_sha256':'a'*64}]}}
  retry={'status':'nvidia_failed','evidence':{'source_excerpts':[{'source_url':'https://github.com/a/b','status':'provider_rate_deferred'}],'artifacts':[]}}
  result=s.preserve_source_evidence(old,retry)
  self.assertEqual(result['evidence']['source_excerpts'][0]['status'],'provider_rate_deferred')
  self.assertTrue(result['prior_evidence_preserved_in_history'])
  self.assertTrue(result['prior_evidence_requires_rights_recheck'])
  self.assertNotIn('previous_unverified_review',result)
 def test_failed_model_after_provider_retry_keeps_distinct_retry_budget(self):
  digest=hashlib.sha256((ROOT/'docs/research/research-findings.jsonl').read_bytes()).hexdigest(); queue={'source_sha256':digest,'records':[{'record_id':'manifest:000001','name':'x','source_link':'','research_list':'manifest'}]}
  def fake(item):
   if item.get('_wait_sources'): return {'record_id':item['record_id'],'status':'nvidia_failed','evidence':{'source_excerpts':[{'source_url':'https://github.com/a/b','status':'fetched_unverified_source_excerpt'}]}}
   if not (s.RESULTS/'manifest-000001.json').exists(): return {'record_id':item['record_id'],'status':'reviewed_unverified','model_output':'old','evidence':{'source_excerpts':[{'source_url':'https://github.com/a/b','status':'provider_rate_deferred'}]}}
   return {'record_id':item['record_id'],'status':'reviewed_unverified','model_output':'new','evidence':{'source_excerpts':[]}}
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   base=Path(d)
   with mock.patch.object(s,'RUN_DIR',base),mock.patch.object(s,'RESULTS',base/'results'),mock.patch.object(s,'PROGRESS',base/'progress.json'),mock.patch.object(s,'STOP',base/'stop.requested'),mock.patch.object(s,'make_queue',return_value=queue),mock.patch.object(s.nvidia_mcp,'settings',return_value=['dummy']),mock.patch.object(s.nvidia_mcp,'file_lock',return_value=contextlib.nullcontext()),mock.patch.object(s,'run_one',side_effect=fake):
    self.assertEqual(s.main(enrich=True),0)
    final=json.loads((base/'enriched-results/manifest-000001.json').read_text(encoding='utf-8'))
    self.assertEqual(final['provider_retry_count'],1); self.assertEqual(final['failure_retry_count'],1); self.assertEqual(final['attempt_count'],3)

class QueueIdentityTests(unittest.TestCase):
 def test_changed_live_identity_stops_before_source_and_model(self):
  import nemotron_evidence as ev
  item={'record_id':'manifest:000001','name':'old','source_link':'https://modrinth.com/mod/old','research_list':'manifest'}
  live={'record_id':'manifest:000001','name':'new','source_link':'https://modrinth.com/mod/new','research_list':'manifest'}
  with mock.patch.object(s,'read_rows',return_value=[live]),mock.patch.object(ev,'gather') as gather,mock.patch.object(s.nvidia_mcp,'query') as query:
   self.assertEqual(s.analyze_enriched(item)['status'],'queue_identity_changed'); gather.assert_not_called(); query.assert_not_called()

if __name__=='__main__': unittest.main()
