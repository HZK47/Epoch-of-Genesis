"""Run a read-only OpenCode worker through the shared NVIDIA rate limiter."""
import hmac
import http.server
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

EXE = Path('C:/EoG/.tools/opencode/node_modules/opencode-ai/bin/opencode.exe')
MAX_RUN_SECONDS = 300
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_PROCESS_OUTPUT_BYTES = 2 * 1024 * 1024


def private_parts(parts):
    names = (part.lower() for part in parts)
    return any(name in ('.cache', '.tmp', '.tools', '.git', '.worktrees', 'settings.local.json')
               or name == '.env' or name.startswith('.env.')
               or name.endswith(('.env', '.pem', '.key', '.jks')) for name in names)


def stage_files(root, job, files):
    if not isinstance(files, list) or len(files) > 20:
        raise ValueError('files must be a list of at most 20 project-relative paths.')
    root = root.resolve()
    staged = []
    total = 0
    for name in files:
        if not isinstance(name, str) or not name or '\x00' in name:
            raise ValueError('Invalid file path.')
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Only project-relative file paths are allowed.')
        if private_parts(relative.parts):
            raise ValueError('Private, tool, cache and environment paths cannot be staged.')
        source = (root / relative).resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            raise ValueError('A requested file is not a regular project file.')
        if private_parts(source.relative_to(root).parts):
            raise ValueError('Resolved private paths cannot be staged.')
        size = source.stat().st_size
        total += size
        if size > 200000 or total > 500000:
            raise ValueError('Files are limited to 200 KB each and 500 KB total.')
        content = source.read_text(encoding='utf-8')
        target = job / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
        staged.append(relative.as_posix())
    return staged


def read_permissions(job, staged):
    """Allow only staged files, in forms OpenCode may use on Windows."""
    rules = {'*': 'deny'}
    for name in staged:
        relative = Path(name)
        absolute = job / relative
        for pattern in (str(relative), relative.as_posix(), str(absolute), absolute.as_posix()):
            rules[pattern] = 'allow'
    return rules


def make_handler(bridge, keys, token, lease):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def failure(self, status, code, message):
            body = json.dumps({'error': {'message': message, 'type': 'server_error', 'code': code}}).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            borrowed=lease.borrow()
            try:borrowed.__enter__()
            except RuntimeError:
                return self.failure(503, 'NVIDIA_AGENT_LEASE_CLOSED', 'The OpenCode worker has stopped.')
            try:return self._do_POST()
            finally:borrowed.__exit__(None,None,None)

        def _do_POST(self):
            if not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token):
                return self.failure(401, 'unauthorized', 'Unauthorized local client.')
            if self.path != '/v1/chat/completions':
                return self.failure(404, 'not_found', 'Unsupported path.')
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 2000000:
                    raise ValueError('length')
                body = self.rfile.read(length)
                request_json = json.loads(body)
                if request_json.get('model') != bridge.MODEL:
                    raise ValueError('model')
                tokens = request_json.get('max_tokens', 4096)
                request_json['max_tokens'] = min(8192, max(128, int(tokens)))
                request_json['reasoning_effort'] = 'medium'
                body = json.dumps(request_json).encode('utf-8')
            except (ValueError, TypeError, AttributeError):
                return self.failure(400, 'bad_request', 'Invalid request or model.')
            for key in keys:
                request = urllib.request.Request(bridge.URL, data=body, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'Accept': 'text/event-stream, application/json'}, method='POST')
                try:
                    with bridge.request_slot():
                        with bridge.metered_open(request,key,timeout=90) as response:
                            content_type = response.headers.get('Content-Type', 'application/json')
                            is_stream = 'text/event-stream' in content_type.lower()
                            if not is_stream:
                                # read1() can silently hit EOF before Content-Length. Buffer and
                                # validate bounded JSON before promising success to OpenCode.
                                try:
                                    raw = response.read(MAX_STREAM_BYTES + 1)
                                    if len(raw) > MAX_STREAM_BYTES:
                                        raise ValueError('response exceeds limit')
                                    length_header = response.headers.get('Content-Length')
                                    if length_header is not None:
                                        expected = int(length_header)
                                        if expected < 0 or expected != len(raw):
                                            raise ValueError('response length mismatch')
                                    parsed = json.loads(raw)
                                    if not isinstance(parsed, dict):
                                        raise ValueError('response is not a JSON object')
                                except (OSError, TimeoutError, EOFError, http.client.HTTPException, ValueError, TypeError):
                                    self.server.stream_interrupted = True
                                    self.failure(502, 'NVIDIA_RESPONSE_INCOMPLETE', 'NVIDIA response was incomplete or invalid.')
                                    return
                                self.send_response(response.status)
                                self.send_header('Content-Type', content_type)
                                self.send_header('Content-Length', str(len(raw)))
                                self.send_header('Connection', 'close')
                                self.end_headers()
                                self.wfile.write(raw)
                                return
                            self.send_response(response.status)
                            self.send_header('Content-Type', content_type)
                            self.send_header('Connection', 'close')
                            self.end_headers()
                            complete = False
                            interrupted = False
                            previous = b''
                            streamed = 0
                            try:
                                while True:
                                    chunk = response.read1(8192)
                                    if not chunk:
                                        break
                                    streamed += len(chunk)
                                    if streamed > MAX_STREAM_BYTES:
                                        interrupted = True
                                        break
                                    if is_stream and b'data: [DONE]' in previous + chunk:
                                        complete = True
                                    previous = (previous + chunk)[-64:]
                                    self.wfile.write(chunk)
                                    self.wfile.flush()
                            except (OSError, TimeoutError, EOFError, http.client.HTTPException, ValueError):
                                interrupted = True
                            if interrupted or not complete:
                                # The response has started; do not retry another key or claim success.
                                self.server.stream_interrupted = True
                            return
                except bridge.meter.KeyUnavailable:
                    continue
                except bridge.meter.LimitUnavailable:
                    self.failure(503, 'NVIDIA_RATE_UNAVAILABLE', 'The shared NVIDIA rate limiter is unavailable.');return
                except urllib.error.HTTPError as exc:
                    if exc.code==429:bridge.meter.defer_key(key,exc.headers.get('Retry-After') if exc.headers else None)
                    continue
                except (urllib.error.URLError, OSError, TimeoutError):
                    continue
            self.server.all_keys_failed = True
            self.failure(400, 'NVIDIA_ALL_KEYS_FAILED', 'All configured NVIDIA keys failed; Claude must choose the next action.')
    return Handler


