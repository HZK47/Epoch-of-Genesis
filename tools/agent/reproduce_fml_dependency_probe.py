"""Reproduce the pinned FML dependency lookup probe without launching Minecraft.

The original candidate remains untouched; the control changes only an in-memory
string. All inputs are project-local and verified against recorded hashes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import jar_audit
import artifact_rights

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
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--alternative',action='store_true',help='Check the 2.0.1-beta alternative instead of 2.1.1-beta')
        args=parser.parse_args()
        if args.alternative:
            data=json.loads((ROOT/'docs/research/arseng-alternative-fml-probe.json').read_text(encoding='utf-8'))
            cand=data['candidate'];items=data['tool_inputs']+[{'path':cand['cache_path'],'sha256':cand['sha256']}]
            expected_stdout=data['observed_stdout']
        else:
            data=json.loads(RESULT.read_text(encoding='utf-8'));items=data['files'];expected_stdout=data['stdout']
            cand={'record_id':'manifest:000571','sha256':items[-1]['sha256']}
        known=[]
        for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
            with (ROOT/'docs/research'/name).open(encoding='utf-8') as handle:
                known.extend(json.loads(line) for line in handle if line.strip())
        artifact_rights.assert_allowed(cand,artifact_rights.load_policy(known))
        files=[checked(x) for x in items]
        if len(files)!=5:raise ValueError('Unexpected evidence input count')
        loader,core,toml,source,jar=files
        with zipfile.ZipFile(jar) as z:
            infos=z.infolist();jar_audit.validate_entries(infos)
            entries=[i for i in infos if i.filename=='META-INF/neoforge.mods.toml']
            if len(entries)!=1 or entries[0].file_size>jar_audit.MAX_METADATA:raise ValueError('Missing, ambiguous or oversized metadata')
        (ROOT/'.tmp').mkdir(exist_ok=True);out=Path(tempfile.mkdtemp(prefix='fml-probe-',dir=ROOT/'.tmp'));cp=os.pathsep.join(map(str,(loader,core,toml)))
        compile_result=subprocess.run(['javac','-proc:none','-cp',cp,'-d',str(out),str(source)],capture_output=True,text=True,encoding='utf-8',timeout=15)
        if compile_result.returncode:raise ValueError('Probe compilation failed: '+compile_result.stderr[-1000:])
        run=subprocess.run(['java','-cp',str(out)+os.pathsep+cp,'FmlDependencyProbe',str(jar)],capture_output=True,text=True,encoding='utf-8',timeout=15)
        if run.returncode:raise ValueError('Probe failed: '+run.stderr[-1000:])
        if run.stdout.replace('\r\n','\n')!=expected_stdout.replace('\r\n','\n'):raise ValueError('Probe output differs from recorded evidence')
        print('PASS: isolated FML dependency lookup matches recorded evidence; no Minecraft runtime was launched.')
        return 0
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
