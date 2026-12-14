"""Static, rights-gated Integrated Crafting ingredient conservation anchors."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import jar_audit

RID = 'manifest:000550'
SHA = 'dcd78b7705200d14a078fc4821a7f1b07dd62d08885232c2a2acc041c5654ae3'
CLASSES = ('org.cyclops.integratedcrafting.core.CraftingHelpers', 'org.cyclops.integratedcrafting.core.CraftingJobHandler')
EVIDENCE = ROOT / 'docs/research/integrated-crafting-conservation-evidence.json'

def method(text, name):
    pattern = r'^  (?:public|protected|private) [^\n]*\b' + re.escape(name) + r'\([^\n]*\n.*?(?=^  (?:public|protected|private) |^})'
    found = re.findall(pattern, text, re.M | re.S)
    if len(found) != 1:
        raise ValueError('Expected one disassembled method: ' + name)
    return found[0]

def verify_remainder(text):
    body = method(text, 'insertIngredients')
    stored = re.search(r'IIngredientComponentStorage\.insert:[^\n]*\n\s*\d+: astore\s+(\d+)', body)
    if not stored:
        raise ValueError('Storage result was not captured')
    slot = re.escape(stored.group(1))
    empty = re.search(r'aload\s+' + slot + r'\s*\n\s*\d+: invokeinterface[^\n]*IIngredientMatcher\.isEmpty', body)
    add = re.search(r'aload\s+\d+\s*\n\s*\d+: aload\s+' + slot + r'\s*\n\s*\d+: invokeinterface[^\n]*java/util/List\.add', body)
    if not empty or not add or empty.start() >= add.start():
        raise ValueError('Returned storage remainder is not checked and added')
    branch = re.search(r'(?m)^\s*\d+: ifne\s+(\d+)', body[empty.end():add.start()])
    add_offset = re.search(r'(?m)^\s*(\d+): invokeinterface[^\n]*java/util/List\.add', add.group(0))
    if not branch or not add_offset or int(branch.group(1)) <= int(add_offset.group(1)):
        raise ValueError('Empty remainder branch must skip list insertion')
    return {'returned_slot': int(slot), 'result_added_to_remaining_list': True}

def verify_failure(text):
    insert = method(text, 'insertCrafting')
    fail = method(text, 'consumeAndInsertCrafting')
    fallback = re.search(r'getCraftingJobBufferStorageGetter:[^\n]*\n\s*\d+: iload\s+\d+\s*\n\s*\d+: invokestatic[^\n]*CraftingHelpers\.insertCrafting:', insert)
    undo = re.search(r'removeCraftingJobProcessingPendingIngredientsEntry:[^\n]*\n\s*\d+: ifeq\s+(\d+)', fail)
    if not fallback or not undo or 'unregisterIngredientObserver:' not in fail or 'CraftingJob.setInvalidInputs:(Z)V' not in fail:
        raise ValueError('Expected fallback, targeted pending-entry removal and observer anchors')
    body_after = fail[undo.end():]
    unregister = re.search(r'(\d+): invokevirtual[^\n]*unregisterIngredientObserver:', body_after)
    invalid = re.search(r'(\d+): invokevirtual[^\n]*CraftingJob\.setInvalidInputs:', body_after)
    if not unregister or not invalid or not (int(unregister.group(1)) < int(undo.group(1)) <= int(invalid.group(1))):
        raise ValueError('Expected false branch to skip observer cleanup and reach invalid-input path')
    return {'job_buffer_getter_passed_to_default_insertion': True, 'pending_entry_removal_guards_observer_cleanup': True}

def inspect(root):
    root = Path(root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists():
        raise ValueError('Input root must contain this worktree and its Git repository')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    policy = artifact_rights.load_current_policy()
    identity = {'record_id': RID, 'sha256': SHA}
    artifact_rights.assert_allowed(identity, policy)
    path = (root / '.cache/mod-research/artifacts' / (RID.replace(':', '-') + '--' + SHA + '.jar')).resolve(strict=True)
    if not path.is_relative_to((root / '.cache/mod-research/artifacts').resolve()) or path.stat().st_size > jar_audit.MAX_ARCHIVE:
        raise ValueError('Candidate path or size invalid')
    def digest():
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest() != SHA:
        raise ValueError('Candidate SHA-256 mismatch')
    classes = {}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        for name in CLASSES:
            data = jar_audit.read_limited(archive, archive.getinfo(name.replace('.', '/') + '.class'), jar_audit.MAX_CLASS)
            classes[name] = hashlib.sha256(data).hexdigest()
    outputs = []
    for name in CLASSES:
        run = subprocess.run(['javap', '-c', '-p', '-classpath', str(path), name], capture_output=True, text=True, timeout=30, check=True)
        if len(run.stdout) > 2000000:
            raise ValueError('Disassembly exceeds limit')
        outputs.append(run.stdout)
    remainder = verify_remainder(outputs[0])
    failure = verify_failure(outputs[1])
    if digest() != SHA:
        raise ValueError('Candidate changed during inspection')
    return {'schema':'eog-integrated-crafting-conservation/v1', 'candidate':identity, 'classes_sha256':classes,
            'remainder':remainder, 'failure':failure,
            'scope':'One unselected candidate; selected anchors only. Default insertion path can be bypassed by applicable process overrides. No mod code or game executed; no runtime, storage contract, source ancestry or conservation proved.'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root', required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true'); mode.add_argument('--check', action='store_true')
    args = p.parse_args()
    try:
        result = inspect(args.input_root)
        out = json.dumps(result, indent=2, sort_keys=True) + '\n'
        if args.write:
            EVIDENCE.write_text(out, encoding='utf-8', newline='\n')
            print('Wrote static evidence')
        else:
            if EVIDENCE.read_text(encoding='utf-8').replace('\r\n','\n') != out:
                raise ValueError('Static evidence is stale')
            print('Static evidence matches pinned candidate')
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        print('ERROR:', e, file=sys.stderr); return 1

if __name__ == '__main__':
    raise SystemExit(main())