def bounded_output(proc, timeout):
    """Drain both subprocess pipes with bounded memory and a wall-clock deadline."""
    parts = [bytearray(), bytearray()]
    exceeded = threading.Event()
    def drain(pipe, index):
        try:
            while True:
                chunk = pipe.read(8192)
                if not chunk:
                    return
                available = MAX_PROCESS_OUTPUT_BYTES - len(parts[index])
                if available > 0:
                    parts[index].extend(chunk[:available])
                if len(chunk) > available:
                    exceeded.set()
        except (OSError, ValueError):
            exceeded.set()
        finally:
            try:
                pipe.close()
            except (OSError, ValueError):
                pass
    readers = [threading.Thread(target=drain, args=(proc.stdout, 0), daemon=True),
               threading.Thread(target=drain, args=(proc.stderr, 1), daemon=True)]
    for reader in readers:
        reader.start()
    deadline = time.monotonic() + timeout
    reason = None
    while proc.poll() is None:
        if exceeded.is_set():
            reason = 'OPENCODE_OUTPUT_LIMIT'; break
        if time.monotonic() >= deadline:
            reason = 'OPENCODE_TIMEOUT'; break
        try:
            proc.wait(timeout=min(0.2, max(0.01, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            pass
    if reason:
        if os.name == 'nt':
            try:
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=15)
    for reader in readers:
        reader.join(timeout=5)
    if any(reader.is_alive() for reader in readers):
        reason = reason or 'OPENCODE_OUTPUT_INTERRUPTED'
    if exceeded.is_set():
        reason = reason or 'OPENCODE_OUTPUT_LIMIT'
    return bytes(parts[0]), reason


def run(bridge, prompt, files):
    # The bridge invokes this only inside its bounded kill-on-close role job.
    with bridge.agent_lease() as lease:return _run(bridge,prompt,files,lease)

def _run(bridge, prompt, files, lease):
    if not isinstance(prompt, str) or not 1 <= len(prompt) <= 40000:
        raise ValueError('Provide a prompt of 1 to 40000 characters.')
    keys = bridge.settings()
    if not EXE.is_file():
        raise ValueError('The project-local OpenCode executable is missing.')
    root = bridge.ROOT
    job_root = root / '.tmp' / 'opencode-jobs'
    job_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='job-', dir=job_root) as directory:
        job = Path(directory).resolve()
        staged = stage_files(root, job, files)
        # Inherit only the variables necessary to start Windows processes. Never pass NVIDIA keys.
        env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATH', 'PATHEXT', 'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE') if k in os.environ}
        opencode_cache = root / '.cache' / 'opencode-agent'
        for variable, part in [('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','data'),('XDG_CACHE_HOME','cache'),('XDG_STATE_HOME','state'),('APPDATA','appdata'),('LOCALAPPDATA','localappdata')]:
            path = opencode_cache / part
            path.mkdir(parents=True, exist_ok=True)
            env[variable] = str(path)
        env['TEMP'] = env['TMP'] = str(root / '.tmp')
        env['GIT_CONFIG_NOSYSTEM'] = '1'
        env['GIT_CONFIG_GLOBAL'] = os.devnull
        env['OPENCODE_DISABLE_MODELS_FETCH'] = 'true'
        env['OPENCODE_DISABLE_AUTOUPDATE'] = 'true'
        # Keep OpenCode's project discovery and snapshots inside this disposable job.
        init = subprocess.run(['git', '-C', str(job), 'init', '--quiet', '--template='], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
        if init.returncode:
            raise ValueError('Could not initialize the isolated OpenCode job.')
        commit = subprocess.run(['git', '-C', str(job), '-c', 'user.name=EoG isolated worker', '-c', 'user.email=worker@localhost', 'commit', '--quiet', '--allow-empty', '-m', 'Initialize isolated worker'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
        if commit.returncode:
            raise ValueError('Could not initialize isolated OpenCode project history.')
        token = secrets.token_urlsafe(32)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), make_handler(bridge, keys, token, lease))
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env['OPENCODE_CONFIG_CONTENT'] = json.dumps({'provider': {'eog': {'npm': '@ai-sdk/openai-compatible', 'name': 'EoG NVIDIA', 'options': {'baseURL': 'http://127.0.0.1:%d/v1' % server.server_port, 'apiKey': token}, 'models': {bridge.MODEL: {'name': 'Nemotron Ultra'}}}}, 'permission': {'*': 'deny', 'read': read_permissions(job, staged), 'external_directory': 'deny'}})
            task = 'Read-only task. Only the explicitly staged files may be read. Do not modify files or use network or shell tools. State uncertainty. Staged files: ' + ', '.join(staged) + '\n\n' + prompt
            command = [str(EXE), 'run', '--pure', '--dir', str(job), '--model', 'eog/' + bridge.MODEL, '--format', 'json', task]
            proc = subprocess.Popen(command, cwd=job, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            stdout, output_error = bounded_output(proc, MAX_RUN_SECONDS)
            if output_error:
                return {'ok': False, 'error_code': output_error, 'error': 'OpenCode exceeded its deadline or output budget, or its output was incomplete.'}
            texts = []
            errors = []
            for line in stdout.decode('utf-8', errors='replace').splitlines():
                try:
                    event = json.loads(line)
                    if event.get('type') == 'text':
                        texts.append(event.get('part', {}).get('text', ''))
                    if event.get('type') == 'error':
                        errors.append('OpenCode reported a provider or execution error.')
                except (ValueError, AttributeError):
                    continue
            if getattr(server, 'stream_interrupted', False):
                return {'ok': False, 'error_code': 'OPENCODE_STREAM_INTERRUPTED', 'error': 'NVIDIA stream was interrupted or incomplete; the result was not accepted.'}
            if (proc.returncode or errors or not texts) and getattr(server, 'all_keys_failed', False):
                return {'ok': False, 'error_code': 'NVIDIA_ALL_KEYS_FAILED', 'error': 'All configured NVIDIA keys failed; Claude must choose the next action.'}
            if proc.returncode or errors or not texts:
                return {'ok': False, 'error_code': 'OPENCODE_FAILED', 'error': 'OpenCode could not complete the task. Check NVIDIA keys, model access, and local setup.'}
            return {'ok': True, 'model': bridge.MODEL, 'content': '\n'.join(texts)[:100000], 'staged_files': staged}
        finally:
            server.shutdown()
            server.server_close()


