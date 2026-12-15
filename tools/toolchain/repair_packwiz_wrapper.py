"""Repair only the project-local Packwiz wrapper using the pinned local Go."""
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import setup

def main():
    env = os.environ.copy()
    tools = setup.TOOLS
    env.update({'GOPATH':str(tools/'gopath'), 'GOMODCACHE':str(tools/'gomodcache'),
        'GOCACHE':str(tools/'gocache'), 'GOBIN':str(tools/'bin'), 'GOTOOLCHAIN':'local',
        'GOENV':'off', 'APPDATA':str(tools/'go-appdata'), 'TEMP':str(setup.ROOT/'.tmp'), 'TMP':str(setup.ROOT/'.tmp')})
    for name in ('GOPATH','GOMODCACHE','GOCACHE','GOBIN','APPDATA','TEMP'):
        path=Path(env[name]); setup.require_safe_project_path(path); path.mkdir(parents=True,exist_ok=True)
    setup.require_safe_project_path(setup.GO)
    found=subprocess.run([str(setup.GO),'version'],env=env,cwd=setup.ROOT,text=True,capture_output=True,timeout=20,check=True).stdout
    if setup.LOCK['go']['version'] not in found: raise RuntimeError('Unexpected Go version')
    print('Packwiz wrapper ready:',setup.build_packwiz_wrapper(env))

if __name__ == '__main__': main()