import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('github_readme_queue',ROOT/'tools/agent/github_readme_queue.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def source():return {'owner':'owner','repo':'repo','origin':'unconfirmed_related_finding_link','identity_scope':'related_source_only_original_identity_unconfirmed','supporting_findings':[]}
def item(n=1,src=None):return {'record_id':f'manifest:{n:06}','name':f'Mod {n}','research_list':'manifest','original_source_link':'','source':src,'deferred_reason':None if src else 'no_source'}


class Tests(unittest.TestCase):
    def setUp(self):
        parent=ROOT/'.cache/agent';parent.mkdir(parents=True,exist_ok=True);self.tmp=tempfile.TemporaryDirectory(prefix='github-readme-queue-test-',dir=parent);self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);self.state=root/'state';self.queue=root/'discovery.json';self.results=root/'results';self.results.mkdir()
        for obj,name,value in [(m,'STATE',self.state),(m.capture,'QUEUE',self.queue),(m.capture,'RESULTS',self.results)]:
            p=patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
    def write_discovery(self,rows):
        self.queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','records':rows}),encoding='utf8')
    def write_result(self,row,status='source_leads_only'):
        (self.results/(row['record_id'].replace(':','-')+'.json')).write_text(json.dumps({'record_id':row['record_id'],'status':status,'project':row['source']}),encoding='utf8')
    def prepared(self):
        a=item(1,source());self.write_discovery([a]);self.write_result(a);return m.prepare()

    def test_prepare_preserves_related_scope_and_deferrals(self):
        a,b,c=item(1,source()),item(2),item(3,source());self.write_discovery([a,b,c]);self.write_result(a);self.write_result(c,'source_unavailable')
        q=m.prepare();self.assertEqual(len(q['items']),3)
        self.assertEqual([x['deferred_reason'] for x in q['items']],[None,'discovery_deferred','discovery_source_unavailable'])
        self.assertEqual(q['items'][0]['discovery_item']['source']['identity_scope'],'related_source_only_original_identity_unconfirmed');m.validate(q)

    def test_result_and_queue_changes_fail_closed(self):
        q=self.prepared();job=q['items'][0]
        with patch.object(m.capture,'policy_digest',return_value='policy'),patch.object(m.capture,'guard'):
            m.current(q,job)
            self.write_result(job['discovery_item'],'source_partial')
            with self.assertRaisesRegex(ValueError,'discovery_result_changed'):m.current(q,job)
        self.write_discovery([item(2,source())])
        with self.assertRaisesRegex(ValueError,'discovery_queue_changed'):m.current(q,job)

    def test_retry_and_resume_are_bounded(self):
        q=self.prepared();calls=[]
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'provider_unavailable'} if len(calls)==1 else {'status':'captured_unverified_source','receipt':'fixture'}
        with patch.object(m,'current'):
            self.assertEqual(m.work(q,call),'queue_exhausted');self.assertEqual(m.work(q,call),'queue_exhausted')
        self.assertEqual(len(calls),2);rec=m.read(self.state/'results'/'manifest-000001.json')
        self.assertEqual([x['status'] for x in rec['attempts']],['deferred','captured_unverified_source'])

    def test_identity_change_during_capture_is_not_reported_as_captured(self):
        q=self.prepared()
        with patch.object(m,'current',side_effect=[None,ValueError('changed')]):
            self.assertEqual(m.work(q,lambda _:{'status':'captured_unverified_source'}),'queue_exhausted')
        rec=m.read(self.state/'results'/'manifest-000001.json')
        self.assertEqual(rec['attempts'][-1]['reason'],'discovery_identity_or_rights_changed')

    def test_stop_and_blocked_provider_are_not_retried(self):
        q=self.prepared();m.atomic(self.state/'stop.requested',{'requested':True})
        self.assertEqual(m.work(q,lambda _:self.fail('called despite stop')),'stopped')
        (self.state/'stop.requested').unlink();calls=[]
        with patch.object(m,'current'):
            self.assertEqual(m.work(q,lambda _:(calls.append(1) or {'status':'deferred','reason':'provider_blocked'})),'queue_exhausted')
        self.assertEqual(len(calls),1)

    def test_malformed_or_duplicate_job_is_rejected(self):
        q=self.prepared();q['items'].append(q['items'][0])
        with self.assertRaises(ValueError):m.validate(q)
        q['items'].pop();q['items'][0]['record_id']='../../bad'
        with self.assertRaises(ValueError):m.validate(q)

    def test_circuit_breaks_after_three_consecutive_provider_errors(self):
        rows=[item(i,source()) for i in range(1,5)];self.write_discovery(rows)
        for row in rows:self.write_result(row)
        q=m.prepare();calls=[]
        with patch.object(m,'current'):
            self.assertEqual(m.work(q,lambda _:(calls.append(1) or {'status':'deferred','reason':'provider_rate_limited'})),'circuit_breaker')
        self.assertEqual(len(calls),3)
        self.assertEqual(m.read(self.state/'progress.json')['status'],'circuit_breaker')

    def test_child_output_and_timeout_are_bounded(self):
        q=self.prepared();job=q['items'][0];script=Path(self.tmp.name)/'fixture.py'
        script.write_text('import sys\nsys.stdout.write("x"*200000)\nsys.stdout.flush()\n',encoding='utf8')
        with patch.object(m,'WORKER',script):self.assertEqual(m.invoke(job)['reason'],'worker_output_limit')
        script.write_text('import time\ntime.sleep(10)\n',encoding='utf8')
        with patch.object(m,'WORKER',script),patch.object(m,'TIMEOUT',.2):self.assertEqual(m.invoke(job)['reason'],'worker_timeout')


if __name__=='__main__':unittest.main()
