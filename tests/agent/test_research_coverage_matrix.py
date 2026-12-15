import csv, hashlib, importlib.util, io, json, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('research_coverage_matrix',ROOT/'tools/agent/research_coverage_matrix.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class CoverageMatrixTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  (self.root/'docs/spec/csv').mkdir(parents=True);(self.root/'docs/research').mkdir(parents=True)
  self.subjects={'manifest':[('Sample','https://modrinth.com/mod/sample'),('Held','https://modrinth.com/mod/held')],
                 'excluded':[('Sample','https://modrinth.com/mod/other')],'reserve':[('Alias','https://modrinth.com/mod/alias')]}
  self.tables={}
  for key,filename in m.mod_index.INPUTS.items():
   s=io.StringIO(newline='');writer=csv.writer(s,lineterminator='\n');writer.writerow(['Mod','Link'])
   for name,url in self.subjects.get(key,[]):writer.writerow([name,url])
   raw=s.getvalue().encode();path=self.root/'docs/spec/csv'/filename;path.write_bytes(raw)
   self.tables[key]={'path':'docs/spec/csv/'+filename,'sha256_lf_canonical':m.canonical_sha(raw)}
  self.ids=['manifest:000001','manifest:000002','excluded:000001','reserve:000001']
  finding={'field':'features','summary':'untrusted text','scope':'source claim','source_url':'https://example.org','attempt_id':'a','observed_at':'2026-12-15T00:00:00Z'}
  runtime={'field':'runtime_test','summary':'untrusted text','scope':'source claim','source_url':'https://example.org','attempt_id':'a','observed_at':'2026-12-15T00:00:00Z'}
  attempt={'attempt_id':'a','method':'fixture','target':'https://example.org','observed_at':'2026-12-15T00:00:00Z','outcome':'success','evidence':'fixture'}
  self.research=[{'record_id':rid,'status':'in_progress','attempts':[attempt],'findings':[finding,runtime] if rid==self.ids[0] else []} for rid in self.ids]
  self.research_raw=self.jsonl(self.research);self.write('research-findings.jsonl',self.research_raw)
  self.policy={'schema':'eog-artifact-rights-hold/v1','record_ids':['manifest:000002'],'sha256':['a'*64],'reason':'fixture'}
  self.policy_raw=json.dumps(self.policy).encode();self.write('artifact-rights-hold.json',self.policy_raw)
  def candidate(rid,sha,pid):return {'record_id':rid,'sha256':sha,'source_url':'https://api.modrinth.com/maven/maven/modrinth/'+pid+'/Vers1234/file.jar'}
  self.catalog=self.jsonl([candidate('manifest:000001','b'*64,'Samp1234'),candidate('manifest:000002','a'*64,'Held1234'),candidate('reserve:000001','a'*64,'Held1234'),candidate('excluded:000001','c'*64,'Othr1234')]);self.backlog=b''
  self.write('artifact-catalog.jsonl',self.catalog);self.write('artifact-acquisition-backlog.jsonl',self.backlog)
  self.index=[]
  for group,values in self.subjects.items():
   for i,(name,url) in enumerate(values,1):
    rid=group+':'+str(i).zfill(6);research=next(r for r in self.research if r['record_id']==rid)
    flags={'exact_name_record_ids':['excluded:000001','manifest:000001'] if name=='Sample' else [],'casefold_name_record_ids':[]}
    self.index.append({'record_id':rid,'name':name,'research_list':group,'list_entry':{'fields':{'Link':url}},'identity_ambiguity':flags,
      'fresh_research':{'status':research['status'],'attempts':research['attempts'],'findings':research['findings']}})
  self.write('mod-index.jsonl',self.jsonl(self.index))
  self.metadata={'schema':'eog-mod-research-index/v1','output_records':len(self.ids),'source_tables':self.tables,'research_overlay':{'sha256_lf_canonical':m.canonical_sha(self.research_raw)}}
  self.write('mod-index.sources.json',json.dumps(self.metadata).encode())
  head={'type':'coverage',**{key+'_sha256_lf_canonical':m.canonical_sha(data) for key,data in [('research',self.research_raw),('policy',self.policy_raw),('catalog',self.catalog),('backlog',self.backlog)]}}
  self.coverage=[head]+[{'type':'record','record_id':rid,'status':'verified_source_linked_candidate'} for rid in self.ids]
  self.write('artifact-cache-coverage.jsonl',self.jsonl(self.coverage))
  self.queue=self.root/'.cache/agent/modrinth-source-queue/results';self.queue.mkdir(parents=True)
  self.queue_item={'record_id':self.ids[0],'name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample'}
  (self.queue/'manifest-000001.json').write_text(json.dumps({'item':self.queue_item,'attempts':[{'status':'captured'}]}))
  (self.queue/'manifest-000002.json').write_text('held data must not be inspected')
 def write(self,name,raw):(self.root/'docs/research'/name).write_bytes(raw)
 @staticmethod
 def jsonl(rows):return b''.join((json.dumps(row,sort_keys=True)+'\n').encode() for row in rows)
 def change_link(self,rid,url):
  group,n=rid.split(':');n=int(n);name,_=self.subjects[group][n-1];self.subjects[group][n-1]=(name,url)
  s=io.StringIO(newline='');writer=csv.writer(s,lineterminator='\n');writer.writerow(['Mod','Link']);writer.writerows(self.subjects[group])
  raw=s.getvalue().encode();(self.root/'docs/spec/csv'/m.mod_index.INPUTS[group]).write_bytes(raw);self.tables[group]['sha256_lf_canonical']=m.canonical_sha(raw)
  next(r for r in self.index if r['record_id']==rid)['list_entry']['fields']['Link']=url
  self.write('mod-index.jsonl',self.jsonl(self.index));self.write('mod-index.sources.json',json.dumps(self.metadata).encode())
 def test_same_original_modrinth_slug_alias_is_held_before_any_queue_read(self):
  self.change_link('excluded:000001','https://modrinth.com/mod/HELD')
  (self.queue/'excluded-000001.json').write_text('held queue content must never be inspected')
  with mock.patch.object(m,'queue_status',wraps=m.queue_status) as queue_reader:rows,_=m.generate(self.root)
  row=next(r for r in rows if r['record_id']=='excluded:000001');self.assertEqual(row['rights_state'],'held_or_known_project_or_hash_alias')
  self.assertEqual(row['queue_results']['primary_capture']['state'],'rights_held_not_inspected')
  self.assertTrue(all(call.args[3]['record_id']!='excluded:000001' for call in queue_reader.call_args_list))
 def test_distinct_slug_with_same_provider_project_id_is_held(self):
  rows=list(m.lines(self.catalog));row=next(r for r in rows if r['record_id']=='excluded:000001');row['source_url']=row['source_url'].replace('Othr1234','Held1234')
  self.catalog=self.jsonl(rows);self.write('artifact-catalog.jsonl',self.catalog)
  with mock.patch.object(m,'queue_status',wraps=m.queue_status) as queue_reader:matrix,_=m.generate(self.root)
  row=next(r for r in matrix if r['record_id']=='excluded:000001');self.assertEqual(row['rights_state'],'held_or_known_project_or_hash_alias')
  self.assertTrue(all(call.args[3]['record_id']!='excluded:000001' for call in queue_reader.call_args_list))
 def test_research_provider_project_id_alias_is_held(self):
  rows=list(m.lines(self.catalog));self.catalog=self.jsonl([r for r in rows if r['record_id']!='excluded:000001']);self.write('artifact-catalog.jsonl',self.catalog)
  row=next(r for r in self.research if r['record_id']=='excluded:000001')
  row['findings'].append({'field':'provider_excluded_candidate_metadata','source_url':'https://api.modrinth.com/v2/project/other/version?fixture=1','summary':'project ID Held1234'})
  index=next(r for r in self.index if r['record_id']=='excluded:000001');index['fresh_research']['findings']=row['findings']
  self.research_raw=self.jsonl(self.research);self.write('research-findings.jsonl',self.research_raw);self.write('mod-index.jsonl',self.jsonl(self.index))
  self.metadata['research_overlay']['sha256_lf_canonical']=m.canonical_sha(self.research_raw);self.write('mod-index.sources.json',json.dumps(self.metadata).encode())
  with mock.patch.object(m,'queue_status',wraps=m.queue_status) as queue_reader:matrix,_=m.generate(self.root)
  row=next(r for r in matrix if r['record_id']=='excluded:000001');self.assertEqual(row['rights_state'],'held_or_known_project_or_hash_alias')
  self.assertTrue(all(call.args[3]['record_id']!='excluded:000001' for call in queue_reader.call_args_list))
 def test_unresolved_held_project_or_candidate_mapping_blocks_queue_reads(self):
  rows=list(m.lines(self.catalog))
  for row in rows:
   if row['record_id'] in ('manifest:000002','reserve:000001'):row.pop('source_url',None)
  self.catalog=self.jsonl(rows);self.write('artifact-catalog.jsonl',self.catalog)
  with mock.patch.object(m,'queue_status',wraps=m.queue_status) as queue_reader:matrix,summary=m.generate(self.root)
  row=next(r for r in matrix if r['record_id']=='manifest:000001');self.assertEqual(row['queue_results']['primary_capture']['state'],'provider_alias_unresolved_not_inspected')
  self.assertIn('manifest:000002',summary['unresolved_held_provider_record_ids']);queue_reader.assert_not_called()
 def test_ambiguous_held_project_mapping_blocks_all_modrinth_queue_reads(self):
  rows=list(m.lines(self.catalog));rows.append({'record_id':'manifest:000002','sha256':'d'*64,'source_url':'https://api.modrinth.com/maven/maven/modrinth/More1234/Vers1234/another.jar'})
  self.catalog=self.jsonl(rows);self.write('artifact-catalog.jsonl',self.catalog)
  with mock.patch.object(m,'queue_status',wraps=m.queue_status) as reader:matrix,summary=m.generate(self.root)
  self.assertIn('manifest:000002',summary['unresolved_held_provider_record_ids']);self.assertEqual(next(r for r in matrix if r['record_id']==self.ids[0])['rights_state'],'not_directly_held_alias_unknown');reader.assert_not_called()
 def test_nonstandard_provider_port_is_not_used_as_project_identity(self):
  self.assertIsNone(m.source_project_id('https://api.modrinth.com:444/maven/maven/modrinth/Held1234/Vers1234/file.jar'))
 def test_eight_character_slug_is_not_assumed_to_be_a_project_id(self):
  subject={'manifest:000001':{'source_link':'https://modrinth.com/mod/same1234'}}
  research=self.jsonl([{'record_id':'manifest:000001','findings':[{'field':'provider_project_discovery_profile','source_url':'https://api.modrinth.com/v2/project/same1234'}]}])
  self.assertEqual(m.project_aliases(subject,b'',b'',research)['manifest:000001'],set())
 def test_all_identities_preserved_holds_aliases_ambiguity_and_unknowns(self):
  rows,summary=m.generate(self.root);byid={r['record_id']:r for r in rows}
  self.assertEqual(set(byid),set(self.ids));self.assertEqual(summary['record_count'],4);self.assertEqual(summary['rights_held_or_alias_count'],2)
  self.assertEqual(byid['manifest:000001']['identity_ambiguity']['exact_name_record_ids'],['excluded:000001','manifest:000001'])
  self.assertEqual(byid['manifest:000002']['rights_state'],'held_or_known_project_or_hash_alias');self.assertEqual(byid['reserve:000001']['rights_state'],'held_or_known_project_or_hash_alias')
  self.assertEqual(byid['manifest:000002']['queue_results']['primary_capture']['state'],'rights_held_not_inspected')
  sample=byid['manifest:000001'];self.assertEqual(sample['categories']['features_and_mechanics']['state'],'index_marker_present_unverified')
  self.assertEqual(sample['categories']['runtime_behavior_and_tests']['state'],'unknown');self.assertEqual(sample['runtime_behavior'],'unknown');self.assertEqual(sample['compatibility'],'unknown');self.assertEqual(sample['research_completion'],'not_assessed')
  self.assertEqual(sample['queue_results']['primary_capture']['status'],'captured')
  self.assertNotIn('untrusted text',json.dumps(rows))
 def test_current_artifact_report_held_alias_is_not_inspected(self):
  self.coverage[0]['held_alias_record_ids']=['excluded:000001'];self.write('artifact-cache-coverage.jsonl',self.jsonl(self.coverage))
  (self.queue/'excluded-000001.json').write_text('held result should never be inspected')
  rows,summary=m.generate(self.root);row=next(r for r in rows if r['record_id']=='excluded:000001')
  self.assertEqual(row['rights_state'],'held_or_known_project_or_hash_alias');self.assertEqual(row['queue_results']['primary_capture']['state'],'rights_held_not_inspected');self.assertEqual(summary['rights_held_or_alias_count'],3)
 def test_stale_historical_report_hold_is_not_silently_released(self):
  self.coverage[0]['held_alias_record_ids']=['excluded:000001'];self.coverage[0]['policy_sha256_lf_canonical']='f'*64
  self.write('artifact-cache-coverage.jsonl',self.jsonl(self.coverage));rows,summary=m.generate(self.root)
  row=next(r for r in rows if r['record_id']=='excluded:000001');self.assertEqual(row['rights_state'],'previous_report_hold_not_rechecked')
  self.assertEqual(row['queue_results']['primary_capture']['state'],'rights_held_not_inspected');self.assertEqual(summary['historical_hold_unverified_count'],1)
 def test_research_stale_report_retains_current_rights_alias(self):
  self.coverage[0]['held_alias_record_ids']=['excluded:000001'];self.coverage[0]['research_sha256_lf_canonical']='f'*64
  self.write('artifact-cache-coverage.jsonl',self.jsonl(self.coverage));rows,summary=m.generate(self.root)
  row=next(r for r in rows if r['record_id']=='excluded:000001');self.assertEqual(row['rights_state'],'held_or_known_project_or_hash_alias')
  self.assertEqual(row['queue_results']['primary_capture']['state'],'rights_held_not_inspected');self.assertEqual(summary['historical_hold_unverified_count'],0)
 def test_repeated_generation_is_deterministic_and_never_writes_inputs(self):
  before={p.name:p.read_bytes() for p in (self.root/'docs/research').iterdir()};first=m.generate(self.root);second=m.generate(self.root)
  self.assertEqual(first,second);self.assertEqual(before,{p.name:p.read_bytes() for p in (self.root/'docs/research').iterdir()})
 def test_stale_artifact_report_is_unknown_not_cached_candidate(self):
  self.coverage[0]['research_sha256_lf_canonical']='f'*64;self.write('artifact-cache-coverage.jsonl',self.jsonl(self.coverage))
  rows,summary=m.generate(self.root);self.assertFalse(summary['artifact_report_current'])
  self.assertEqual(next(x for x in rows if x['record_id']=='manifest:000001')['artifact_report']['state'],'unknown_stale_report')
 def test_index_or_source_drift_fails_closed(self):
  self.write('research-findings.jsonl',self.research_raw+b' ')
  with self.assertRaisesRegex(ValueError,'index_research_snapshot_stale'):m.generate(self.root)
 def test_duplicate_or_missing_list_identity_fails_closed(self):
  self.write('mod-index.jsonl',self.jsonl(self.index[:-1]))
  with self.assertRaisesRegex(ValueError,'index_identity_set_incomplete'):m.generate(self.root)
  self.write('mod-index.jsonl',self.jsonl(self.index+[self.index[0]]))
  with self.assertRaisesRegex(ValueError,'index_identity_mismatch'):m.generate(self.root)
 def test_research_state_mismatch_fails_closed(self):
  self.index[0]['fresh_research']['status']='researched';self.write('mod-index.jsonl',self.jsonl(self.index))
  with self.assertRaisesRegex(ValueError,'index_research_row_stale'):m.generate(self.root)
 def test_mismatched_queue_record_is_unknown_not_observed(self):
  path=self.queue/'manifest-000001.json';path.write_text(json.dumps({'item':dict(self.queue_item,name='Wrong'),'attempts':[{'status':'captured'}]}))
  rows,_=m.generate(self.root);sample=next(r for r in rows if r['record_id']==self.ids[0])
  self.assertEqual(sample['queue_results']['primary_capture']['state'],'invalid_or_identity_mismatch')
 def test_report_writes_only_immutable_cache_and_is_idempotent(self):
  rows,summary=m.generate(self.root);output=self.root/'.cache/agent/research-coverage'
  with mock.patch.object(m,'OUTPUT',output):
   first=m.write_report(rows,summary);second=m.write_report(rows,summary)
  self.assertEqual(first,second);path=ROOT/first['report'];self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),first['report_sha256']);self.assertEqual(len(path.read_text().splitlines()),4)
 def test_queue_and_output_limits_do_not_imply_completion(self):
  with mock.patch.object(m,'MAX_QUEUE_TOTAL',0):rows,summary=m.generate(self.root)
  row=next(r for r in rows if r['record_id']==self.ids[0]);self.assertEqual(row['queue_results']['primary_capture']['state'],'not_inspected_budget');self.assertEqual(row['research_completion'],'not_assessed')
  with mock.patch.object(m,'MAX_OUTPUT',20),mock.patch.object(m,'OUTPUT',self.root/'.cache/agent/research-coverage'):
   with self.assertRaisesRegex(ValueError,'report_too_large'):m.write_report(rows,summary)

if __name__=='__main__':unittest.main()
