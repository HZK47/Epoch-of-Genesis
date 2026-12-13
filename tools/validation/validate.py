"""Validate project data formats; JavaScript checks syntax only, never KubeJS APIs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]
FORMATS = {'.json': 'JSON', '.mcmeta': 'JSON', '.toml': 'TOML', '.snbt': 'SNBT', '.js': 'JavaScript'}


def reject_constant(value):
    raise ValueError(f'Non-finite JSON number: {value}')


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def validate(path):
    """Return (format, error); an empty error means the syntax check passed."""
    kind = FORMATS.get(path.suffix.lower())
    if not kind:
        raise ValueError(f'Unsupported file type: {path}')
    try:
        if kind == 'JavaScript':
            node = shutil.which('node')
            if not node:
                raise RuntimeError('Node is required for JavaScript syntax checks')
            result = subprocess.run([node, '--check', str(path)], cwd=ROOT, capture_output=True,
                                    text=True, encoding='utf-8', errors='replace', timeout=15)
            if result.returncode:
                raise ValueError(result.stderr.strip() or f'Node exited {result.returncode}')
        else:
            text = path.read_text(encoding='utf-8')
            if kind == 'JSON':
                json.loads(text, parse_constant=reject_constant, object_pairs_hook=unique_keys)
            elif kind == 'TOML':
                tomllib.loads(text)
            else:
                try:
                    import nbtlib
                except ImportError as exc:
                    raise RuntimeError('SNBT parser nbtlib is missing; run toolchain setup') from exc
                nbtlib.parse_nbt(text)
    except Exception as exc:
        return kind, f'{type(exc).__name__}: {exc}'
    return kind, ''


def files(paths):
    result = set()
    for value in paths:
        path = Path(value).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError(f'Path must be inside project root: {value}')
        if path.is_file():
            if path.suffix.lower() not in FORMATS:
                raise ValueError(f'Unsupported file type: {value}')
            result.add(path)
        elif path.is_dir():
            result.update(p for p in path.rglob('*') if p.is_file() and not p.is_symlink()
                          and p.suffix.lower() in FORMATS and p.resolve().is_relative_to(ROOT))
        else:
            raise ValueError(f'Path does not exist: {value}')
    return sorted(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='+', help='Project-local files or directories')
    args = parser.parse_args()
    try:
        paths = files(args.paths)
    except ValueError as exc:
        parser.error(str(exc))
    failures = 0
    for path in paths:
        kind, error = validate(path)
        print(f'{"FAIL" if error else "PASS"} {kind} {path.relative_to(ROOT)}')
        if error:
            print(error)
            failures += 1
    print(f'checked={len(paths)} failed={failures}; JavaScript is syntax-only, not KubeJS runtime validation')
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
