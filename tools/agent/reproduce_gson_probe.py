"""Reproduce the isolated Gson probe on fixed, checksum-verified project files.

This compiles and runs only the small local probe and Gson, not Minecraft or a mod.
It reads the five recorded archive entries and does not extract them.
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
RESULT=ROOT/'docs/research/gson-recipe-probe-results.json'
MAX_ENTRY=256*1024


def checked_file(name, expected, canonical_lf=False):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():raise ValueError('Missing or non-project input: '+name)
    if canonical_lf:
        actual=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    else:
        with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual != expected:raise ValueError('Checksum mismatch: '+name)
    return path


def main():
    try:
        data=json.loads(RESULT.read_text(encoding='utf-8'))
        gson=checked_file(data['gson_path'],data['gson_sha256'])
        source=checked_file(data['probe_source'],data['probe_source_sha256_lf'],canonical_lf=True)
        args=[]
        for item in data['artifact_entries']:
            jar=checked_file(item['artifact'],item['artifact_sha256'])
            with zipfile.ZipFile(jar) as z:
                infos=z.infolist();jar_audit.validate_entries(infos)
                matches=[i for i in infos if i.filename==item['entry']]
                if len(matches)!=1 or matches[0].file_size>MAX_ENTRY:raise ValueError('Missing, ambiguous or oversized probe entry')
            args.append(str(jar)+'!'+item['entry'])
        (ROOT/'.tmp').mkdir(exist_ok=True)
        output_dir=Path(tempfile.mkdtemp(prefix='gson-probe-',dir=ROOT/'.tmp'))
        compilation=subprocess.run(['javac','-cp',str(gson),'-d',str(output_dir),str(source)],capture_output=True,text=True,encoding='utf-8',timeout=30)
        if compilation.returncode:raise ValueError('Probe compilation failed: '+compilation.stderr[-1000:])
        run=subprocess.run(['java','-cp',str(output_dir)+os.pathsep+str(gson),'GsonRecipeProbe',*args],capture_output=True,text=True,encoding='utf-8',timeout=30)
        if run.returncode:raise ValueError('Probe failed: '+run.stderr[-1000:])
        if run.stdout.replace('\r\n','\n')!=data['probe_stdout'].replace('\r\n','\n'):raise ValueError('Probe output differs from recorded evidence')
        print('PASS: isolated Gson output matches the recorded evidence; no Minecraft runtime was launched.')
        return 0
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
