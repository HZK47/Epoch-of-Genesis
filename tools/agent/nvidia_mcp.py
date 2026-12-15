"""Project-local MCP bridge for independent NVIDIA NIM text tasks."""
import concurrent.futures
import contextlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / '.cache' / 'agent' / 'nvidia-private'
KEY_FILE = PRIVATE / 'nvidia.env'
STATE = PRIVATE / 'limits'
URL = 'https://integrate.api.nvidia.com/v1/chat/completions'
MODEL = 'nvidia/nemotron-3-ultra-550b-a55b'
MAX_TASKS = 8
MAX_RPM = 40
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
    """At most eight requests in flight, shared by all bridge processes."""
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
    """Reserve a position in the shared, rolling 60-second request window."""
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        with file_lock(STATE / 'rate.lock'):
            now = time.time()
            state_path = STATE / 'requests.json'
            try:
                timestamps = json.loads(state_path.read_text(encoding='utf-8'))
                if not isinstance(timestamps, list):
                    raise ValueError('invalid state')
                timestamps = [float(t) for t in timestamps if now - 60 < float(t)]
            except FileNotFoundError:
                timestamps = []
            except (ValueError, TypeError, OSError):
                raise RuntimeError('Rate-limit state is unreadable; fix or remove requests.json after all NVIDIA tasks stop.')
            if len(timestamps) < MAX_RPM:
                timestamps.append(now)
                state_path.write_text(json.dumps(timestamps), encoding='utf-8')
                return
            delay = max(0.1, min(2.0, min(timestamps) + 60.05 - now))
        time.sleep(delay)
    raise TimeoutError('Timed out waiting for the NVIDIA rate limit.')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward authentication across an HTTP redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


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
    guarded = attempt_guard is not None or attempt_reserve is not None
    if guarded and (not callable(attempt_guard) or not callable(attempt_reserve)):
        raise ValueError('Guarded attempts require both a guard and durable budget reservation.')
    payload = json.dumps({'model': MODEL, 'messages': [
        {'role': 'system', 'content': 'You are an independent assistant for Epochs of Genesis. Work only from the supplied context. You have no browsing, filesystem or tools. Do not claim to have performed actions or checked facts. Distinguish evidence from inference; be concise and use English.'},
        {'role': 'user', 'content': task['prompt']},
    ], 'max_tokens': task.get('max_tokens', 4096), 'reasoning_effort': 'medium', 'stream': False}).encode('utf-8')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    statuses = []
    for key_index, key in enumerate(keys):
        request = urllib.request.Request(URL, data=payload, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
        try:
            with request_slot():
                reserve_request()
                if guarded:
                    _attempt_callback(attempt_guard, 'before_reservation', key_index)
                    _attempt_callback(attempt_reserve, 'reserve', key_index)
                    _attempt_callback(attempt_guard, 'before_request', key_index)
                try:
                    with opener.open(request, timeout=90) as response:
                        raw = response.read(MAX_RESPONSE_BYTES + 1)
                        if len(raw) > MAX_RESPONSE_BYTES:
                            raise ValueError('NVIDIA response exceeded byte limit')
                        result = json.loads(raw)
                finally:
                    if guarded:
                        _attempt_callback(attempt_guard, 'after_request', key_index)
            choice = result['choices'][0]
            content = choice['message'].get('content')
            if not isinstance(content, str) or not content.strip():
                raise ValueError('NVIDIA returned no text; consider increasing max_tokens or changing the model.')
            return {'id': task['id'], 'ok': True, 'model': MODEL, 'content': content, 'finish_reason': choice.get('finish_reason'), 'usage': result.get('usage')}
        except urllib.error.HTTPError as exc:
            statuses.append('HTTP %d' % exc.code)
        except (urllib.error.URLError, TimeoutError, OSError):
            statuses.append('connection or timeout')
        except (ValueError, KeyError, IndexError, TypeError):
            statuses.append('unexpected or empty response')
    return {'id': task['id'], 'ok': False, 'error_code': 'NVIDIA_ALL_KEYS_FAILED', 'error': 'All configured NVIDIA keys failed; the task was not completed. Choose the best alternative and report this failure.', 'attempted_keys': len(keys), 'failure_reasons': statuses}


def delegate(arguments):
    tasks = arguments.get('tasks')
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= MAX_TASKS:
        raise ValueError('Provide between 1 and 8 tasks.')
    seen = set()
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get('id'), str) or not task['id'].strip() or len(task['id']) > 100:
            raise ValueError('Each task needs a nonempty id of at most 100 characters.')
        if task['id'] in seen:
            raise ValueError('Task ids must be unique.')
        seen.add(task['id'])
        if not isinstance(task.get('prompt'), str) or not 1 <= len(task['prompt']) <= 40000:
            raise ValueError('Each task needs a prompt of 1 to 40000 characters.')
        tokens = task.get('max_tokens', 4096)
        if type(tokens) is not int or not 128 <= tokens <= 8192:
            raise ValueError('max_tokens must be an integer from 128 to 8192.')
    keys = settings()
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_TASKS) as pool:
        futures = [pool.submit(query, task, keys) for task in tasks]
        return [future.result() for future in futures]


TOOL = {'name': 'delegate_nvidia', 'description': 'Send 1–8 independent, fully specified text tasks to NVIDIA NIM. Provide all needed context. Workers cannot browse, run commands, inspect files, or edit the workspace; verify their claims. Tasks and context are sent to NVIDIA. Shared limits: 8 concurrent requests, 40 requests per rolling minute.', 'inputSchema': {'type': 'object', 'properties': {'tasks': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': {'type': 'object', 'properties': {'id': {'type': 'string', 'minLength': 1, 'maxLength': 100}, 'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 40000}, 'max_tokens': {'type': 'integer', 'minimum': 128, 'maximum': 8192, 'default': 4096}}, 'required': ['id', 'prompt'], 'additionalProperties': False}}}, 'required': ['tasks'], 'additionalProperties': False}}
OPENCODE_TOOL = {'name': 'delegate_opencode', 'description': 'Run a read-only OpenCode worker using NVIDIA Nemotron Ultra. It may read only copies of explicitly listed project text files; shell, network and editing are denied. Tasks and staged content are sent to NVIDIA. Requests share the eight-concurrent and 40-per-minute limits and ordered key failover.', 'inputSchema': {'type': 'object', 'properties': {'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 40000}, 'files': {'type': 'array', 'maxItems': 20, 'items': {'type': 'string'}, 'default': []}}, 'required': ['prompt'], 'additionalProperties': False}}


def dispatch(message):
    method = message.get('method')
    if method == 'initialize':
        requested = message.get('params', {}).get('protocolVersion', '2025-06-18')
        version = requested if requested in ('2025-06-18', '2025-03-26', '2024-11-05') else '2025-06-18'
        return {'protocolVersion': version, 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'eog-nvidia', 'version': '1.0.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [TOOL, OPENCODE_TOOL]}
    if method == 'tools/call':
        params = message.get('params', {})
        name = params.get('name')
        if name not in ('delegate_nvidia', 'delegate_opencode'):
            raise ValueError('Unknown tool.')
        try:
            arguments = params.get('arguments', {})
            if name == 'delegate_opencode':
                import opencode_agent
                result = opencode_agent.run(sys.modules[__name__], arguments.get('prompt'), arguments.get('files', []))
            else:
                result = delegate(arguments)
            return {'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False)}], 'isError': name == 'delegate_opencode' and not result.get('ok', False)}
        except (ValueError, RuntimeError, TimeoutError) as exc:
            return {'content': [{'type': 'text', 'text': str(exc)}], 'isError': True}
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
