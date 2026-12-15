import contextlib, importlib.util, json, os, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])))
spec = importlib.util.spec_from_file_location('modrinth_candidate_queue', ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/'modrinth_candidate_queue.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


def item(n=1):
    return {'record_id':f'manifest:{n:06}', 'name':f'Mod {n}', 'research_list':'manifest',
            'source_link':f'https://modrinth.com/mod/mod-{n}', 'project_id':'AbCd1234', 'version_id':'AbCd5678',
            'scope':'untrusted_saved_ids_candidate_only_not_mod_selection', 'deferred_reason':None}


def q(items): return {'schema':'eog-modrinth-source-queue/v1', 'items':items}
def receipt(value): return {'item':value, 'attempts':[{'status':'captured', 'reason':None}]}
def ok(): return {'status':'candidate_only', 'candidate':'fixture'}


class CandidateQueueTests(unittest.TestCase):
    def setUp(self):
        base=ROOT/'.cache/agent'; base.mkdir(parents=True, exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(prefix='candidate-queue-test-',dir=base); self.addCleanup(self.temp.cleanup)
        self.testroot=Path(self.temp.name); self.state=self.testroot/'state'; self.capture=self.testroot/'capture'
        self.state.mkdir(); self.capture.mkdir()
        gate={'statuses':{'manifest:%06d'%i:'allowed' for i in range(1,20)},'held_keys':[],
              'project_candidates':{'manifest:%06d'%i:['modrinth:abcd1234'] for i in range(1,20)}}
        for obj,name,value in [(module.state_gate,'hold',lambda **kw:contextlib.nullcontext()),(module.rights,'guarded_metadata',lambda root:contextlib.nullcontext(gate)),(module.rights,'check_unchanged',lambda *args:None)]:
            p=patch.object(obj,name,side_effect=value);p.start();self.addCleanup(p.stop)
        self.gate=gate
        for name,value in [('STATE',self.state),('CAPTURE_STATE',self.capture),('POLL_SECONDS',0.05)]:
            p=patch.object(module,name,value);p.start();self.addCleanup(p.stop)

    def capture_result(self,value):
        module.atomic(self.capture/'results'/(value['record_id'].replace(':','-')+'.json'),receipt(value))

    def write_queue(self,value): module.atomic(self.capture/'queue.json',value)

    def stop_soon(self):
        timer=threading.Timer(.3,lambda:module.atomic(self.state/'stop.requested',{'requested':True}))
        timer.daemon=True; timer.start(); self.addCleanup(timer.cancel)

    def test_only_captured_exact_item_is_processed(self):
        first,second=item(1),item(2); self.capture_result(first)
        # A mismatched item must never be interpreted as a completed capture.
        module.atomic(self.capture/'results'/'manifest-000002.json',receipt(first)); calls=[]
        self.assertEqual(module.scan(q([first,second]),lambda i:(calls.append(i['record_id']) or ok())),'scanned')
        self.assertEqual(calls,['manifest:000001'])
        self.assertEqual(module.read(self.state/'progress.json')['counts']['candidate_only'],1)

    def test_changed_overlay_is_retried_once_other_deferrals_are_not(self):
        first=item(); self.capture_result(first); calls=[]
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'input_changed_during_build'} if len(calls)==1 else ok()
        module.scan(q([first]),call); module.scan(q([first]),call); module.scan(q([first]),call)
        self.assertEqual(len(calls),2)
        self.assertEqual(module.read(module.result_path(first))['guarded_work']['builds'][-1]['outcome']['status'],'candidate_only')
        other=item(2); self.capture_result(other); rejected=[]
        def denied(_): rejected.append(1); return {'status':'deferred','reason':'rights_held'}
        module.scan(q([other]),denied); module.scan(q([other]),denied)
        self.assertEqual(len(rejected),1)

    def test_prepared_unlocked_lock_is_not_treated_as_started(self):
        self.write_queue(q([]))
        (self.capture/'worker.lock').write_bytes(b'0')
        self.stop_soon()
        self.assertEqual(module.work(q([]),call=lambda _:self.fail('unexpected build')),'stopped')

    def test_stale_progress_and_receipt_are_not_used_for_new_queue(self):
        value=item(); self.capture_result(value)
        module.atomic(self.capture/'progress.json',{'status':'queue_exhausted'})
        old=time.time_ns()-10_000_000_000
        os.utime(self.capture/'progress.json',ns=(old,old)); os.utime(self.capture/'results'/'manifest-000001.json',ns=(old,old))
        self.write_queue(q([value])); (self.capture/'worker.lock').write_bytes(b'0')
        self.stop_soon()
        self.assertEqual(module.work(q([value]),call=lambda _:self.fail('stale receipt used')),'stopped')
        self.assertEqual(module.read(self.state/'progress.json')['counts']['source_captured'],0)

    def test_changed_queue_fingerprint_fails_closed(self):
        original=q([item()]); self.write_queue(original)
        module.atomic(self.state/'stop.requested',{'requested':True})
        self.assertEqual(module.work(original),'stopped')
        replacement=q([item(2)]); self.write_queue(replacement)
        with self.assertRaisesRegex(ValueError,'capture_queue_changed'): module.work(replacement)

    @unittest.skipUnless(os.name=='nt','Windows interprocess lock')
    def test_actual_capture_lock_liveness_and_final_scan(self):
        a,b=item(1),item(2); ready=self.testroot/'ready'; lock=self.capture/'worker.lock'
        self.write_queue(q([a,b]))
        module.atomic(self.capture/'progress.json',{'status':'running'})
        script=self.testroot/'capture_fixture.py'
        script.write_text('import json,os,sys,time\nsys.path.insert(0,'+repr(str(ROOT/'tools/agent'))+')\nimport nvidia_mcp\nbase='+repr(str(self.capture))+'\nrows=json.loads('+repr(json.dumps([a,b]))+')\nwith nvidia_mcp.file_lock(os.path.join(base,"worker.lock"),wait=2):\n open('+repr(str(ready))+',"w").write("ready")\n time.sleep(.2)\n for row in rows:\n  p=os.path.join(base,"results",row["record_id"].replace(":","-")+".json")\n  os.makedirs(os.path.dirname(p),exist_ok=True)\n  t=p+".tmp"\n  open(t,"w").write(json.dumps({"item":row,"attempts":[{"status":"captured"}]}))\n  os.replace(t,p)\n  time.sleep(.2)\n',encoding='utf8')
        proc=subprocess.Popen([sys.executable,str(script)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+5
            while not ready.exists() and time.monotonic()<deadline: time.sleep(.02)
            self.assertTrue(ready.exists()); calls=[]
            self.assertEqual(module.work(q([a,b]),call=lambda value:(calls.append(value['record_id']) or ok())),'capture_exited_final_scan_complete')
            self.assertEqual(sorted(calls),['manifest:000001','manifest:000002'])
            self.assertEqual(module.read(self.state/'progress.json')['counts']['candidate_only'],2)
        finally:
            if proc.poll() is None: proc.kill()
            proc.wait(timeout=5)

    def test_output_and_process_are_bounded(self):
        script=self.testroot/'fixture.py'; script.write_text('import sys\nsys.stdout.write("x"*200000)\nsys.stdout.flush()\n',encoding='utf8')
        with patch.object(module,'BUILDER',script): self.assertEqual(module.invoke(item())['reason'],'worker_output_limit')
        script.write_text('import time\ntime.sleep(10)\n',encoding='utf8')
        with patch.object(module,'BUILDER',script),patch.object(module,'TIMEOUT',.2): self.assertEqual(module.invoke(item())['reason'],'worker_timeout')

    def test_stop_prevents_any_build(self):
        self.write_queue(q([item()])); self.capture_result(item()); module.atomic(self.state/'stop.requested',{'requested':True})
        self.assertEqual(module.work(q([item()]),call=lambda _:self.fail('unexpected build')),'stopped')


    def test_held_and_unverified_receipts_never_read(self):
        first,second=item(1),item(2);self.capture_result(first);self.capture_result(second)
        self.gate['statuses'][first['record_id']]='held';self.gate['statuses'][second['record_id']]='unverified'
        with patch.object(module,'read',side_effect=AssertionError('forbidden receipt read')):
            counts,captured=module.tally(q([first,second]))
        self.assertEqual(counts['rights_unverified'],2);self.assertFalse(captured)

    def test_one_refresh_and_one_builder_retry_preserve_history(self):
        one=item();self.capture_result(one);calls=[];refreshes=[]
        def build(_):
            calls.append(1);return {'status':'deferred','reason':'candidate_version_unattested'} if len(calls)==1 else ok()
        def refresh(_):refreshes.append(1);return {'status':'captured','reason':None}
        for _ in range(3):module.scan(q([one]),build,refresh=refresh)
        self.assertEqual(len(calls),2);self.assertEqual(len(refreshes),1)
        journal=module.read(module.result_path(one))['guarded_work']
        self.assertEqual([a['outcome']['status'] for a in journal['builds']],['deferred','candidate_only'])
        self.assertEqual(journal['refresh']['outcome']['status'],'captured')

    def test_crashed_refresh_or_builder_is_never_repeated(self):
        one=item();self.capture_result(one);calls=[];refreshes=[]
        def build(_):calls.append(1);return {'status':'deferred','reason':'candidate_version_unattested'}
        def crash(_):refreshes.append(1);raise RuntimeError('crash')
        module.scan(q([one]),build,refresh=crash)
        with self.assertRaises(RuntimeError):module.scan(q([one]),build,refresh=crash)
        def build_crash(_):calls.append(1);raise RuntimeError('crash')
        with self.assertRaises(RuntimeError):module.scan(q([one]),build_crash,refresh=crash)
        module.scan(q([one]),build_crash,refresh=crash)
        self.assertEqual(len(refreshes),1);self.assertEqual(len(calls),2)
        journal=module.read(module.result_path(one))['guarded_work']
        self.assertEqual(journal['refresh']['status'],'started');self.assertEqual(journal['builds'][-1]['status'],'started')

    def test_failed_refresh_does_not_retry_or_rebuild(self):
        one=item();self.capture_result(one);calls=[];refreshes=[]
        def build(_):calls.append(1);return {'status':'deferred','reason':'candidate_version_unattested'}
        def refresh(_):refreshes.append(1);return {'status':'deferred','reason':'provider_blocked'}
        for _ in range(4):module.scan(q([one]),build,refresh=refresh)
        self.assertEqual(len(calls),1);self.assertEqual(len(refreshes),1)

    def test_existing_legacy_success_is_revalidated_without_losing_history(self):
        one=item();self.capture_result(one);legacy={'item':one,'attempts':[{'status':'candidate_only','candidate':'old'}]}
        module.atomic(module.result_path(one),legacy);calls=[]
        module.scan(q([one]),lambda _:(calls.append(1) or ok()))
        result=module.read(module.result_path(one))
        self.assertEqual(result['attempts'],legacy['attempts']);self.assertEqual(len(calls),1)
        self.assertEqual(result['guarded_work']['builds'][-1]['outcome']['status'],'candidate_only')

    def test_interrupted_initial_builder_has_one_persisted_remaining_attempt(self):
        one=item();self.capture_result(one);calls=[]
        def crash(_):calls.append(1);raise RuntimeError('crash')
        with self.assertRaises(RuntimeError):module.scan(q([one]),crash)
        with self.assertRaises(RuntimeError):module.scan(q([one]),crash)
        module.scan(q([one]),crash)
        self.assertEqual(len(calls),2)
        self.assertEqual([b['status'] for b in module.read(module.result_path(one))['guarded_work']['builds']],['started','started'])

    def test_interrupted_initial_then_unattested_still_refreshes_and_builds(self):
        one=item();self.capture_result(one);calls=[];refreshes=[]
        def build(_):
            calls.append(1)
            if len(calls)==1:raise RuntimeError('crash')
            return {'status':'deferred','reason':'candidate_version_unattested'} if len(calls)==2 else ok()
        def refresh(_):refreshes.append(1);return {'status':'captured','reason':None}
        with self.assertRaises(RuntimeError):module.scan(q([one]),build,refresh=refresh)
        for _ in range(3):module.scan(q([one]),build,refresh=refresh)
        journal=module.read(module.result_path(one))['guarded_work']
        self.assertEqual([b['phase'] for b in journal['builds']],['initial','initial','post_refresh'])
        self.assertEqual(journal['builds'][-1]['outcome']['status'],'candidate_only')
        self.assertEqual(len(calls),3);self.assertEqual(len(refreshes),1)

    def test_exited_capture_gets_three_final_scans_for_all_phases(self):
        one=item();queue=q([one]);self.write_queue(queue);self.capture_result(one)
        module.atomic(self.capture/'progress.json',{'status':'queue_exhausted'})
        (self.capture/'worker.lock').write_bytes(b'0');calls=[];refreshes=[]
        def build(_):
            calls.append(1)
            if len(calls)==1:return {'status':'deferred','reason':'input_changed_during_build'}
            if len(calls)==2:return {'status':'deferred','reason':'candidate_version_unattested'}
            return ok()
        def refresh(_):refreshes.append(1);return {'status':'captured','reason':None}
        self.assertEqual(module.work(queue,call=build,refresh=refresh),'capture_exited_final_scan_complete')
        self.assertEqual(len(calls),3);self.assertEqual(len(refreshes),1)


if __name__=='__main__':unittest.main()
