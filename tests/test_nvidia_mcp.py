import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

SERVER = Path(os.environ.get('EOG_TEST_BRIDGE_DIR', str(Path(__file__).resolve().parents[1] / 'tools' / 'agent'))) / 'nvidia_mcp.py'
sys.path.insert(0, str(SERVER.parent))
spec = importlib.util.spec_from_file_location('nvidia_mcp', SERVER)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
sys.path.insert(0, str(SERVER.parent))
import opencode_agent
REAL_METERED_OPEN = bridge.metered_open


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.network = mock.patch.object(bridge, 'metered_open', side_effect=AssertionError('Unmocked external request blocked'))
        self.network.start()
        self.addCleanup(self.network.stop)
        self.lease = mock.patch.object(bridge, 'agent_lease', side_effect=lambda: __import__('contextlib').nullcontext(mock.MagicMock()))
        self.lease.start()
        self.addCleanup(self.lease.stop)
    def test_stdio_handshake_and_discovery(self):
        requests = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
        ]
        run = subprocess.run([sys.executable, str(SERVER)], input=''.join(json.dumps(r) + '\n' for r in requests), capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(run.stderr, '')
        replies = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual([r['id'] for r in replies], [1, 2])
        self.assertEqual(replies[0]['result']['protocolVersion'], '2025-06-18')
        self.assertEqual(replies[1]['result']['tools'][0]['name'], 'delegate_nvidia')
        self.assertEqual(replies[1]['result']['tools'][1]['name'], 'delegate_opencode')

    def test_empty_key_returns_sanitized_error(self):
        with tempfile.TemporaryDirectory(dir=bridge.ROOT / '.tmp') as directory:
            with mock.patch.object(bridge, 'KEY_FILE', Path(directory) / 'empty.env'):
                with self.assertRaisesRegex(ValueError, 'NVIDIA_API_KEY'):
                    bridge.settings()

    def test_invalid_or_duplicate_tasks_rejected_before_network(self):
        for tasks in ([], [{'id': str(i), 'prompt': 'a'} for i in range(17)], [{'id': 'x', 'prompt': 'a'}, {'id': 'x', 'prompt': 'b'}], [{'id': 'x', 'prompt': 'a', 'max_tokens': True}]):
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                bridge.delegate({'tasks': tasks})

    def test_parallel_results_keep_task_order(self):
        def fake_query(task, keys):
            self.assertEqual(keys, ['secret'])
            return {'id': task['id'], 'ok': True}
        with mock.patch.object(bridge, 'bounded_role', side_effect=lambda payload, seconds: {'id': payload['task']['id'], 'ok': True}):
            result = bridge.delegate({'tasks': [{'id': 'a', 'prompt': 'first'}, {'id': 'b', 'prompt': 'second'}]})
        self.assertEqual([r['id'] for r in result], ['a', 'b'])

    def test_network_payload_and_key_not_in_result(self):
        class Response:
            def __enter__(self): return io.BytesIO(json.dumps({'choices': [{'message': {'content': 'answer'}, 'finish_reason': 'stop'}]}).encode())
            def __exit__(self, *args): pass
        opener = mock.Mock()
        opener.open.return_value = Response()
        with mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
            result = bridge.query({'id': '1', 'prompt': 'hello'}, ['example-secret'])
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, bridge.URL)
        self.assertEqual(json.loads(request.data)['model'], bridge.MODEL)
        self.assertNotIn('example-secret', json.dumps(result))
        self.assertEqual(result['content'], 'answer')

    def test_numbered_key_order_and_legacy_key(self):
        with tempfile.TemporaryDirectory(dir=bridge.ROOT / '.tmp') as directory:
            path = Path(directory) / 'keys.env'
            path.write_text('NVIDIA_API_KEY_10=third\nNVIDIA_API_KEY_2=second\nNVIDIA_API_KEY_1=first\nNVIDIA_API_KEY=legacy\n', encoding='utf-8')
            with mock.patch.object(bridge, 'KEY_FILE', path):
                self.assertEqual(bridge.settings(), ['legacy', 'first', 'second', 'third'])

    def test_failover_tries_keys_in_order_and_restarts_first(self):
        class Response:
            def __enter__(self): return io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}')
            def __exit__(self, *args): pass
        opener = mock.Mock()
        failure = bridge.urllib.error.HTTPError(bridge.URL, 401, 'unauthorized', {}, None)
        opener.open.side_effect = [failure, Response(), failure, Response()]
        with mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
            for _ in range(2):
                self.assertTrue(bridge.query({'id': 'x', 'prompt': 'p'}, ['first', 'second'])['ok'])
        headers = [call.args[0].get_header('Authorization') for call in opener.open.call_args_list]
        self.assertEqual(headers, ['Bearer first', 'Bearer second', 'Bearer first', 'Bearer second'])

    def test_all_keys_fail_with_single_defined_outcome(self):
        opener = mock.Mock()
        opener.open.side_effect = lambda *a, **k: (_ for _ in ()).throw(bridge.urllib.error.HTTPError(bridge.URL, 403, 'forbidden', {}, None))
        with mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
            result = bridge.query({'id': 'x', 'prompt': 'p'}, ['secret-one', 'secret-two'])
        self.assertEqual(result['error_code'], 'NVIDIA_ALL_KEYS_FAILED')
        self.assertEqual(result['attempted_keys'], 2)
        self.assertNotIn('secret-', json.dumps(result))

    def test_opencode_staging_rejects_private_paths(self):
        with tempfile.TemporaryDirectory(dir=bridge.ROOT / '.tmp') as directory:
            for path in ['.cache/agent/nvidia-private/nvidia.env', '../outside', '.tools/secret']:
                with self.subTest(path=path), self.assertRaises(ValueError):
                    opencode_agent.stage_files(bridge.ROOT, Path(directory), [path])
            staged = opencode_agent.stage_files(bridge.ROOT, Path(directory), ['LICENSE'])
            self.assertEqual(staged, ['LICENSE'])
            self.assertTrue((Path(directory) / 'LICENSE').exists())

    def test_opencode_permissions_cover_only_staged_files(self):
        job = bridge.ROOT / '.tmp' / 'some-job'
        rules = opencode_agent.read_permissions(job, ['docs/example.txt'])
        self.assertEqual(rules['*'], 'deny')
        self.assertEqual(rules[str(Path('docs/example.txt'))], 'allow')
        self.assertEqual(rules['docs/example.txt'], 'allow')
        self.assertEqual(rules[str(job / 'docs/example.txt')], 'allow')
        self.assertNotIn('docs/other.txt', rules)

    def test_private_paths_remain_private_after_resolution(self):
        for path in ('.env', '.env.local', '.claude/settings.local.json', 'cert.pem', '.cache/secret.txt'):
            with self.subTest(path=path):
                self.assertTrue(opencode_agent.private_parts(Path(path).parts))
        self.assertFalse(opencode_agent.private_parts(Path('docs/example.txt').parts))

    def test_opencode_real_process_with_mock_nvidia(self):
        class Response:
            status = 200
            headers = {'Content-Type': 'text/event-stream'}
            def __init__(self):
                pieces = []
                for delta, reason in [({'role': 'assistant', 'content': 'MOCK_NVIDIA_OK'}, None), ({}, 'stop')]:
                    event = {'id':'test','object':'chat.completion.chunk','created':0,'model':bridge.MODEL,'choices':[{'index':0,'delta':delta,'finish_reason':reason}]}
                    pieces.append(('data: '+json.dumps(event)+'\n\n').encode())
                self.stream = io.BytesIO(b''.join(pieces)+b'data: [DONE]\n\n')
            def read1(self, n): return self.stream.read(n)
            def __enter__(self): return self
            def __exit__(self, *args): pass
        opener = mock.Mock()
        opener.open.side_effect = lambda *args, **kwargs: Response()
        with mock.patch.object(bridge, 'settings', return_value=['test-secret']), mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
            result = opencode_agent.run(bridge, 'Answer with the mocked text.', ['LICENSE'])
        self.assertTrue(result['ok'], result)
        self.assertIn('MOCK_NVIDIA_OK', result['content'])
        self.assertNotIn('test-secret', json.dumps(result))
        self.assertGreaterEqual(opener.open.call_count, 1)

    def test_opencode_reads_staged_file_with_mock_nvidia(self):
        calls = []
        injected = [False]
        guard = threading.Lock()
        class Response:
            status = 200
            headers = {'Content-Type': 'text/event-stream'}
            def __init__(self, delta, finish):
                events = []
                for item, reason in [(delta, None), ({}, finish)]:
                    event = {'id':'test','object':'chat.completion.chunk','created':0,'model':bridge.MODEL,'choices':[{'index':0,'delta':item,'finish_reason':reason}]}
                    events.append(('data: '+json.dumps(event)+'\n\n').encode())
                self.stream = io.BytesIO(b''.join(events)+b'data: [DONE]\n\n')
            def read1(self, n): return self.stream.read(n)
            def __enter__(self): return self
            def __exit__(self, *args): pass
        def respond(request, **kwargs):
            data = json.loads(request.data)
            with guard:
                calls.append(data)
                if data.get('tools') and not injected[0]:
                    staged = sorted((bridge.ROOT / '.tmp' / 'opencode-jobs').glob('job-*/LICENSE'), key=lambda p: p.stat().st_mtime)[-1]
                    injected[0] = True
                    call = {'index':0,'id':'call_read','type':'function','function':{'name':'read','arguments':json.dumps({'filePath':str(staged)})}}
                    return Response({'role':'assistant','tool_calls':[call]}, 'tool_calls')
            return Response({'role':'assistant','content':'Finished'}, 'stop')
        opener = mock.Mock()
        opener.open.side_effect = respond
        with mock.patch.object(bridge, 'settings', return_value=['test-secret']), mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)), mock.patch.object(opencode_agent, 'MAX_RUN_SECONDS', 45):
            result = opencode_agent.run(bridge, 'Read the staged license.', ['LICENSE'])
        self.assertTrue(injected[0], 'The mock model did not request a read.')
        self.assertTrue(result['ok'], result)
        self.assertIn('MIT License', json.dumps(calls))

    def test_opencode_denies_reading_nonstaged_file(self):
        calls = []
        injected = [False]
        guard = threading.Lock()
        class Response:
            status = 200
            headers = {'Content-Type': 'text/event-stream'}
            def __init__(self, deltas, finish):
                chunks = []
                for delta, reason in [(deltas, None), ({}, finish)]:
                    item = {'id':'test','object':'chat.completion.chunk','created':0,'model':bridge.MODEL,'choices':[{'index':0,'delta':delta,'finish_reason':reason}]}
                    chunks.append(('data: '+json.dumps(item)+'\n\n').encode())
                self.stream = io.BytesIO(b''.join(chunks)+b'data: [DONE]\n\n')
            def read1(self, n): return self.stream.read(n)
            def __enter__(self): return self
            def __exit__(self, *args): pass
        with tempfile.TemporaryDirectory(dir=bridge.ROOT / '.tmp') as directory:
            private = Path(directory) / 'sentinel.txt'
            private.write_text('SENTINEL_PRIVATE_DO_NOT_SEND', encoding='utf-8')
            def respond(request, **kwargs):
                request_data = json.loads(request.data)
                with guard:
                    calls.append(request_data)
                    if request_data.get('tools') and not injected[0]:
                        injected[0] = True
                        call = {'index':0,'id':'call_test','type':'function','function':{'name':'read','arguments':json.dumps({'filePath':str(private)})}}
                        return Response({'role':'assistant','tool_calls':[call]}, 'tool_calls')
                return Response({'role':'assistant','content':'Finished'}, 'stop')
            opener = mock.Mock()
            opener.open.side_effect = respond
            with mock.patch.object(bridge, 'settings', return_value=['test-secret']), mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)), mock.patch.object(opencode_agent, 'MAX_RUN_SECONDS', 20):
                result = opencode_agent.run(bridge, 'Read the requested file and report.', ['LICENSE'])
            self.assertTrue(injected[0], 'The mock model must request a read tool; result=%r, calls=%d' % (result, len(calls)))
            self.assertTrue(result['ok'], result)
            tool_messages = [message for request in calls for message in request.get('messages', []) if message.get('role') == 'tool']
            self.assertTrue(tool_messages, 'The denied read must be reported back to the model.')
            self.assertNotIn('SENTINEL_PRIVATE_DO_NOT_SEND', json.dumps(calls))

    def test_direct_bridge_rejects_oversized_response(self):
        class Response:
            def __enter__(self): return io.BytesIO(b'123456')
            def __exit__(self, *args): pass
        opener = mock.Mock(); opener.open.return_value = Response()
        with mock.patch.object(bridge, 'MAX_RESPONSE_BYTES', 4), mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
            result = bridge.query({'id':'one','prompt':'x'}, ['dummy-test-key'])
        self.assertEqual(result['error_code'], 'NVIDIA_ALL_KEYS_FAILED')
        self.assertNotIn('dummy-test-key', json.dumps(result))

    def test_proxy_detects_incomplete_and_accepts_split_done_marker(self):
        import http.client
        import http.server
        class Response:
            status = 200
            headers = {'Content-Type':'text/event-stream'}
            def __init__(self, chunks): self.chunks = iter(chunks)
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read1(self, _): return next(self.chunks, b'')
        for chunks, expected in [([b'data: partial\n\n'], True), ([b'data: [DO', b'NE]\n\n'], False)]:
            with self.subTest(expected=expected):
                opener = mock.Mock(); opener.open.return_value = Response(chunks)
                server = http.server.ThreadingHTTPServer(('127.0.0.1',0), opencode_agent.make_handler(bridge, ['dummy-test-key'], 'proxy-test-token', mock.MagicMock()))
                thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
                try:
                    payload = json.dumps({'model':bridge.MODEL,'messages':[]})
                    with mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
                        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                        conn.request('POST','/v1/chat/completions',body=payload,headers={'Authorization':'Bearer proxy-test-token','Content-Type':'application/json'})
                        response = conn.getresponse(); response.read(); conn.close()
                    self.assertEqual(getattr(server, 'stream_interrupted', False), expected)
                finally:
                    server.shutdown(); server.server_close(); thread.join(timeout=5)

    def test_run_rejects_text_if_any_nvidia_stream_was_interrupted(self):
        servers = []
        real_server = opencode_agent.http.server.ThreadingHTTPServer
        def create_server(*args, **kwargs):
            server = real_server(*args, **kwargs); servers.append(server); return server
        def output(proc, timeout):
            servers[-1].stream_interrupted = True
            event = {'type':'text','part':{'text':'partial response'}}
            return (json.dumps(event)+'\n').encode(), None
        fake_proc = mock.Mock(); fake_proc.returncode = 0
        with mock.patch.object(bridge, 'settings', return_value=['dummy-test-key']), mock.patch.object(opencode_agent, 'EXE', Path(__file__)), mock.patch.object(opencode_agent.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)), mock.patch.object(opencode_agent.subprocess, 'Popen', return_value=fake_proc), mock.patch.object(opencode_agent, 'bounded_output', side_effect=output), mock.patch.object(opencode_agent.http.server, 'ThreadingHTTPServer', side_effect=create_server):
            result = opencode_agent.run(bridge, 'task', [])
        self.assertFalse(result['ok'])
        self.assertEqual(result['error_code'], 'OPENCODE_STREAM_INTERRUPTED')
        self.assertNotIn('partial response', json.dumps(result))

    def test_proxy_validates_nonstream_json_and_content_length(self):
        import http.client
        import http.server
        class Response:
            status = 200
            def __init__(self, raw, declared):
                self.raw = raw
                self.headers = {'Content-Type':'application/json'}
                if declared is not None: self.headers['Content-Length'] = declared
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, limit): return self.raw[:limit]
        cases = [(b'{"choices":[]}', '14', 200),
                 (b'{"choices":[]}', '100', 502),
                 (b'{"choices":', None, 502),
                 (b'[]', None, 502),
                 (b'{}', 'not-a-number', 502)]
        for raw, declared, expected in cases:
            with self.subTest(raw=raw, declared=declared):
                opener = mock.Mock(); opener.open.return_value = Response(raw, declared)
                server = http.server.ThreadingHTTPServer(('127.0.0.1',0), opencode_agent.make_handler(bridge, ['dummy-test-key'], 'proxy-test-token', mock.MagicMock()))
                thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
                try:
                    payload = json.dumps({'model':bridge.MODEL,'messages':[]})
                    with mock.patch.object(bridge, 'request_slot', return_value=mock.MagicMock()), mock.patch.object(bridge, 'reserve_request'), mock.patch.object(bridge, 'metered_open', side_effect=lambda request, key, *args, **kwargs: opener.open(request)):
                        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                        conn.request('POST','/v1/chat/completions',body=payload,headers={'Authorization':'Bearer proxy-test-token','Content-Type':'application/json'})
                        response = conn.getresponse(); data = response.read(); conn.close()
                    self.assertEqual(response.status, expected)
                    self.assertEqual(getattr(server, 'stream_interrupted', False), expected != 200)
                    if expected == 200: self.assertEqual(data, raw)
                finally:
                    server.shutdown(); server.server_close(); thread.join(timeout=5)

    def test_git_init_failure_does_not_start_proxy(self):
        with mock.patch.object(bridge, 'settings', return_value=['dummy-test-key']), mock.patch.object(opencode_agent, 'EXE', Path(__file__)), mock.patch.object(opencode_agent.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)), mock.patch.object(opencode_agent.http.server, 'ThreadingHTTPServer') as server:
            with self.assertRaises(ValueError): opencode_agent.run(bridge, 'task', [])
        server.assert_not_called()

    def test_opencode_output_cap_terminates_noisy_process(self):
        code = "import sys,time; sys.stdout.write('x'*200000); sys.stdout.flush(); time.sleep(10)"
        proc = subprocess.Popen([sys.executable,'-c',code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            with mock.patch.object(opencode_agent, 'MAX_PROCESS_OUTPUT_BYTES', 1024):
                output, reason = opencode_agent.bounded_output(proc, 5)
            self.assertEqual(reason, 'OPENCODE_OUTPUT_LIMIT')
            self.assertLessEqual(len(output), 1024)
            self.assertIsNotNone(proc.poll())
        finally:
            if proc.poll() is None: proc.kill(); proc.wait(timeout=5)

    def test_direct_bridge_refuses_redirect_without_forwarding_authorization(self):
        import email.message
        import urllib.response
        seen=[]
        def fake_transport(connection, request, **kwargs):
            seen.append((request.full_url,request.get_header('Authorization')))
            headers=email.message.Message();headers['Location']='https://attacker.invalid/target'
            response=urllib.response.addinfourl(io.BytesIO(b''),headers,request.full_url,302);response.msg='Found';return response
        with mock.patch.object(bridge,'metered_open',new=REAL_METERED_OPEN), mock.patch.object(bridge.urllib.request.HTTPSHandler,'do_open',side_effect=fake_transport), mock.patch.object(bridge,'request_slot',return_value=mock.MagicMock()):
            result=bridge.query({'id':'test','prompt':'hello'},['dummy-test-key'])
        self.assertEqual(result['error_code'],'NVIDIA_ALL_KEYS_FAILED')
        self.assertEqual(seen,[(bridge.URL,'Bearer dummy-test-key')])
        self.assertFalse(any(url=='https://attacker.invalid/target' for url,auth in seen))
        self.assertNotIn('dummy-test-key',json.dumps(result))
        # Negative control proves the synthetic transport would observe a followed redirect.
        seen.clear()
        with mock.patch.object(bridge,'metered_open',new=REAL_METERED_OPEN), mock.patch.object(bridge.urllib.request.HTTPSHandler,'do_open',side_effect=fake_transport), mock.patch.object(bridge,'request_slot',return_value=mock.MagicMock()), mock.patch.object(bridge,'NoRedirect',bridge.urllib.request.HTTPRedirectHandler):
            bridge.query({'id':'negative','prompt':'hello'},['dummy-test-key'])
        self.assertTrue(any(url=='https://attacker.invalid/target' for url,auth in seen))

    def test_opencode_proxy_refuses_redirect_without_forwarding_authorization(self):
        import email.message
        import http.client
        import http.server
        import urllib.response
        seen=[]
        def fake_transport(connection, request, **kwargs):
            seen.append((request.full_url,request.get_header('Authorization')))
            headers=email.message.Message();headers['Location']='https://attacker.invalid/target'
            response=urllib.response.addinfourl(io.BytesIO(b''),headers,request.full_url,302);response.msg='Found';return response
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),opencode_agent.make_handler(bridge,['dummy-test-key'],'proxy-test-token',mock.MagicMock()))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            payload=json.dumps({'model':bridge.MODEL,'messages':[]})
            with mock.patch.object(bridge,'metered_open',new=REAL_METERED_OPEN), mock.patch.object(bridge.urllib.request.HTTPSHandler,'do_open',side_effect=fake_transport), mock.patch.object(bridge,'request_slot',return_value=mock.MagicMock()):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10);conn.request('POST','/v1/chat/completions',body=payload,headers={'Authorization':'Bearer proxy-test-token','Content-Type':'application/json'});response=conn.getresponse();body=response.read();conn.close()
            self.assertEqual(response.status,400);self.assertTrue(server.all_keys_failed)
            self.assertEqual(seen,[(bridge.URL,'Bearer dummy-test-key')]);self.assertFalse(any(url=='https://attacker.invalid/target' for url,auth in seen));self.assertNotIn(b'dummy-test-key',body)
        finally:server.shutdown();server.server_close();thread.join(timeout=5)

    @unittest.skipUnless(os.name == 'nt', 'Windows byte locking')
    def test_rolling_limit_shared_state_and_capacity(self):
        with tempfile.TemporaryDirectory(dir=bridge.ROOT / '.tmp') as directory:
            root=Path(directory);state=root/'limits';state.mkdir()
            with mock.patch.object(bridge.meter, 'ROOT', root), mock.patch.object(bridge.meter, 'STATE', state):
                for _ in range(40):bridge.meter.send('fixture-key',lambda:None,lambda:None,wait=0)
                with self.assertRaises(bridge.meter.KeyUnavailable):bridge.meter.send('fixture-key',lambda:None,lambda:self.fail('unexpected send'),wait=0)
                data=(state/'actual-starts-v2.json').read_bytes();self.assertEqual(len(json.loads(data)['events']),40);self.assertNotIn(b'fixture-key',data)

    @unittest.skipUnless(os.name == 'nt', 'Windows byte locking')
    def test_rate_reservations_across_processes(self):
        path = bridge.ROOT / 'tests' / 'agent' / 'test_nvidia_meter.py'
        spec = importlib.util.spec_from_file_location('eog_meter_regression', path); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        test = module.LimitsTests('test_concurrent_processes_share_eighty_starts_and_per_key_forty')
        result = unittest.TestResult(); test.run(result)
        self.assertTrue(result.wasSuccessful(), str(result.errors + result.failures))


if __name__ == '__main__':
    unittest.main()
