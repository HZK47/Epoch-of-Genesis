"""Project-local MCP bridge for independent NVIDIA NIM text tasks."""
import concurrent.futures
import hashlib
import http.client
import nvidia_meter as meter
import nvidia_bridge_runner as runner
import contextlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / '.cache' / 'agent' / 'nvidia-private'
KEY_FILE = PRIVATE / 'nvidia.env'
STATE = PRIVATE / 'limits'
URL = 'https://integrate.api.nvidia.com/v1/chat/completions'
MODEL = 'nvidia/nemotron-3-ultra-550b-a55b'
MAX_TASKS = 16
MAX_RPM = 80
BRIDGE_LIMITS_CONTRACT = 'eog-nvidia-actual-starts/v2'
BRIDGE_REASONING_CONTRACT = 'eog-nvidia-task-reasoning/v1'
BRIDGE_LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
METER_SHA256 = 'c5800fd9804bbc610a88d75682deec941359ff75e324464d52221f9474b66a63'
RUNNER_SHA256 = '392bd754a93c7d6bb463a70a3d96e06211995f6b0877a6523d6fe4bcfe9d0a99'

def verify_meter_contract():
    import hashlib
    path=Path(meter.__file__)
    if path.is_symlink() or path.resolve()!=Path(__file__).with_name('nvidia_meter.py').resolve() or path.stat().st_size>1024*1024:
        raise RuntimeError('meter_revision_not_reviewed')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=METER_SHA256:raise RuntimeError('meter_revision_not_reviewed')

def verify_runner_contract():
    import hashlib
    path=Path(runner.__file__)
    if path.is_symlink() or path.resolve()!=Path(__file__).with_name('nvidia_bridge_runner.py').resolve() or path.stat().st_size>1024*1024:
        raise RuntimeError('runner_revision_not_reviewed')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=RUNNER_SHA256:raise RuntimeError('runner_revision_not_reviewed')

def bounded_role(payload,seconds=360):
    verify_runner_contract();return runner.run(payload,seconds,expected_bridge_sha=BRIDGE_LOADED_SHA256)

@contextlib.contextmanager
def agent_lease(wait=120):
    verify_meter_contract()
    with meter.agent_lease(wait=wait) as lease:yield lease
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def settings():
    values = {}
    try:
        for line in KEY_FILE.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            name, value = line.split('=', 1)
            values[name.strip()] = value.strip().strip('"\'')
    except OSError:
        pass
    numbered = sorted((int(match.group(1)), value) for name, value in values.items()
                      if (match := re.fullmatch(r'NVIDIA_API_KEY_([1-9][0-9]*)', name)) and value)
    # Preserve the original key as the first entry when it is present.
    keys = ([values['NVIDIA_API_KEY']] if values.get('NVIDIA_API_KEY') else []) + [value for _, value in numbered]
    if not keys:
        raise ValueError('Add keys as NVIDIA_API_KEY_1, NVIDIA_API_KEY_2, etc. to .cache/agent/nvidia-private/nvidia.env; never send keys in chat.')
    return keys


@contextlib.contextmanager
def file_lock(path, wait=120):
    """An interprocess byte lock, released automatically if a process exits."""
    import msvcrt
    STATE.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+b') as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        deadline = time.monotonic() + wait
        while True:
            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Timed out waiting for a NVIDIA request slot.')
                time.sleep(0.1)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


@contextlib.contextmanager
def request_slot():
    """At most 16 HTTP requests in flight, shared by cooperating bridge processes."""
    import msvcrt
    STATE.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        for i in range(MAX_TASKS):
            handle = open(STATE / ('slot-%d.lock' % i), 'a+b')
            handle.seek(0, 2)
            if handle.tell() == 0:
                handle.write(b'0')
                handle.flush()
            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                handle.close()
                continue
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                handle.close()
            return
        time.sleep(0.1)
    raise TimeoutError('Timed out waiting for a NVIDIA request slot.')


