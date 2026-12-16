"""Prepare and statically validate project-local Claude engineering settings.

No model, network, game, plugin or remote command is invoked. A backup of an
existing changed local settings file may contain the owner's existing settings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile
import uuid

ROOT=Path(__file__).resolve().parents[2]
MAX_JSON_BYTES=1024*1024
MAX_TEXT_BYTES=128*1024
SKILLS=('eog-context','eog-headless','eog-implement','eog-memory','eog-mod-audit',
        'eog-neoforge-build','eog-orchestrate','eog-pack-data','eog-release',
        'eog-test-debug','eog-textures','eog-toolchain')
AUTO_SKILLS=frozenset(('eog-context','eog-orchestrate','eog-implement','eog-test-debug','eog-memory',
                       'eog-mod-audit','eog-neoforge-build','eog-pack-data','eog-textures','eog-toolchain'))
AGENTS={
 'eog-explorer':('claude-haiku-5-5','low',True),
 'eog-routine-worker':('claude-haiku-5-5','medium',False),
 'eog-developer':('claude-sonnet-5-5','medium',False),
 'eog-debugger':('claude-sonnet-5-5','medium',False),
 'eog-reviewer':('claude-sonnet-5-5','medium',True),
 'eog-specialist':('claude-opus-5-5','high',True),
}


def checked_root(root):
    project=ROOT.resolve(strict=True)
    path=Path(root)
    resolved=path.resolve(strict=True)
    if not resolved.is_dir() or not resolved.is_relative_to(project):
        raise ValueError('Workspace root is outside the project')
    if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):
        raise ValueError('Workspace root is a link')
    return resolved


def safe_path(root, relative):
    root=checked_root(root)
    relative=Path(relative)
    if relative.is_absolute() or not relative.parts or any(x in ('.','..') for x in relative.parts):
        raise ValueError('Unsafe project-relative path')
    current=root
    for part in relative.parts:
        current=current/part
        if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):
            raise ValueError('Project path contains a link')
        if not current.resolve(strict=False).is_relative_to(root):
            raise ValueError('Project path escapes workspace')
    return current


def ensure_dir(root, relative):
    current=Path()
    for part in Path(relative).parts:
        current=current/part
        path=safe_path(root,current)
        path.mkdir(exist_ok=True)
        if not path.is_dir():raise ValueError('Expected a project directory')


def unique_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON setting')
        result[key]=value
    return result


def read_object(path, label):
    if not path.is_file() or path.stat().st_size>MAX_JSON_BYTES:
        raise ValueError(label+' missing or oversized')
    try:
        obj=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique_pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Invalid JSON constant')))
    except (UnicodeError,json.JSONDecodeError):
        raise ValueError(label+' is not valid JSON') from None
    if not isinstance(obj,dict):raise ValueError(label+' must be an object')
    return obj


def frontmatter(path, label):
    if not path.is_file() or path.stat().st_size>MAX_TEXT_BYTES:
        raise ValueError(label+' missing or oversized')
    lines=path.read_text(encoding='utf-8-sig').splitlines()
    if not lines or lines[0]!='---':raise ValueError(label+' missing frontmatter')
    try:end=lines.index('---',1)
    except ValueError:raise ValueError(label+' missing frontmatter terminator') from None
    fields={}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith('#'):continue
        if line[0].isspace() or ':' not in line:
            raise ValueError(label+' uses unsupported frontmatter structure')
        key,value=line.split(':',1)
        if not key or key in fields or not value.strip():
            raise ValueError(label+' has invalid frontmatter')
        fields[key]=value.strip()
    return fields


def atomic_write(root, path, data):
    path=safe_path(root,path.relative_to(root))
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='wb',dir=path.parent,prefix='.engineering-',delete=False) as handle:
            temp=Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if not temp.resolve().is_relative_to(root):raise ValueError('Temporary file escaped workspace')
        os.replace(temp,path)
    finally:
        if temp and temp.exists():temp.unlink()


def apply_local(root=ROOT):
    root=checked_root(root)
    ensure_dir(root,'.claude')
    target=safe_path(root,'.claude/settings.local.json')
    existed=target.exists()
    before=target.read_bytes() if existed else None
    if existed:
        if len(before)>MAX_JSON_BYTES:raise ValueError('Local settings oversized')
        data=read_object(target,'Local settings')
    else:data={}
    environment=data.get('env',{})
    if not isinstance(environment,dict):raise ValueError('Local environment settings must be an object')
    context_dir=safe_path(root,'.cache/context-mode')
    desired=str(context_dir)
    if data.get('syncClaudeAiSkills') is False and environment.get('CONTEXT_MODE_DATA_DIR')==desired:
        return {'action':'unchanged','backup_path':None,
                'restore':'No change was made.'}
    backup=None
    if existed:
        ensure_dir(root,'.cache/agent/engineering-backups')
        backup=safe_path(root,Path('.cache/agent/engineering-backups')/('settings.local.'+uuid.uuid4().hex+'.json'))
        with backup.open('xb') as handle:
            handle.write(before)
            handle.flush()
            os.fsync(handle.fileno())
    data['syncClaudeAiSkills']=False
    environment['CONTEXT_MODE_DATA_DIR']=desired
    data['env']=environment
    encoded=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    # Detect changes made by another process while the backup was being written.
    if target.exists()!=existed or (existed and target.read_bytes()!=before):
        raise ValueError('Local settings changed during preparation')
    atomic_write(root,target,encoded)
    relative=backup.relative_to(root).as_posix() if backup else None
    return {'action':'updated' if existed else 'created','backup_path':relative,
            'restore':('Copy the private backup back to .claude/settings.local.json after reviewing intervening changes.'
                       if backup else 'Remove the two added settings and any empty env object to restore their prior absence; preserve later changes.'),
            'backup_warning':('The project-local ignored backup may contain existing settings; keep it private.' if backup else None)}


def validate_lock(root):
    path=safe_path(root,'.engineering/skills-lock.json')
    if not path.exists():raise ValueError('Skill lock is missing')
    lock=read_object(path,'Skill lock')
    rows=lock.get('local_skills')
    if lock.get('schema')!='eog-skills-lock/v1' or not isinstance(rows,list):
        raise ValueError('Skill lock schema is invalid')
    seen=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Skill lock entry is invalid')
        name=row.get('name');expected=row.get('sha256_lf')
        if name not in SKILLS or name in seen or row.get('path')!='skills/'+str(name)+'/SKILL.md':
            raise ValueError('Skill lock identity is invalid')
        if not isinstance(expected,str) or not re.fullmatch(r'[0-9a-f]{64}',expected):
            raise ValueError('Skill lock digest is invalid')
        source=safe_path(root,row['path'])
        if not source.is_file() or source.stat().st_size>MAX_TEXT_BYTES:
            raise ValueError('Locked skill is missing or oversized')
        digest=hashlib.sha256(source.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        if digest!=expected:raise ValueError('Skill lock digest differs')
        supporting=row.get('supporting_files',[])
        if not isinstance(supporting,list):raise ValueError('Skill support inventory is invalid')
        support_seen=set()
        for item in supporting:
            if not isinstance(item,dict):raise ValueError('Skill support entry is invalid')
            rel=item.get('path'); expected_support=item.get('sha256_lf')
            if not isinstance(rel,str) or not rel.startswith('skills/'+name+'/') or rel==row['path'] or rel in support_seen:
                raise ValueError('Skill support identity is invalid')
            if not isinstance(expected_support,str) or not re.fullmatch(r'[0-9a-f]{64}',expected_support):
                raise ValueError('Skill support digest is invalid')
            support=safe_path(root,rel)
            if not support.is_file() or support.stat().st_size>MAX_TEXT_BYTES:
                raise ValueError('Locked skill support is missing or oversized')
            actual=hashlib.sha256(support.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            if actual!=expected_support:raise ValueError('Skill support digest differs')
            relative=Path(rel).relative_to('skills')
            for base in ('.agents/skills','.claude/skills'):
                mirror=safe_path(root,Path(base)/relative)
                if not mirror.is_file() or mirror.read_bytes()!=support.read_bytes():
                    raise ValueError('Skill support mirror differs from canonical source')
            support_seen.add(rel)
        seen.add(name)
    if seen!=set(SKILLS):raise ValueError('Skill lock inventory differs')
    return True


def validate(root=ROOT, require_local=True):
    root=checked_root(root)
    shared=read_object(safe_path(root,'.claude/settings.json'),'Shared settings')
    local=read_object(safe_path(root,'.claude/settings.local.json'),'Local settings') if require_local else None
    if shared.get('model')!='claude-sonnet-5-5' or shared.get('effortLevel')!='medium':
        raise ValueError('Shared model or effort configuration is not the expected static setup')
    if shared.get('disableBundledSkills') is not True:
        raise ValueError('Bundled skill visibility is not configured')
    plugins=shared.get('enabledPlugins')
    if not isinstance(plugins,dict) or any(plugins.get(x) is not False for x in
        ('superpowers@claude-plugins-official','serena@claude-plugins-official')):
        raise ValueError('Project plugin visibility is not configured')
    overrides=shared.get('skillOverrides')
    if (not isinstance(overrides,dict) or any(name in overrides for name in AUTO_SKILLS) or
        any(overrides.get(name)!='user-invocable-only' for name in SKILLS if name not in AUTO_SKILLS)):
        raise ValueError('Project skill visibility is not configured')
    if require_local:
        if local.get('syncClaudeAiSkills') is not False:
            raise ValueError('Local skill synchronization is not disabled')
        env=local.get('env')
        expected=safe_path(root,'.cache/context-mode')
        if not isinstance(env,dict) or not isinstance(env.get('CONTEXT_MODE_DATA_DIR'),str):
            raise ValueError('Project-local Context Mode path is not configured')
        configured=Path(env['CONTEXT_MODE_DATA_DIR'])
        if not configured.is_absolute() or configured.resolve(strict=False)!=expected.resolve(strict=False):
            raise ValueError('Project-local Context Mode path is not configured')
    canonical=safe_path(root,'skills')
    if not canonical.is_dir():raise ValueError('Canonical skills are missing')
    names={p.name for p in canonical.glob('eog-*') if p.is_dir()}
    if names!=set(SKILLS):raise ValueError('Canonical skill inventory differs')
    for base in ('.agents/skills','.claude/skills'):
        discovery=safe_path(root,base)
        actual={p.parent.name for p in discovery.glob('*/SKILL.md')}
        if actual!=set(SKILLS):raise ValueError('Discovered project skill inventory differs')
    for name in SKILLS:
        source=safe_path(root,Path('skills')/name/'SKILL.md')
        fields=frontmatter(source,'Skill')
        if fields.get('name')!=name or not fields.get('description'):
            raise ValueError('Skill frontmatter is invalid')
        content=source.read_bytes()
        for base in ('.agents/skills','.claude/skills'):
            mirror=safe_path(root,Path(base)/name/'SKILL.md')
            if not mirror.is_file() or mirror.read_bytes()!=content:
                raise ValueError('Skill mirror differs from canonical source')
    agents=safe_path(root,'.claude/agents')
    if not agents.is_dir():raise ValueError('Agent definitions are missing')
    for name,(model,effort,readonly) in AGENTS.items():
        fields=frontmatter(safe_path(root,Path('.claude/agents')/(name+'.md')),'Agent')
        if fields.get('name')!=name or not fields.get('description') or fields.get('model')!=model or fields.get('effort')!=effort:
            raise ValueError('Agent frontmatter differs from expected role configuration')
        turns=fields.get('maxTurns','')
        if not turns.isdecimal() or not 1<=int(turns)<=50:raise ValueError('Agent turn limit is invalid')
        disallowed={x.strip() for x in fields.get('disallowedTools','').split(',')}
        tools={x.strip() for x in fields.get('tools','').split(',')}
        if ('Agent' not in disallowed or not {'Read','Glob','Grep'}<=tools
            or any(x=='Agent' or x.startswith('Agent(') for x in tools)):
            raise ValueError('Agent tool scope is invalid')
        if readonly and tools-{'Read','Glob','Grep'}:
            raise ValueError('Read-only agent has write-capable or unrecognized tools')
    lock_checked=validate_lock(root)
    return {'status':'PASS','local_skills':len(SKILLS),'agent_definitions':len(AGENTS),'skill_lock_checked':lock_checked,
            'scope':'Static configuration and mirror checks only; Claude discovery, authentication, model access and hook execution were not tested.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--apply',action='store_true')
    mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    change=None
    try:
        if args.apply:
            validate(require_local=False)
            change=apply_local()
        result=validate()
        if change is not None:result['local_setup']=change
        print(json.dumps(result,ensure_ascii=True))
        return 0
    except (OSError,ValueError,TypeError) as exc:
        # Never print file contents, raw OS error text or setting values.
        result={'status':'FAIL','reason':str(exc) if isinstance(exc,ValueError) else 'Project file access failed',
                'scope':'Static check only; no Claude session or network request was made.'}
        if change is not None:result['local_setup']=change
        print(json.dumps(result,ensure_ascii=True))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
