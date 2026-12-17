"""Build a reduced mod set for the disposable server from root mod ids and their required dependencies.

Usage: mod_subset.py --src .tmp/prod-server/mods-full --dst .tmp/prod-server/mods ROOT_ID [ROOT_ID ...]
Follows required AND optional dependencies, because mods with soft deps on absent classes crash at load. Copies jars (never moves); skips minecraft, neoforge and java. Prints what it copied and any missing ids.
Rights-held mod jars are never opened.
"""
import argparse
import re
import shutil
import tomllib
import zipfile
from pathlib import Path

from run_bounded import ROOT

HELD = ('incendium', 'nullscape', 'structory', 'terralith')
BUILTIN = {'minecraft', 'neoforge', 'java'}


def _entries(zf, j):
    """Yield (toml_dict, outer_jar) for the jar's own descriptor and for nested jar-in-jar descriptors."""
    import io
    try:
        yield tomllib.loads(zf.read('META-INF/neoforge.mods.toml').decode('utf-8', 'replace')), j, True
    except Exception:
        pass
    for n in zf.namelist():
        if n.startswith('META-INF/jarjar/') and n.endswith('.jar'):
            try:
                inner = zipfile.ZipFile(io.BytesIO(zf.read(n)))
                yield tomllib.loads(inner.read('META-INF/neoforge.mods.toml').decode('utf-8', 'replace')), j, False
            except Exception:
                continue


def _ver(v):
    import re
    return tuple(int(x) for x in re.findall(r'\d+', str(v))[:4]) if re.search(r'\d', str(v)) else ()


def index(src):
    ids, best = {}, {}
    for j in sorted(src.glob('*.jar')):
        if any(h in j.name.lower() for h in HELD):
            continue
        try:
            zf = zipfile.ZipFile(j)
        except Exception:
            continue
        for d, outer, own in _entries(zf, j):
            deps = []
            dd = d.get('dependencies', {})
            for mid, lst in (dd.items() if isinstance(dd, dict) else []):
                for dep in lst:
                    if str(dep.get('type', 'required')).lower() in ('required', 'optional') and dep.get('modId') not in BUILTIN:
                        deps.append(dep['modId'])
            for m in d.get('mods', []):
                key = (own, _ver(m.get('version', '')))
                if m['modId'] not in best or key > best[m['modId']]:
                    best[m['modId']] = key
                    ids[m['modId']] = (outer, deps)
    return ids


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--src', required=True)
    ap.add_argument('--dst', required=True)
    ap.add_argument('roots', nargs='+')
    a = ap.parse_args()
    src, dst = (ROOT / a.src).resolve(), (ROOT / a.dst).resolve()
    if not (src.is_relative_to(ROOT) and dst.is_relative_to(ROOT)):
        raise SystemExit('paths must be inside the project')
    dst.mkdir(exist_ok=True)
    ids = index(src)
    todo, seen, missing, copied = list(a.roots), set(), [], set()
    while todo:
        m = todo.pop()
        if m in seen:
            continue
        seen.add(m)
        if m not in ids:
            missing.append(m)
            continue
        j, deps = ids[m]
        if j.name not in copied:
            shutil.copy2(j, dst / j.name)
            copied.add(j.name)
        todo += deps
    print('copied', len(copied))
    print('missing', sorted(missing))


if __name__ == '__main__':
    main()