def reserve_request():
    raise RuntimeError('legacy_unmetered_path_disabled')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward authentication across an HTTP redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_connection_slots=threading.BoundedSemaphore(16)

def bounded_connect(connection,timeout):
    """Bound caller wait for DNS/TLS without holding the shared rate gate.

    A timed-out daemon may remain blocked in OS DNS. It can never submit the
    request and closes its socket if it returns; 16 process-local slots bound
    these abandoned helpers until process restart.
    """
    if not isinstance(timeout,(int,float)) or not 0<timeout<=90:raise ValueError('invalid_connect_timeout')
    if not _connection_slots.acquire(timeout=timeout):raise TimeoutError('connection_helpers_busy')
    mutex=threading.Lock();done=threading.Event();state={'finished':False,'abandoned':False,'error':None}
    def connect():
        error=None
        try:connection.connect()
        except BaseException as exc:error=exc
        try:
            with mutex:
                if state['abandoned'] or error is not None:
                    try:connection.close()
                    except Exception:pass
                if not state['abandoned']:state.update(finished=True,error=error)
                done.set()
        finally:_connection_slots.release()
    thread=threading.Thread(target=connect,daemon=True)
    try:thread.start()
    except BaseException:_connection_slots.release();raise
    if not done.wait(timeout):
        with mutex:
            if not state['finished']:
                state['abandoned']=True;raise TimeoutError('nvidia_connect_timeout')
    if state['error'] is not None:raise state['error']

def metered_open(request, key, before_send=lambda:None, timeout=90):
    """Count the first actual HTTPS send, not an earlier rate reservation."""
    if request.full_url != 'https://integrate.api.nvidia.com/v1/chat/completions':raise ValueError('unsupported_nvidia_endpoint')
    verify_meter_contract()
    class Connection(http.client.HTTPSConnection):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs);self._eog_sent=False
        def send(self,data):
            if self._eog_sent:return super().send(data)
            if self.sock is None:bounded_connect(self,timeout)
            self._eog_sent=True
            return meter.send(key,before_send,lambda:super(Connection,self).send(data))
    class Handler(urllib.request.HTTPSHandler):
        def https_open(self,req):
            return self.do_open(Connection,req,context=self._context)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),Handler())
    return opener.open(request,timeout=timeout)

class GuardedAttemptAbort(Exception):
    """Stop failover when source, rights, or durable budget validation fails."""


def _attempt_callback(callback, phase, key_index):
    try:
        outcome = callback(phase, key_index)
        if outcome is not None and outcome is not True:
            raise ValueError('attempt callback rejected')
    except Exception:
        # No exception details, source text, or credentials are returned.
        raise GuardedAttemptAbort('guarded NVIDIA attempt aborted') from None


def query(task, keys, *, attempt_guard=None, attempt_reserve=None):
    if not isinstance(task,dict):raise ValueError('Invalid task.')
    effort=task.get('reasoning_effort','medium');tokens=task.get('max_tokens',4096)
    if not isinstance(effort,str) or effort not in ('none','medium','high'):
        raise ValueError('reasoning_effort must be none, medium or high.')
    if type(tokens) is not int or not 128<=tokens<=32768:
        raise ValueError('max_tokens must be an integer from 128 to 32768.')
    with agent_lease():return _query(task,keys,attempt_guard=attempt_guard,attempt_reserve=attempt_reserve)

