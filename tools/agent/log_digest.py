"""Print a bounded, deduplicated diagnostic digest from a local log."""
import argparse
from collections import Counter
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
ERROR = re.compile(r'error|exception|caused by:|failed|fatal|missing|incompatible|outofmemory', re.I)
SECRET = re.compile(r'(?i)(authorization\s*[:=]\s*|(?:api[_-]?key|password|token|secret)\s*[:=]\s*)\S+')
TOKEN = re.compile(r'(?i)(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|sk-[A-Za-z0-9_-]{12,}|Bearer\s+\S+)')


def digest(path, limit=20):
    counts = Counter(); samples = {}
    with path.open(encoding='utf-8', errors='replace') as f:
        for i,line in enumerate(f,1):
            if not ERROR.search(line):
                continue
            line = TOKEN.sub('[REDACTED]', SECRET.sub(r'\1[REDACTED]',line.strip()))[:400]
            key = re.sub(r'^\[[^]]+\]\s*', '', line)
            if len(counts) >= 1000 and key not in counts:
                continue
            counts[key]+=1; samples.setdefault(key,(i,line))
    return [(count,*samples[key]) for key,count in counts.most_common(max(1,min(limit,50)))]


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('log'); p.add_argument('--limit',type=int,default=20); a=p.parse_args()
    path=(ROOT/a.log).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file(): p.error('Log must be an existing project-local file')
    for count,line,text in digest(path,a.limit): print(f'{count}x at line {line}: {text}')
    print('Heuristic only. Inspect relevant raw lines locally and review for secrets before sharing.')

if __name__=='__main__': main()
