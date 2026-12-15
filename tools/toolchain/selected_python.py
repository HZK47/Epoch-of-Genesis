"""Validate explicit, already-provisioned project-local Python selections."""
import json
import os
from pathlib import Path
import re
import sys

TAG = re.compile(r'[a-z0-9][a-z0-9_-]{0,47}\Z')
MARKER={'schema':'eog-local-python-install/v1','version':'3.13.17','archive_sha256':'b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f'}

def unique_pairs(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:raise ValueError('python_selection_duplicate_marker')
        obj[key]=value
    return obj

def select(root, tag, *, require_current=True):
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError('invalid_python_tag')
    root = Path(root).resolve(strict=True)
    install = root / '.tools' / 'python-local' / 'installs' / tag
    runtime=install/'runtime';venv=install/'venv'
    executable=venv/'Scripts'/'python.exe';base=runtime/'python.exe'
    marker=install/'complete.json';cfg=venv/'pyvenv.cfg'
    for path in (install, runtime, base, venv, venv/'Scripts', executable, marker, cfg):
        current = path
        while current != root:
            st = current.lstat()
            if current.is_symlink() or getattr(st, 'st_file_attributes', 0) & 0x400:
                raise ValueError('python_selection_reparse_refused')
            current = current.parent
    if not executable.is_file() or not base.is_file() or not marker.is_file() or not cfg.is_file():
        raise ValueError('python_selection_incomplete')
    if marker.stat().st_size>4096 or cfg.stat().st_size>16384:raise ValueError('python_selection_metadata_oversize')
    if json.loads(marker.read_text(encoding='utf-8-sig'),object_pairs_hook=unique_pairs)!=MARKER:
        raise ValueError('python_selection_marker_mismatch')
    config={}
    for line in cfg.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        if '=' not in line:raise ValueError('python_selection_config_invalid')
        key,value=line.split('=',1);key=key.strip().casefold()
        if not key or key in config:raise ValueError('python_selection_config_invalid')
        config[key]=value.strip()
    norm=lambda value:os.path.normcase(os.path.normpath(str(value)))
    if (norm(config.get('home',''))!=norm(runtime) or norm(config.get('executable',''))!=norm(base) or
        config.get('version')!='3.13.17' or config.get('include-system-site-packages','').casefold()!='false'):
        raise ValueError('python_selection_config_mismatch')
    if require_current:
        if (not os.path.samefile(sys.executable, executable) or not os.path.samefile(sys._base_executable,base) or
            norm(sys.prefix)!=norm(venv) or norm(sys.base_prefix)!=norm(runtime) or sys.version_info[:3]!=(3,13,17)):
            raise ValueError('python_selection_interpreter_mismatch')
    return executable
