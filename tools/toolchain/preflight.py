"""Bounded, noninteractive readiness checks. Full checks may use the network."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import run_bounded
import preflight_test_shards
LOCK = json.loads((ROOT / 'tools/toolchain/lock.json').read_text(encoding='utf-8'))
results = []

def check(name, function):
    try:
        detail = function()
        results.append({'check': name, 'status': 'PASS', 'detail': str(detail)})
    except Exception as exc:
        results.append({'check': name, 'status': 'FAIL', 'detail': str(exc)})

def command(args, cwd=ROOT, timeout=25, env=None):
    p = subprocess.Popen(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                         start_new_session=os.name != 'nt',
                         creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0)
    try:
        stdout, stderr = p.communicate(timeout=timeout)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        run_bounded.stop_tree(p)
        p.communicate(timeout=10)
        raise
    if p.returncode:
        raise RuntimeError('exit ' + str(p.returncode) + ': ' + (stdout + stderr)[-1500:])
    return (stdout + stderr).strip().splitlines()[0]

def fts():
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE VIRTUAL TABLE t USING fts5(text)')
        db.execute("INSERT INTO t VALUES ('epoch genesis')")
        if db.execute("SELECT COUNT(*) FROM t WHERE t MATCH 'genesis'").fetchone()[0] != 1:
            raise RuntimeError('FTS query failed')
    return 'SQLite ' + sqlite3.sqlite_version + ' FTS5 query passed'

def file_hash(path, expected):
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != expected:
        raise RuntimeError('SHA-256 mismatch: ' + str(path))
    return got

def go_environment():
    env = os.environ.copy()
    env['APPDATA'] = str(ROOT / '.tools/go-appdata')
    Path(env['APPDATA']).mkdir(parents=True, exist_ok=True)
    return env

def go_telemetry_path():
    value = command([str(ROOT/'.tools/go/bin/go.exe'), 'env', 'GOTELEMETRYDIR'], env=go_environment())
    actual = Path(value).resolve()
    if not actual.is_relative_to((ROOT/'.tools/go-appdata').resolve()):
        raise RuntimeError('Go telemetry is outside the project-local Go configuration')
    return str(actual.relative_to(ROOT))

def project_tests(python_exec, python_tag):
    report,path=preflight_test_shards.run_agent_shards(ROOT,python_exec,run_bounded.stop_tree,timeout=120,scope='project',python_tag=python_tag)
    relative=path.relative_to(ROOT).as_posix()
    if report['failed']:
        failed=[item['module']+':'+str(item['reason']) for item in report['records'] if item['status']!='PASS']
        raise RuntimeError(str(report['failed'])+' module(s) failed: '+', '.join(failed)+'; details: '+relative)
    return str(report['passed'])+' isolated Python and PowerShell test shards passed; details: '+relative

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--full', action='store_true', help='Resolve and run build checks; network may be required')
    parser.add_argument('--development', action='store_true', help='Check retained development tools and offline compilation; does not run the full historical suite')
    parser.add_argument('--python-tag', help='Use an explicitly provisioned project-local interpreter')
    args = parser.parse_args()
    if args.full and args.development:
        parser.error('--full and --development cannot be combined')
    if args.python_tag is not None:
        from selected_python import select
        selected = select(ROOT, args.python_tag)
        python_exec = str(selected)
        check('Selected Python', lambda: python_exec)
    else:
        python_exec = str(ROOT/'.tools/venv/Scripts/python.exe')
    check('Python 3.13', lambda: sys.version.split()[0] if sys.version_info[:2] == (3,13) else (_ for _ in ()).throw(RuntimeError('Python 3.13 required for pinned Windows wheels')))
    check('SQLite FTS5', fts)
    check('SNBT parser', lambda: command([python_exec, '-c', "import nbtlib,numpy; assert nbtlib.__version__ == '2.0.4'; assert numpy.__version__ == '2.2.6'; nbtlib.parse_nbt('{value:1b}'); print('nbtlib 2.0.4 with numpy 2.2.6')"]))
    check('Node.js', lambda: command(['node', '--version']))
    check('Git', lambda: command(['git', '--version']))
    check('Claude Code CLI', lambda: command(['claude', '--version']))
    check('JDK 21', lambda: java_version())
    check('Go', lambda: version_check([str(ROOT/'.tools/go/bin/go.exe'), 'version'], LOCK['go']['version'], env=go_environment()))
    check('Go telemetry containment', go_telemetry_path)
    check('Packwiz', lambda: command([str(ROOT/'.tools/bin/packwiz.exe'), '--help']))
    check('Packwiz project wrapper', lambda: command([str(ROOT/'.tools/wrappers/packwiz.exe'), '--help']))
    installer = LOCK['packwiz_installer_bootstrap']
    check('Packwiz installer bootstrap archive', lambda: file_hash(ROOT/'.tools/bin'/installer['filename'],installer['sha256']))
    installer_core = LOCK['packwiz_installer']
    check('Packwiz installer archive', lambda: file_hash(ROOT/'.tools/bin'/installer_core['filename'],installer_core['sha256']))
    check('Official wrapper jar', lambda: file_hash(ROOT/'companion/gradle/wrapper/gradle-wrapper.jar', '7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172'))
    check('Skill copies', lambda: command([sys.executable, str(ROOT/'tools/agent/sync_skills.py'), '--check']))
    check('Claude engineering settings', lambda: command([sys.executable, str(ROOT/'tools/agent/engineering_setup.py'), '--check'], timeout=60))
    check('Java language server distribution', lambda: command([sys.executable, str(ROOT/'tools/claude-jdtls-plugin/install_jdtls.py'), '--verify'], timeout=90))
    if args.development:
        for directory, name in [('tests/agent','test_engineering_setup.py'), ('tests/agent','test_mod_downloads.py'), ('tests/agent','test_pixel_workflow.py'), ('tests/research_fetch','test_fetch.py')]:
            check('Development tests: '+name, lambda directory=directory, name=name: command([python_exec, '-I', '-B', '-m', 'unittest', 'discover', '-s', directory, '-p', name, '-v'], timeout=120))
        check('Companion offline compile and tests', lambda: command([sys.executable, str(ROOT/'tools/agent/run_bounded.py'), '--seconds', '1200', '--cwd', 'companion', '--', 'cmd', '/d', '/c', 'gradlew.bat', '--offline', '--no-daemon', '--console=plain', 'compileJava', 'test'], timeout=1250))
    else:
        check('Project test shards', lambda: project_tests(python_exec, args.python_tag))
    # Do not claim the entire contract passes merely because local commands exist.
    if args.full:
        check('Companion compile and pure tests', lambda: command([sys.executable, str(ROOT/'tools/agent/run_bounded.py'), '--seconds', '1200', '--cwd', 'companion', '--', 'cmd', '/d', '/c', 'gradlew.bat', '--no-daemon', '--console=plain', 'compileJava', 'test'], timeout=1250))
        check('Packwiz fixture refresh and export', pack_fixture)
        check('Packwiz installer and licensed acquisition fixture', lambda: command([sys.executable,str(ROOT/'tools/toolchain/installer_fixture.py')],timeout=180))
    elif not args.development:
        results.append({'check':'Full dependency and fixture verification', 'status':'BLOCKED', 'detail':'Run preflight.ps1 -Full; full checks can access the network.'})
    # Cross-workflow checks are maintained as an explicit, reviewable ledger.
    # Mark a check PASS only after its evidence is recorded in READINESS.md.
    if not args.development:
        ledger=json.loads((ROOT/'tools/toolchain/readiness.json').read_text(encoding='utf-8'))
        for item in ledger['checks']:
            if item.get('status') not in ('PASS','FAIL','BLOCKED') or not item.get('detail'):
                raise RuntimeError('Invalid readiness ledger entry')
            results.append(item)
    else:
        print('Development checks only: full historical test suite, mod compatibility, and in-game behavior are not verified.')
    report={'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'results':results}
    output=ROOT/('.cache/toolchain/development-preflight.json' if args.development else '.cache/toolchain/preflight.json'); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    for item in results: print(item['status'], item['check'], '-', item['detail'])
    print('Evidence:', output.relative_to(ROOT))
    return 0 if all(r['status']=='PASS' for r in results) else 1

def version_check(args, expected, env=None):
    result=command(args, env=env)
    if expected not in result: raise RuntimeError('expected '+expected+'; got '+result)
    return result

def java_version():
    result=command(['javac','-version'])
    if not result.startswith('javac 21.'): raise RuntimeError('JDK 21 required: '+result)
    return result

def pack_fixture():
    temporary_root=ROOT/'.tmp'; temporary_root.mkdir(exist_ok=True)
    directory=Path(tempfile.mkdtemp(prefix='packwiz-fixture-',dir=temporary_root))
    shutil.copyfile(ROOT/'tests/fixtures/packwiz/pack.toml',directory/'pack.toml')
    shutil.copyfile(ROOT/'tests/fixtures/packwiz/index.toml',directory/'index.toml')
    exe=str(ROOT/'.tools/bin/packwiz.exe')
    flags=['--cache',str(ROOT/'.tools/packwiz-cache'),'--config',str(ROOT/'.tools/packwiz-config.toml')]
    command([exe,*flags,'refresh'],cwd=directory,timeout=60)
    return command([exe,*flags,'modrinth','export','--output',str(directory/'fixture.mrpack')],cwd=directory,timeout=60)

if __name__ == '__main__': sys.exit(main())
