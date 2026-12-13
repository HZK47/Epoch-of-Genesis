"""Incremental, local source index. No model calls or external services."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / '.cache' / 'agent' / 'context.sqlite3'
DIRS = ('docs', 'pack', 'companion/src', 'tools', 'tests', 'skills', '.github')
ROOT_FILES = ('AGENTS.md', 'CLAUDE.md', 'README.md')
EXT = {'.md', '.csv', '.java', '.js', '.ts', '.py', '.json', '.json5', '.toml', '.yaml', '.yml', '.properties', '.gradle', '.kts', '.mcmeta', '.snbt'}
SKIP = {'.git', '.cache', '.tmp', '.worktrees', 'build', 'run', 'runs', 'logs', 'world', '__pycache__', 'node_modules', '.gradle', 'saves', 'crash-reports'}
SCHEMA = '2'


def candidates(root):
    paths = [root / n for n in ROOT_FILES]
    for name in DIRS:
        base = root / name
        if base.is_dir() and not base.is_symlink():
            paths.extend(p for p in base.rglob('*') if p.suffix.lower() in EXT and not SKIP.intersection(p.relative_to(root).parts))
    for p in sorted(set(paths)):
        if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and p.stat().st_size <= 8 * 1024 * 1024:
            yield p


def chunks(path, data):
    text = data.decode('utf-8-sig', errors='replace')
    if path.suffix.lower() == '.csv':
        reader = csv.DictReader(io.StringIO(text, newline=''))
        _ = reader.fieldnames
        while True:
            start = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            body = '\n'.join(f'{key}: {value}' for key, value in row.items() if value)
            for i in range(0, len(body), 2400):
                yield start, reader.line_num, body[i:i+2400]
    else:
        lines = text.splitlines()
        for start in range(0, len(lines), 24):
            end = min(start+30, len(lines))
            body = '\n'.join(lines[start:end])
            for i in range(0, len(body), 2400):
                if body[i:i+2400].strip():
                    yield start+1, end, body[i:i+2400]


def connect(db):
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db, timeout=15)
    con.execute('PRAGMA busy_timeout=15000')
    con.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)')
    ver = con.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
    if ver != (SCHEMA,):
        con.executescript('DROP TABLE IF EXISTS files; DROP TABLE IF EXISTS corpus;')
        con.execute("INSERT OR REPLACE INTO meta VALUES ('schema', ?)", (SCHEMA,))
    con.execute('CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, sha TEXT, bytes INTEGER)')
    try:
        con.execute('CREATE VIRTUAL TABLE IF NOT EXISTS corpus USING fts5(path UNINDEXED, first UNINDEXED, last UNINDEXED, body)')
    except sqlite3.OperationalError as e:
        con.close()
        raise RuntimeError('Python SQLite must support FTS5; do not silently fall back to full-context reading') from e
    con.commit()
    return con


def refresh(con, root):
    changed = 0
    # Serialize writers and perform all updates atomically.
    with con:
        con.execute('BEGIN IMMEDIATE')
        previous = dict(con.execute('SELECT path, sha FROM files'))
        for path in candidates(root):
            rel = path.relative_to(root).as_posix()
            data = path.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            if previous.pop(rel, None) == sha:
                continue
            con.execute('DELETE FROM corpus WHERE path=?', (rel,))
            con.executemany('INSERT INTO corpus VALUES (?, ?, ?, ?)', ((rel, a, b, c) for a, b, c in chunks(path, data)))
            con.execute('INSERT OR REPLACE INTO files VALUES (?, ?, ?)', (rel, sha, len(data)))
            changed += 1
        for rel in previous:
            con.execute('DELETE FROM corpus WHERE path=?', (rel,))
            con.execute('DELETE FROM files WHERE path=?', (rel,))
    return {'changed_files': changed, 'removed_files': len(previous), 'indexed_files': con.execute('SELECT count(*) FROM files').fetchone()[0], 'chunks': con.execute('SELECT count(*) FROM corpus').fetchone()[0]}


def search(con, query, limit=6, budget=6000, prefix='', any_word=False):
    tokens = re.findall(r'[\w.-]+', query, flags=re.UNICODE)[:24]
    if not tokens:
        return []
    expression = (' OR ' if any_word else ' AND ').join('"' + t.replace('"', '""') + '"' for t in tokens)
    rows = con.execute('SELECT path, first, last, body FROM corpus WHERE corpus MATCH ? AND substr(path,1,length(?))=? ORDER BY bm25(corpus), path, first LIMIT ?', (expression, prefix, prefix, min(max(1,limit),30)))
    result = []
    remaining = min(max(200,budget),24000)
    for path, first, last, body in rows:
        overhead = len(path)+60
        if remaining <= overhead:
            break
        snippet = body[:min(remaining-overhead, 1800)]
        result.append({'path': path, 'first_line': first, 'last_line': last, 'text': snippet, 'truncated': len(snippet)<len(body)})
        remaining -= len(snippet)+overhead
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('index')
    q = sub.add_parser('search')
    q.add_argument('query'); q.add_argument('--limit',type=int,default=6); q.add_argument('--chars',type=int,default=6000); q.add_argument('--prefix',default=''); q.add_argument('--any',action='store_true')
    args = p.parse_args()
    with connect(DB) as con:
        stats = refresh(con, ROOT)
        value = stats if args.cmd == 'index' else search(con,args.query,args.limit,args.chars,args.prefix,args.any)
        print(json.dumps(value, ensure_ascii=True, indent=2))

if __name__ == '__main__':
    main()
