import importlib.util,json,os,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
spec=importlib.util.spec_from_file_location('modrinth_supplemental_candidates',ROOT/'tools/agent/modrinth_supplemental_candidates.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def item(n=1):return {'record_id':f'manifest:{n:06}','name':f'Mod {n}','research_list':'manifest','source_link':f'https://modrinth.com/mod/mod-{n}',
                       'project_id':None,'version_id':None,'lead_origin':'explicit_slug_lookup'}
def q(items):return {'schema':'eog-modrinth-supplemental/v1','items':items}
def receipt(value,status='captured'):
    attempt={'status':status,'reason':'rights_held'} if status=='deferred' else {'status':status,'record_id':value['record_id'],'project_id':'AbCd1234','version_id':'ZyXw9876'}
    return {'item':value,'attempts':[attempt]}


class Tests(unittest.TestCase):
    def setUp(self):
        base=ROOT/'.cache/agent';base.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='supplemental-candidate-test-',dir=base);self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.state=self.root/'state';self.source=self.root/'producer';self.state.mkdir();self.source.mkdir()
        for name,value in [('STATE',self.state),('SOURCE',self.source),('POLL',.05)]:
            p=patch.object(m,name,value);p.start();self.addCleanup(p.stop)
    def write_queue(self,queue):m.atomic(self.source/'queue.json',queue)
    def write_receipt(self,value,status='captured'):m.atomic(m.source_path(value),receipt(value,status))
    def stop_soon(self):
        timer=threading.Timer(.3,lambda:m.atomic(self.state/'stop.requested',{'requested':True}));timer.daemon=True;timer.start();self.addCleanup(timer.cancel)

    def test_untrusted_receipt_must_match_item_and_exact_ids(self):
        x=item();r=receipt(x)
        self.assertEqual(m.captured(r,x),{'record_id':x['record_id'],'project_id':'AbCd1234','version_id':'ZyXw9876'})
        r['item']=item(2);self.assertIsNone(m.captured(r,x))
        r=receipt(x);r['attempts'][-1]['version_id']='../../evil';self.assertIsNone(m.captured(r,x))
        pinned=dict(x,project_id='Different',version_id='ZyXw9876',lead_origin='catalog')
        self.assertIsNone(m.captured(receipt(pinned),pinned))
        self.assertIsNone(m.captured(receipt(x,'deferred'),x))

    def test_retry_overlay_change_once_preserving_other_deferrals(self):
        a,b=item(1),item(2);self.write_receipt(a);self.write_receipt(b,'deferred');calls=[]
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'input_changed_during_build'} if len(calls)==1 else {'status':'candidate_only'}
        for _ in range(3):self.assertEqual(m.scan(q([a,b]),0,call),'scanned')
        self.assertEqual(len(calls),2);self.assertEqual(m.read(m.result_path(a))['attempts'][-1]['status'],'candidate_only')
        self.assertFalse(m.result_path(b).exists());self.assertEqual(m.read(m.source_path(b))['attempts'][-1]['reason'],'rights_held')

    def test_prepared_lock_and_stale_progress_do_not_signal_completion(self):
        a=item();self.write_receipt(a);m.atomic(self.source/'progress.json',{'status':'queue_exhausted'})
        old=time.time_ns()-10_000_000_000
        os.utime(self.source/'progress.json',ns=(old,old));os.utime(m.source_path(a),ns=(old,old))
        self.write_queue(q([a]));(self.source/'worker.lock').write_bytes(b'0');self.stop_soon()
        self.assertEqual(m.work(q([a]),lambda _:self.fail('stale capture used')),'stopped')
        self.assertEqual(m.read(self.state/'progress.json')['counts']['producer_captured'],0)

    def test_queue_binding_changes_fail_closed(self):
        first=q([item()]);self.write_queue(first);m.atomic(self.state/'stop.requested',{'requested':True})
        self.assertEqual(m.work(first),'stopped');second=q([item(2)]);self.write_queue(second)
        with self.assertRaisesRegex(ValueError,'source_queue_changed'):m.work(second)

    @unittest.skipUnless(os.name=='nt','Windows interprocess lock')
    def test_real_producer_lock_and_final_scan(self):
        a,b=item(1),item(2);queue=q([a,b]);self.write_queue(queue);m.atomic(self.source/'progress.json',{'status':'running'})
        ready=self.root/'ready';script=self.root/'fixture.py'
        script.write_text('import json,os,sys,time\nsys.path.insert(0,'+repr(str(ROOT/'tools/agent'))+')\nimport nvidia_mcp\nbase='+repr(str(self.source))+'\nrows=json.loads('+repr(json.dumps([receipt(a),receipt(b,'deferred')]))+')\nwith nvidia_mcp.file_lock(os.path.join(base,"worker.lock"),wait=2):\n open('+repr(str(ready))+',"w").write("ready")\n time.sleep(.2)\n for r in rows:\n  p=os.path.join(base,"results",r["item"]["record_id"].replace(":","-")+".json")\n  os.makedirs(os.path.dirname(p),exist_ok=True)\n  t=p+".tmp"\n  open(t,"w").write(json.dumps(r))\n  os.replace(t,p)\n  time.sleep(.2)\n',encoding='utf8')
        proc=subprocess.Popen([sys.executable,str(script)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+5
            while not ready.exists() and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(ready.exists());calls=[]
            self.assertEqual(m.work(queue,lambda lead:(calls.append(lead) or {'status':'candidate_only'})),'producer_exited_final_scan_complete')
            self.assertEqual([x['record_id'] for x in calls],[a['record_id']])
            counts=m.read(self.state/'progress.json')['counts'];self.assertEqual((counts['candidate_only'],counts['producer_deferred']),(1,1))
        finally:
            if proc.poll() is None:proc.kill()
            proc.wait(timeout=5)

    def test_builder_subprocess_timeout_and_output_cap(self):
        script=self.root/'noisy.py';script.write_text('import sys\nsys.stdout.write("x"*200000)\nsys.stdout.flush()\n',encoding='utf8')
        lead={'record_id':'manifest:000001','project_id':'AbCd1234','version_id':'ZyXw9876'}
        with patch.object(m.candidates,'STATE',self.state),patch.object(m.candidates,'BUILDER',script):self.assertEqual(m.candidates.invoke(lead)['reason'],'worker_output_limit')
        script.write_text('import time\ntime.sleep(10)\n',encoding='utf8')
        with patch.object(m.candidates,'STATE',self.state),patch.object(m.candidates,'BUILDER',script),patch.object(m.candidates,'TIMEOUT',.2):self.assertEqual(m.candidates.invoke(lead)['reason'],'worker_timeout')
        (self.state/'stop.requested').write_text('{}',encoding='utf8')
        with patch.object(m.candidates,'STATE',self.state),patch.object(m.candidates,'BUILDER',script):self.assertEqual(m.candidates.invoke(lead)['reason'],'stop_requested')


    def test_scope_limit_deferral_retries_once_without_retrying_other_reasons(self):
        a=item();self.write_receipt(a);calls=[]
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'too_many_scope_labels'} if len(calls)==1 else {'status':'candidate_only'}
        for _ in range(3):m.scan(q([a]),0,call)
        self.assertEqual(len(calls),2)
        self.assertEqual(m.read(m.result_path(a))['attempts'][-1]['status'],'candidate_only')
        b=item(2);self.write_receipt(b);other=[]
        for _ in range(3):m.scan(q([b]),0,lambda _:(other.append(1) or {'status':'deferred','reason':'rights_held'}))
        self.assertEqual(len(other),1)
if __name__=='__main__':unittest.main()
