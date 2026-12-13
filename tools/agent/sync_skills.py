"""Materialize identical portable skills for Codex and Claude Code; never overwrite drift."""
import argparse
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[2]


def sync(check=False):
    mismatches=[]; copied=0
    for source in sorted((ROOT/'skills').glob('eog-*/SKILL.md')):
        for base in ('.agents/skills','.claude/skills'):
            for file in sorted(source.parent.rglob('*')):
                if not file.is_file(): continue
                dest=ROOT/base/file.relative_to(ROOT/'skills')
                if not dest.resolve().is_relative_to(ROOT): raise ValueError('Skill target escapes root')
                if dest.exists():
                    if not dest.is_file() or dest.read_bytes()!=file.read_bytes(): mismatches.append(str(dest.relative_to(ROOT)))
                elif check: mismatches.append(str(dest.relative_to(ROOT)))
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(file,dest); copied+=1
    print(f'copied={copied} mismatches={len(mismatches)}')
    for path in mismatches: print(path)
    return 1 if mismatches else 0

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--check',action='store_true'); a=p.parse_args(); sys.exit(sync(a.check))
