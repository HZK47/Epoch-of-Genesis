"""Reproduce the pinned FML dependency lookup probe without launching Minecraft.

The original candidate remains untouched; the control changes only an in-memory
string. All inputs are project-local and verified against recorded hashes.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
RESULT=ROOT/'docs/research/arseng-fml-probe-results.json'


def checked(item):
    path=(ROOT/item['path']).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():raise ValueError('Missing or non-project input: '+item['path'])
    if 'sha256_lf' in item:
        actual=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest();expected=item['sha256_lf']
    else:
        with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
        expected=item['sha256']
    if actual!=expected:raise ValueError('Checksum mismatch: '+item['path'])
    return path


def main():
    try:
        data=json.loads(RESULT.read_text(encoding='utf-8'));files=[checked(x) for x in data['files']]
        if len(files)!=5:raise ValueError('Unexpected evidence input count')
        loader,core,toml,source,jar=files
        with zipfile.ZipFile(jar) as z:
            infos=z.infolist();jar_audit.validate_entries(infos)
            entries=[i for i in infos if i.filename=='META-INF/neoforge.mods.toml']
            if len(entries)!=1 or entries[0].file_size>jar_audit.MAX_METADATA:raise ValueError('Missing, ambiguous or oversized metadata')
        (ROOT/'.tmp').mkdir(exist_ok=True);out=Path(tempfile.mkdtemp(prefix='fml-probe-',dir=ROOT/'.tmp'));cp=os.pathsep.join(map(str,(loader,core,toml)))
        compile_result=subprocess.run(['javac','-cp',cp,'-d',str(out),str(source)],capture_output=True,text=True,encoding='utf-8',timeout=15)
        if compile_result.returncode:raise ValueError('Probe compilation failed: '+compile_result.stderr[-1000:])
        run=subprocess.run(['java','-cp',str(out)+os.pathsep+cp,'FmlDependencyProbe',str(jar)],capture_output=True,text=True,encoding='utf-8',timeout=15)
        if run.returncode:raise ValueError('Probe failed: '+run.stderr[-1000:])
        if run.stdout.replace('\r\n','\n')!=data['stdout'].replace('\r\n','\n'):raise ValueError('Probe output differs from recorded evidence')
        print('PASS: isolated FML dependency lookup matches recorded evidence; no Minecraft runtime was launched.')
        return 0
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
