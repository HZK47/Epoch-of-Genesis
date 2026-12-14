"""Hash-pinned, rights-checked static disassembly; never load or run mod code."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = (
    ('manifest:000720', '0c322781b3c559f7d2c62ac87eb9d7ce459f3f3b5ab771a8794d009b42c729ec', 'de.melanx.simplebackups.BackupThread$1'),
    ('manifest:000574', '22b43944ded8bf13fed902e4a3cca6c2bd50bc3c175648ba2899444a4440e81a', 'com.github.elenterius.spatialdb.SpatialDBManager'),
)


def check_backup(text):
    method = text.split('public java.nio.file.FileVisitResult visitFile(', 1)[1].split('\n  public ', 1)[0]
    pattern = (r'15: aload_1\s+16: ldc\s+#\d+\s+// String biomancy\.spatial\.db\s+'
               r'18: invokeinterface[^\n]+Path\.endsWith:\(Ljava/lang/String;\)Z\s+'
               r'23: ifeq\s+50\s+.*?46: getstatic[^\n]+FileVisitResult\.CONTINUE[^\n]*\s+'
               r'49: areturn\s+50:')
    if not re.search(pattern, method, re.S):
        raise ValueError('Backup skip branch changed or was not found')


def check_biomancy(text):
    method = text.split('private static com.github.elenterius.spatialdb.mvstore.SpatialDB openDB(', 1)[1].split('\n  private ', 1)[0]
    pattern = (r'MinecraftServer\.overworld:.*?ServerLevel\.getDataStorage:.*?'
               r'DimensionDataStorageAccessor\.biomancy\$getDataFolder:.*?'
               r'String biomancy\.spatial\.db\s+'
               r'22: invokeinterface[^\n]+Path\.resolve:\(Ljava/lang/String;\)Ljava/nio/file/Path;'
               r'.*?SpatialDB\.open:')
    if not re.search(pattern, method, re.S):
        raise ValueError('Biomancy database opening path changed or was not found')


def check_save_handler(text):
    save = text.split('public static void onLevelSave(', 1)[1].split('\n  public ', 1)[0]
    backup = text.split('private static void backupDB(', 1)[1].split('\n  private ', 1)[0]
    if not re.search(r'Level\.OVERWORLD:.*?backupDB:', save, re.S):
        raise ValueError('Overworld save handler anchor changed')
    if not re.search(r'DATABASES:.*?Map\.containsKey:.*?EXECUTOR_SERVICE:.*?InvokeDynamic #1:run:.*?ExecutorService\.submit:', backup, re.S):
        raise ValueError('Asynchronous database backup submission anchor changed')


def check_lambda(text):
    section = text.split('BootstrapMethods:', 1)[1]
    if not re.search(r'\n\s*1:.*?Method arguments:.*?REF_invokeVirtual com/github/elenterius/spatialdb/mvstore/SpatialDB\.backup:\(\)V', section, re.S):
        raise ValueError('Backup task bootstrap target changed')


def set_policy(root):
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'


def inspect(root):
    root = root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists():
        raise ValueError('Input root must contain this worktree and its Git repository')
    set_policy(root)
    policy = artifact_rights.load_current_policy()
    evidence = []
    for record, sha, cls in CANDIDATES:
        artifact_rights.assert_allowed({'record_id': record, 'sha256': sha}, policy)
        path = root / '.cache/mod-research/artifacts' / (record.replace(':', '-') + '--' + sha + '.jar')
        path = path.resolve(strict=False)
        if not path.is_relative_to(root):
            raise ValueError('Candidate must remain inside input root')
        if path.stat().st_size > jar_audit.MAX_ARCHIVE:
            raise ValueError('Archive too large')
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError('Candidate SHA-256 mismatch')
        with zipfile.ZipFile(path) as archive:
            jar_audit.validate_entries(archive.infolist())
            info = archive.getinfo(cls.replace('.', '/') + '.class')
            data = jar_audit.read_limited(archive, info, jar_audit.MAX_CLASS)
            class_sha = hashlib.sha256(data).hexdigest()
        result = subprocess.run(['javap', '-c', '-p', '-classpath', str(path), cls],
                                capture_output=True, text=True, timeout=30, check=True)
        if len(result.stdout) > 1000000:
            raise ValueError('Disassembly output limit exceeded')
        (check_backup if record.endswith('000720') else check_biomancy)(result.stdout)
        if record.endswith('000574'):
            check_save_handler(result.stdout)
            verbose = subprocess.run(['javap', '-v', '-p', '-classpath', str(path), cls],
                                     capture_output=True, text=True, timeout=30, check=True)
            if len(verbose.stdout) > 1000000:
                raise ValueError('Verbose disassembly output limit exceeded')
            check_lambda(verbose.stdout)
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError('Archive changed during inspection')
        evidence.append({'record_id': record, 'sha256': sha, 'class': cls, 'class_sha256': class_sha})
    return {'schema': 'eog-simple-backups-biomancy-static/v1', 'candidates': evidence,
            'result': 'backup visitFile skips a path ending biomancy.spatial.db; Biomancy openDB resolves and opens that filename in overworld data storage; Biomancy overworld save handling submits a database backup task',
            'limits': 'Static disassembly of two unselected candidates, not a runtime backup or restore test; rights policy checked before reading; no mod code executed.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-root', type=Path, default=ROOT)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.write == args.check:
        parser.error('Choose exactly one of --write or --check')
    payload = json.dumps(inspect(args.input_root), indent=2, sort_keys=True) + '\n'
    dest = ROOT / 'docs/research/simple-backups-biomancy-evidence.json'
    if args.write:
        dest.write_text(payload, encoding='utf-8')
    elif dest.read_text(encoding='utf-8') != payload:
        raise ValueError('Evidence differs from current static inspection')
    print('Simple Backups and Biomancy static evidence verified')


if __name__ == '__main__':
    main()
