import importlib.util, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])))
spec = importlib.util.spec_from_file_location('modrinth_capture_queue', ROOT / os.environ.get('EOG_TEST_TOOLS','tools/agent') / os.environ.get('EOG_TEST_CAPTURE_QUEUE','modrinth_capture_queue.py'))
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


def row(n=1):
    return {'record_id': f'manifest:{n:06}', 'name': f'Mod {n}', 'research_list': 'manifest', 'source_link': f'https://modrinth.com/mod/mod-{n}'}


def saved(n=1):
    return {'record_id': f'manifest:{n:06}', 'model_output': 'untrusted', 'source': {
        'project': {'status': 'ok', 'evidence': {'id': 'AbCd1234'}},
        'versions': {'status': 'ok', 'evidence': [
            {'id': 'zyXw9876', 'game_versions': ['1.21.1'], 'loaders': ['neoforge']},
            {'id': 'abCd1234', 'game_versions': ['1.21.1'], 'loaders': ['neoforge']}]}}}


class QueueTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / '.cache/agent'; base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='capture-test-', dir=base)
        self.state_patch = patch.object(queue, 'STATE', Path(self.temp.name) / 'state')
        self.state_patch.start()
        self.addCleanup(self.temp.cleanup); self.addCleanup(self.state_patch.stop)

    def test_candidate_is_untrusted_and_deterministic(self):
        item = queue.candidate(row(), saved())
        self.assertEqual((item['project_id'], item['version_id']), ('AbCd1234', 'abCd1234'))
        self.assertNotIn('model_output', item)
        self.assertEqual(queue.candidate(row(), saved(2))['deferred_reason'], 'missing_or_mismatched_saved_metadata')
        bad = saved(); bad['source']['versions']['evidence'][0]['loaders'] = ['fabric']; bad['source']['versions']['evidence'].pop()
        self.assertEqual(queue.candidate(row(), bad)['deferred_reason'], 'no_target_version_candidate')
        unlinked = row(); unlinked['source_link'] = ''
        self.assertEqual(queue.candidate(unlinked, saved())['deferred_reason'], 'not_explicit_modrinth_source')

    def test_held_identity_skips_saved_metadata_before_read(self):
        research = Path(self.temp.name) / 'research.jsonl'; research.write_text('{}\n', encoding='utf8')
        with patch.object(queue, 'RESEARCH', research), patch.object(queue.scheduler, 'read_rows', return_value=[row()]), patch.object(queue.artifact_rights, 'load_current_policy', return_value={}), patch.object(queue.scheduler, 'held_records', return_value=({'manifest:000001'}, set())), patch.object(queue, 'read_json', side_effect=AssertionError('held metadata opened')):
            result = queue.make_queue()
        self.assertEqual(result['items'][0]['deferred_reason'], 'rights_held')

    def test_finite_retry_and_resume(self):
        item = queue.candidate(row(), saved()); q = {'schema': 'eog-modrinth-source-queue/v1', 'items': [item]}; calls = []
        def call(_):
            calls.append(1)
            return {'status': 'deferred', 'reason': 'provider_unavailable'} if len(calls) == 1 else {'status': 'captured', 'reason': None}
        with patch.object(queue.scheduler, 'read_rows', return_value=[row()]):
            self.assertEqual(queue.work(q, call), 'queue_exhausted')
            self.assertEqual(queue.work(q, call), 'queue_exhausted')
        self.assertEqual(len(calls), 2)
        receipt = queue.read_json(queue.result_path(item), queue.MAX_OUTPUT)
        self.assertEqual([x['status'] for x in receipt['attempts']], ['deferred', 'captured'])

    def test_stop_and_changed_identity_do_not_call_capture(self):
        item = queue.candidate(row(), saved()); q = {'schema': 'eog-modrinth-source-queue/v1', 'items': [item]}
        queue.atomic(queue.STATE / 'stop.requested', {'requested': True})
        self.assertEqual(queue.work(q, lambda _: self.fail('called despite stop')), 'stopped')
        (queue.STATE / 'stop.requested').unlink()
        changed = row(); changed['source_link'] = 'https://modrinth.com/mod/different'
        with patch.object(queue.scheduler, 'read_rows', return_value=[changed]):
            self.assertEqual(queue.work(q, lambda _: self.fail('called after identity change')), 'queue_exhausted')
        self.assertEqual(queue.read_json(queue.result_path(item), queue.MAX_OUTPUT)['attempts'][0]['reason'], 'record_identity_changed')

    def test_circuit_stops_after_three_transient_errors(self):
        rows = [row(i) for i in range(1, 6)]
        q = {'schema': 'eog-modrinth-source-queue/v1', 'items': [queue.candidate(r, saved(i)) for i, r in enumerate(rows, 1)]}; calls = []
        def call(_): calls.append(1); return {'status': 'deferred', 'reason': 'provider_rate_limited'}
        with patch.object(queue.scheduler, 'read_rows', return_value=rows): self.assertEqual(queue.work(q, call), 'circuit_breaker')
        self.assertEqual(len(calls), 3)

    def test_progress_is_written_after_each_record(self):
        rows = [row(1), row(2)]
        q = {'schema': 'eog-modrinth-source-queue/v1', 'items': [queue.candidate(r, saved(i)) for i, r in enumerate(rows, 1)]}
        calls = []
        def call(item):
            if calls:
                progress = queue.read_json(queue.STATE / 'progress.json', queue.MAX_OUTPUT)
                self.assertEqual(progress['status'], 'running')
                self.assertEqual(progress['last_record_id'], 'manifest:000001')
                self.assertEqual(progress['counts']['captured'], 1)
            calls.append(item['record_id']); return {'status': 'captured', 'reason': None}
        with patch.object(queue.scheduler, 'read_rows', return_value=rows): self.assertEqual(queue.work(q, call), 'queue_exhausted')
        progress = queue.read_json(queue.STATE / 'progress.json', queue.MAX_OUTPUT)
        self.assertEqual(progress['status'], 'queue_exhausted')
        self.assertEqual(progress['counts']['captured'], 2)
        self.assertEqual(progress['counts']['attempts'], 2)

    def test_rejects_duplicate_and_path_traversal_ids(self):
        item = queue.candidate(row(), saved()); q = {'schema': 'eog-modrinth-source-queue/v1', 'items': [item, item]}
        with self.assertRaises(ValueError): queue.validate_queue(q)
        item['record_id'] = '../../evil'; q['items'].pop()
        with self.assertRaises(ValueError): queue.validate_queue(q)

    def test_stream_output_and_timeout_are_bounded(self):
        item = queue.candidate(row(), saved()); script = Path(self.temp.name) / 'fake_capture.py'
        script.write_text('import sys\nsys.stdout.write("x" * 200000)\nsys.stdout.flush()\n', encoding='utf8')
        with patch.object(queue, 'CAPTURE', script): self.assertEqual(queue.invoke(item)['reason'], 'worker_output_limit')
        script.write_text('import time\ntime.sleep(10)\n', encoding='utf8')
        with patch.object(queue, 'CAPTURE', script), patch.object(queue, 'TIMEOUT', 0.2): self.assertEqual(queue.invoke(item)['reason'], 'worker_timeout')

    @unittest.skipUnless(os.name == 'nt', 'Windows process-tree cleanup')
    def test_timeout_kills_descendant_process(self):
        import ctypes
        item = queue.candidate(row(), saved()); script = Path(self.temp.name) / 'tree_capture.py'; pidfile = Path(self.temp.name) / 'child.pid'
        script.write_text('import subprocess,sys,time\nchild=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"])\nopen(' + repr(str(pidfile)) + ',"w").write(str(child.pid))\ntime.sleep(60)\n', encoding='utf8')
        with patch.object(queue, 'CAPTURE', script), patch.object(queue, 'TIMEOUT', 1.5): self.assertEqual(queue.invoke(item)['reason'], 'worker_timeout')
        pid = int(pidfile.read_text()); kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]; kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]; kernel.WaitForSingleObject.restype = ctypes.c_uint32
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenProcess(0x100000, False, pid)
        if handle:
            try: self.assertEqual(kernel.WaitForSingleObject(handle, 3000), 0, 'descendant still running')
            finally: kernel.CloseHandle(handle)


    def test_rights_input_change_gets_one_retry_and_preserves_history(self):
        item = queue.candidate(row(), saved()); q = {'schema':'eog-modrinth-source-queue/v1','items':[item]}; calls = []
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'rights_inputs_changed'} if len(calls)==1 else {'status':'captured','reason':None}
        with patch.object(queue.scheduler,'read_rows',return_value=[row()]):
            self.assertEqual(queue.work(q,call),'queue_exhausted')
            self.assertEqual(queue.work(q,call),'queue_exhausted')
        self.assertEqual(len(calls),2)
        self.assertEqual([x['status'] for x in queue.read_json(queue.result_path(item),queue.MAX_OUTPUT)['attempts']],['deferred','captured'])

    def test_persistent_rights_input_change_trips_circuit(self):
        rows = [row(i) for i in range(1,6)]
        q = {'schema':'eog-modrinth-source-queue/v1','items':[queue.candidate(r,saved(i)) for i,r in enumerate(rows,1)]}; calls=[]
        def call(_):
            calls.append(1); return {'status':'deferred','reason':'rights_inputs_changed'}
        with patch.object(queue.scheduler,'read_rows',return_value=rows):
            self.assertEqual(queue.work(q,call),'circuit_breaker')
        self.assertEqual(len(calls),3)

    def test_common_server_errors_are_retried_once_then_preserved(self):
        for code in (500,502,503,504):
            with self.subTest(code=code):
                value=queue.candidate(row(code),saved(code)); q={'schema':'eog-modrinth-source-queue/v1','items':[value]}; calls=[]
                def call(_):calls.append(1);return {'status':'deferred','reason':'provider_http_'+str(code)}
                with patch.object(queue.scheduler,'read_rows',return_value=[row(code)]):
                    self.assertEqual(queue.work(q,call),'queue_exhausted')
                    self.assertEqual(queue.work(q,call),'queue_exhausted')
                self.assertEqual(len(calls),2)
                self.assertEqual([a['reason'] for a in queue.read_json(queue.result_path(value),queue.MAX_OUTPUT)['attempts']],['provider_http_'+str(code)]*2)

    def test_repeated_server_errors_trigger_circuit(self):
        rows=[row(i) for i in range(1,6)];q={'schema':'eog-modrinth-source-queue/v1','items':[queue.candidate(r,saved(i)) for i,r in enumerate(rows,1)]};calls=[]
        def call(_):calls.append(1);return {'status':'deferred','reason':'provider_http_503'}
        with patch.object(queue.scheduler,'read_rows',return_value=rows):self.assertEqual(queue.work(q,call),'circuit_breaker')
        self.assertEqual(len(calls),3)

    def test_index_only_worker_protocol_is_distinct_and_bounded(self):
        value=queue.candidate(row(),saved());script=Path(self.temp.name)/'fake_index_capture.py'
        payload={'status':'index_only','scope':'provider_project_version_list_only',**{k:value[k] for k in ('record_id','project_id','version_id')}}
        script.write_text('import json,sys\nassert "--index-only" in sys.argv\nprint(json.dumps('+repr(payload)+'))\n',encoding='utf8')
        with patch.object(queue,'CAPTURE',script):outcome=queue.invoke(value)
        self.assertEqual(outcome,{'status':'index_only','reason':None,'scope':'provider_project_version_list_only'})

    def test_500_gets_one_index_only_retry_and_history_is_preserved(self):
        value=queue.candidate(row(),saved());q={'schema':'eog-modrinth-source-queue/v1','items':[value]};calls=[]
        old={'item':value,'attempts':[{'status':'deferred','reason':'provider_http_500','observed_at':'old'}]};queue.atomic(queue.result_path(value),old)
        def call(_):calls.append(1);return {'status':'index_only','reason':None,'scope':'provider_project_version_list_only'}
        with patch.object(queue.scheduler,'read_rows',return_value=[row()]):
            self.assertEqual(queue.work(q,call),'queue_exhausted');self.assertEqual(queue.work(q,call),'queue_exhausted')
        saved_result=queue.read_json(queue.result_path(value),queue.MAX_OUTPUT)
        self.assertEqual(saved_result['attempts'][0],old['attempts'][0]);self.assertEqual(saved_result['attempts'][1]['status'],'index_only');self.assertEqual(len(calls),1)

    def test_two_unrelated_prior_errors_remain_untouched(self):
        value=queue.candidate(row(),saved());q={'schema':'eog-modrinth-source-queue/v1','items':[value]}
        old={'item':value,'attempts':[{'status':'deferred','reason':'capture_error'},{'status':'deferred','reason':'capture_error'}]};queue.atomic(queue.result_path(value),old)
        with patch.object(queue.scheduler,'read_rows',return_value=[row()]):self.assertEqual(queue.work(q,lambda _:self.fail('extra attempt')),'queue_exhausted')
        self.assertEqual(queue.read_json(queue.result_path(value),queue.MAX_OUTPUT),old)


    def test_one_generic_capture_error_may_be_retried_without_cause_claim(self):
        value=queue.candidate(row(),saved());q={'schema':'eog-modrinth-source-queue/v1','items':[value]};calls=[]
        old={'item':value,'attempts':[{'status':'deferred','reason':'capture_error','observed_at':'old'}]};queue.atomic(queue.result_path(value),old)
        def call(_):calls.append(1);return {'status':'index_only','reason':None,'scope':'provider_project_version_list_only'}
        with patch.object(queue.scheduler,'read_rows',return_value=[row()]):
            self.assertEqual(queue.work(q,call),'queue_exhausted');self.assertEqual(queue.work(q,call),'queue_exhausted')
        result=queue.read_json(queue.result_path(value),queue.MAX_OUTPUT)
        self.assertEqual(result['attempts'][0],old['attempts'][0]);self.assertEqual(result['attempts'][1]['status'],'index_only');self.assertEqual(len(calls),1)

    def test_three_consecutive_generic_errors_stop_circuit(self):
        rows=[row(i) for i in range(1,6)];q={'schema':'eog-modrinth-source-queue/v1','items':[queue.candidate(r,saved(i)) for i,r in enumerate(rows,1)]};calls=[]
        def call(_):calls.append(1);return {'status':'deferred','reason':'capture_error'}
        with patch.object(queue.scheduler,'read_rows',return_value=rows):self.assertEqual(queue.work(q,call),'circuit_breaker')
        self.assertEqual(len(calls),3)


if __name__ == '__main__': unittest.main()