def _query(task, keys, *, attempt_guard=None, attempt_reserve=None):
    guarded = attempt_guard is not None or attempt_reserve is not None
    if guarded and (not callable(attempt_guard) or not callable(attempt_reserve)):
        raise ValueError('Guarded attempts require both a guard and durable budget reservation.')
    payload = json.dumps({'model': MODEL, 'messages': [
        {'role': 'system', 'content': 'You are an independent assistant for Epochs of Genesis. Work only from the supplied context. You have no browsing, filesystem or tools. Do not claim to have performed actions or checked facts. Distinguish evidence from inference; be concise and use English.'},
        {'role': 'user', 'content': task['prompt']},
    ], 'max_tokens': task.get('max_tokens', 4096), 'reasoning_effort': task.get('reasoning_effort','medium'), 'stream': False}).encode('utf-8')
    statuses = []
    for key_index, key in enumerate(keys):
        request = urllib.request.Request(URL, data=payload, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
        try:
            with request_slot():
                prepared=False
                def before_send():
                    nonlocal prepared
                    if guarded:
                        _attempt_callback(attempt_guard, 'before_reservation', key_index)
                        _attempt_callback(attempt_reserve, 'reserve', key_index)
                        _attempt_callback(attempt_guard, 'before_request', key_index)
                    prepared=True
                try:
                    try:
                        with metered_open(request,key,before_send,timeout=90) as response:
                            raw = response.read(MAX_RESPONSE_BYTES + 1)
                            if len(raw) > MAX_RESPONSE_BYTES:
                                raise ValueError('NVIDIA response exceeded byte limit')
                            result = json.loads(raw)
                    except urllib.error.HTTPError as exc:
                        if exc.code==429:meter.defer_key(key,exc.headers.get('Retry-After') if exc.headers else None)
                        raise
                finally:
                    if guarded and prepared:
                        _attempt_callback(attempt_guard, 'after_request', key_index)
            choice = result['choices'][0]
            content = choice['message'].get('content')
            if not isinstance(content, str) or not content.strip():
                raise ValueError('NVIDIA returned no text; consider increasing max_tokens or changing the model.')
            return {'id': task['id'], 'ok': True, 'model': MODEL, 'content': content, 'finish_reason': choice.get('finish_reason'), 'usage': result.get('usage')}
        except meter.KeyUnavailable:
            statuses.append('key rate limit or cooldown')
        except urllib.error.HTTPError as exc:
            statuses.append('HTTP %d' % exc.code)
        except meter.LimitUnavailable:
            statuses.append('shared rate limit unavailable');break
        except (urllib.error.URLError, TimeoutError, OSError):
            statuses.append('connection or timeout')
        except (ValueError, KeyError, IndexError, TypeError):
            statuses.append('unexpected or empty response')
    return {'id': task['id'], 'ok': False, 'error_code': 'NVIDIA_ALL_KEYS_FAILED', 'error': 'All configured NVIDIA keys failed; the task was not completed. Choose the best alternative and report this failure.', 'attempted_keys': len(keys), 'failure_reasons': statuses}


def delegate(arguments):
    tasks = arguments.get('tasks')
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= MAX_TASKS:
        raise ValueError('Provide between 1 and 16 tasks.')
    seen = set()
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get('id'), str) or not task['id'].strip() or len(task['id']) > 100:
            raise ValueError('Each task needs a nonempty id of at most 100 characters.')
        if task['id'] in seen:
            raise ValueError('Task ids must be unique.')
        seen.add(task['id'])
        if not isinstance(task.get('prompt'), str) or not 1 <= len(task['prompt']) <= 40000:
            raise ValueError('Each task needs a prompt of 1 to 40000 characters.')
        timeout=task.get('timeout_seconds',360)
        if type(timeout) is not int or not 30<=timeout<=900:
            raise ValueError('timeout_seconds must be an integer from 30 to 900.')
        effort = task.get('reasoning_effort','medium')
        if not isinstance(effort,str) or effort not in ('none','medium','high'):
            raise ValueError('reasoning_effort must be none, medium or high.')
        tokens = task.get('max_tokens', 4096)
        if type(tokens) is not int or not 128 <= tokens <= 32768:
            raise ValueError('max_tokens must be an integer from 128 to 32768.')
    def launch(task):
        try:
            result=bounded_role({'kind':'generic','task':task},task.get('timeout_seconds',360))
            if not isinstance(result,dict):raise ValueError('invalid_role_result')
            if 'id' not in result:result['id']=task['id']
            return result
        except Exception:
            return {'id':task['id'],'ok':False,'error_code':'NVIDIA_ROLE_START_FAILED','error':'The bounded NVIDIA role could not complete.'}
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_TASKS) as pool:
        futures = [pool.submit(launch, task) for task in tasks]
        return [future.result() for future in futures]


