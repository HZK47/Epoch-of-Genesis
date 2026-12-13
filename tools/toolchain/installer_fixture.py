"""Exercise a pinned installer against an isolated pack and lawful MIT artifact."""
import functools
import hashlib
import http.server
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]
SHA256 = 'a8fbb24dc604278e97f4688e82d3d91a318b98efc08d5dbfcbcbcab6443d116c'
URL = 'https://github.com/packwiz/packwiz-installer-bootstrap/releases/download/v0.0.3/packwiz-installer-bootstrap.jar'

def run(args, cwd, env, timeout):
    process = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        result = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],timeout=15,check=False)
        if process.poll() is None: process.kill()
        process.wait(timeout=10)
        raise RuntimeError('fixture command timed out')
    if result: raise RuntimeError('fixture command failed with exit '+str(result))

def main():
    temp=ROOT/'.tmp';temp.mkdir(exist_ok=True)
    base=Path(tempfile.mkdtemp(prefix='installer-fixture-',dir=temp))
    source=base/'source';work=base/'work';profile=base/'profile'
    for d in (source,work,profile):d.mkdir()
    for name in ('pack.toml','index.toml'):shutil.copyfile(ROOT/'tests/fixtures/packwiz'/name,source/name)
    (source/'fixture').mkdir()
    (source/'fixture/acquisition.pw.toml').write_text(
        'name = "MIT installer acquisition fixture"\nfilename = "fixture.jar"\nside = "both"\n\n'
        '[download]\nurl = "'+URL+'"\nhash-format = "sha256"\nhash = "'+SHA256+'"\n',encoding='utf-8')
    env=os.environ.copy();env.update(TEMP=str(base),TMP=str(base),APPDATA=str(profile),LOCALAPPDATA=str(profile))
    exe=str(ROOT/'.tools/bin/packwiz.exe')
    run([exe,'--cache',str(ROOT/'.tools/packwiz-cache'),'--config',str(ROOT/'.tools/packwiz-config.toml'),'refresh'],source,env,30)
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args): pass
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(source)))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        url='http://127.0.0.1:'+str(server.server_port)+'/pack.toml'
        jar=ROOT/'.tools/bin/packwiz-installer-v0.5.14.jar'
        bootstrap=ROOT/'.tools/bin/packwiz-installer-bootstrap-v0.0.3.jar'
        run(['java','-Duser.home='+str(profile),'-jar',str(bootstrap),'--bootstrap-no-update','--bootstrap-main-jar',str(jar),'-g','-s','server',url],work,env,120)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
    downloaded=work/'fixture/fixture.jar'
    if hashlib.sha256(downloaded.read_bytes()).hexdigest()!=SHA256:
        raise RuntimeError('Downloaded fixture SHA-256 mismatch')
    print('PASS: installer and official MIT artifact hash; evidence directory',base.relative_to(ROOT))
    return 0

if __name__=='__main__':sys.exit(main())
