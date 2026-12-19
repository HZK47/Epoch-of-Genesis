"""Boots the disposable server in .tmp/prod-server, runs console commands over localhost RCON (disposable password, properties restored afterwards), then stops it. Usage: rcon_boot.py CMD [CMD...]. Root-local and bounded."""
import os, re, socket, struct, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / '.tmp' / 'prod-server'
PROPS = SERVER / 'server.properties'
PORT = 25575
PASSWORD = 'eogdisposable'
BOOT_SECONDS = 1500
SETTLE_SECONDS = 45
REPLY_SECONDS = 1500
commands = sys.argv[1:]

def rcon(sock, ptype, body, rid=1):
    data = struct.pack('<ii', rid, ptype) + body.encode() + b'\x00\x00'
    sock.sendall(struct.pack('<i', len(data)) + data)
    raw = b''
    while len(raw) < 4:
        raw += sock.recv(4 - len(raw))
    n = struct.unpack('<i', raw)[0]
    payload = b''
    while len(payload) < n:
        payload += sock.recv(n - len(payload))
    return struct.unpack('<ii', payload[:8]), payload[8:-2].decode('utf-8', 'replace')

(SERVER / 'logs' / 'latest.log').unlink(missing_ok=True)
original = PROPS.read_text(encoding='utf-8')
props = original
for key, value in (('enable-rcon', 'true'), ('rcon.password', PASSWORD), ('server-ip', '127.0.0.1'), ('level-seed', '424242')):
    props = re.sub(r'(?m)^%s=.*$' % re.escape(key), '%s=%s' % (key, value), props)
PROPS.write_text(props, encoding='utf-8')
log = open(ROOT / '.tmp' / 'rcon_server.out', 'wb')
proc = subprocess.Popen(['java', '@user_jvm_args.txt', '@libraries/net/neoforged/neoforge/21.1.268/win_args.txt', 'nogui'],
                        cwd=SERVER, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
report = []
try:
    deadline = time.time() + BOOT_SECONDS
    done = False
    while time.time() < deadline and proc.poll() is None:
        text = (SERVER / 'logs' / 'latest.log').read_text(encoding='utf-8', errors='replace') if (SERVER / 'logs' / 'latest.log').exists() else ''
        if re.search(r'Done \(', text):
            done = True
            break
        time.sleep(5)
    report.append('boot: ' + ('Done' if done else 'NOT REACHED'))
    if done:
        time.sleep(SETTLE_SECONDS)  # a big pack keeps the server thread busy for a while after 'Done'
        sock = socket.create_connection(('127.0.0.1', PORT), timeout=REPLY_SECONDS)
        (_, t), _ = rcon(sock, 3, PASSWORD)
        for c in commands:
            (_, _), reply = rcon(sock, 2, c, 2)
            report.append('> ' + c)
            report.append('  ' + reply[:400].replace('\n', ' | '))
        rcon(sock, 2, 'stop', 3)
        sock.close()
        try:
            proc.wait(90)
            report.append('shutdown: graceful')
        except subprocess.TimeoutExpired:
            report.append('shutdown: still running after 90 s')
finally:
    if proc.poll() is None:
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
        report.append('process tree killed by PID %d' % proc.pid)
    PROPS.write_text(original, encoding='utf-8')
    log.close()
(ROOT / '.tmp' / 'rcon_out.txt').write_text('\n'.join(report) + '\n', encoding='utf-8')
print('\n'.join(report))