TOOL = {'name': 'delegate_nvidia', 'description': 'Send 1–16 independent, fully specified text tasks to NVIDIA NIM. Provide all needed context. Workers cannot browse, run commands, inspect files, or edit the workspace; verify their claims. Tasks and context are sent to NVIDIA. Shared limits: 16 agent leases and 80 actual request starts per rolling minute, at most 40 per key.', 'inputSchema': {'type': 'object', 'properties': {'tasks': {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': {'type': 'object', 'properties': {'id': {'type': 'string', 'minLength': 1, 'maxLength': 100}, 'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 40000}, 'max_tokens': {'type': 'integer', 'minimum': 128, 'maximum': 32768, 'default': 4096}, 'reasoning_effort': {'type':'string','enum':['none','medium','high'],'default':'medium'}, 'timeout_seconds': {'type':'integer','minimum':30,'maximum':900,'default':360}}, 'required': ['id', 'prompt'], 'additionalProperties': False}}}, 'required': ['tasks'], 'additionalProperties': False}}
OPENCODE_TOOL = {'name': 'delegate_opencode', 'description': 'Run a read-only OpenCode worker in a bounded process using NVIDIA Nemotron Ultra. It may read only copies of explicitly listed project text files; shell, network and editing are denied. Tasks and staged content are sent to NVIDIA. Requests share the 16-agent and 80-start-per-minute limits and ordered key failover.', 'inputSchema': {'type': 'object', 'properties': {'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 40000}, 'files': {'type': 'array', 'maxItems': 20, 'items': {'type': 'string'}, 'default': []}}, 'required': ['prompt'], 'additionalProperties': False}}


def dispatch(message):
    method = message.get('method')
    if method == 'initialize':
        requested = message.get('params', {}).get('protocolVersion', '2025-06-18')
        version = requested if requested in ('2025-06-18', '2025-03-26', '2024-11-05') else '2025-06-18'
        return {'protocolVersion': version, 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'eog-nvidia', 'version': '1.0.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        import nvidia_bug_review_mcp as review_mcp
        return {'tools': [TOOL, OPENCODE_TOOL, review_mcp.TOOL]}
    if method == 'tools/call':
        params = message.get('params', {})
        name = params.get('name')
        if name not in ('delegate_nvidia', 'delegate_opencode', 'nvidia_bug_review_team'):
            raise ValueError('Unknown tool.')
        try:
            arguments = params.get('arguments', {})
            if name == 'delegate_opencode':
                result = bounded_role({'kind':'opencode','prompt':arguments.get('prompt'),'files':arguments.get('files', [])},360)
            elif name == 'nvidia_bug_review_team':
                import nvidia_bug_review_mcp as review_mcp
                result = review_mcp.handle(arguments)
            else:
                result = delegate(arguments)
            return {'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False)}], 'isError': name == 'delegate_opencode' and not result.get('ok', False)}
        except (ValueError, RuntimeError, TimeoutError) as exc:
            detail='The NVIDIA review action failed.' if name=='nvidia_bug_review_team' else str(exc)
            return {'content': [{'type': 'text', 'text': detail}], 'isError': True}
    raise LookupError('Method not found')


def main():
    for line in sys.stdin:
        try:
            message = json.loads(line)
            if not isinstance(message, dict) or 'id' not in message:
                continue
            try:
                response = {'jsonrpc': '2.0', 'id': message['id'], 'result': dispatch(message)}
            except LookupError:
                response = {'jsonrpc': '2.0', 'id': message['id'], 'error': {'code': -32601, 'message': 'Method not found'}}
            except Exception:
                response = {'jsonrpc': '2.0', 'id': message['id'], 'error': {'code': -32603, 'message': 'Internal error'}}
            print(json.dumps(response), flush=True)
        except (ValueError, TypeError):
            print(json.dumps({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}), flush=True)


if __name__ == '__main__':
    main()







