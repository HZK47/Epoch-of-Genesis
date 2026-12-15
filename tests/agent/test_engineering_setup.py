import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import engineering_setup as setup


class EngineeringSetupTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.holder=tempfile.TemporaryDirectory(prefix='engineering-test-',dir=ROOT/'.tmp')
        self.addCleanup(self.holder.cleanup)
        self.root=Path(self.holder.name).resolve()
        (self.root/'.claude/agents').mkdir(parents=True)
        shared={'model':'claude-sonnet-5-5','effortLevel':'medium','disableBundledSkills':True,
                'enabledPlugins':{'superpowers@claude-plugins-official':False,'serena@claude-plugins-official':False},
                'skillOverrides':{name:'user-invocable-only' for name in setup.SKILLS if name not in setup.AUTO_SKILLS}}
        self.write_json('.claude/settings.json',shared)
        for name in setup.SKILLS:
            text='---\nname: '+name+'\ndescription: Fixture description.\n---\n\nFixture.\n'
            for base in ('skills','.agents/skills','.claude/skills'):
                p=self.root/base/name/'SKILL.md'
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(text,encoding='utf8',newline='\n')
        records=[]
        for name in setup.SKILLS:
            path='skills/'+name+'/SKILL.md'
            digest=hashlib.sha256((self.root/path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            records.append({'name':name,'path':path,'sha256_lf':digest})
        self.write_json('.engineering/skills-lock.json',{'schema':'eog-skills-lock/v1','local_skills':records})
        for name,(model,effort,readonly) in setup.AGENTS.items():
            tools='Read, Glob, Grep' if readonly else 'Read, Glob, Grep, Edit, Write'
            text=('---\nname: '+name+'\ndescription: Fixture role.\ntools: '+tools+
                  '\ndisallowedTools: Agent\nmodel: '+model+'\neffort: '+effort+'\nmaxTurns: 10\n---\n\nFixture.\n')
            (self.root/'.claude/agents'/ (name+'.md')).write_text(text,encoding='utf8',newline='\n')

    def write_json(self,path,obj):
        target=self.root/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8',newline='\n')

    def test_core_skill_must_be_model_invocable(self):
        setup.apply_local(self.root)
        path=self.root/'.claude/settings.json'
        shared=json.loads(path.read_text(encoding='utf8'))
        shared['skillOverrides']['eog-orchestrate']='user-invocable-only'
        self.write_json('.claude/settings.json',shared)
        with self.assertRaisesRegex(ValueError,'skill visibility'):setup.validate(self.root)

    def test_domain_skills_are_visible_and_manual_boundaries_preserved(self):
        expected={'eog-mod-audit','eog-neoforge-build','eog-pack-data','eog-textures','eog-toolchain'}
        self.assertTrue(expected.issubset(setup.AUTO_SKILLS))
        self.assertEqual(set(setup.SKILLS)-setup.AUTO_SKILLS,{'eog-headless','eog-release'})
        setup.apply_local(self.root)
        path=self.root/'.claude/settings.json'
        original=json.loads(path.read_text(encoding='utf8'))
        for name in expected:
            with self.subTest(name=name):
                shared=json.loads(json.dumps(original))
                shared['skillOverrides'][name]='user-invocable-only'
                self.write_json('.claude/settings.json',shared)
                with self.assertRaisesRegex(ValueError,'skill visibility'):setup.validate(self.root)
        for name in ('eog-headless','eog-release'):
            with self.subTest(name=name):
                shared=json.loads(json.dumps(original))
                shared['skillOverrides'].pop(name)
                self.write_json('.claude/settings.json',shared)
                with self.assertRaisesRegex(ValueError,'skill visibility'):setup.validate(self.root)

    def test_create_and_repeat_are_idempotent_and_check_is_read_only(self):
        first=setup.apply_local(self.root)
        self.assertEqual(first['action'],'created')
        self.assertIsNone(first['backup_path'])
        local=json.loads((self.root/'.claude/settings.local.json').read_text(encoding='utf8'))
        self.assertEqual(local['env']['CONTEXT_MODE_DATA_DIR'],str(self.root/'.cache/context-mode'))
        self.assertEqual(setup.validate(self.root)['status'],'PASS')
        path=self.root/'.claude/settings.local.json'
        before=path.read_bytes()
        snapshot={p.relative_to(self.root).as_posix():p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        setup.validate(self.root)
        after={p.relative_to(self.root).as_posix():p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(snapshot,after)
        second=setup.apply_local(self.root)
        self.assertEqual(second['action'],'unchanged')
        self.assertEqual(path.read_bytes(),before)
        self.assertFalse((self.root/'.cache/agent/engineering-backups').exists())

    def test_existing_settings_are_preserved_and_backed_up_exactly(self):
        path=self.root/'.claude/settings.local.json'
        before=b'{\n  "syncClaudeAiSkills": true,\n  "preference": {"style": "kept"},\n  "env": {"PREFERENCE": "retained"}\n}\n'
        path.write_bytes(before)
        outcome=setup.apply_local(self.root)
        self.assertEqual(outcome['action'],'updated')
        backup=self.root/outcome['backup_path']
        self.assertTrue(backup.is_relative_to(self.root/'.cache/agent/engineering-backups'))
        self.assertEqual(backup.read_bytes(),before)
        result=json.loads(path.read_text(encoding='utf8'))
        self.assertIs(result['syncClaudeAiSkills'],False)
        self.assertEqual(result['preference'],{'style':'kept'})
        self.assertEqual(result['env']['PREFERENCE'],'retained')
        self.assertEqual(result['env']['CONTEXT_MODE_DATA_DIR'],str(self.root/'.cache/context-mode'))
        self.assertIn('private',outcome['backup_warning'])
        self.assertEqual(setup.apply_local(self.root)['action'],'unchanged')
        self.assertEqual(len(list(backup.parent.iterdir())),1)

    def test_invalid_or_duplicate_local_json_is_not_modified(self):
        path=self.root/'.claude/settings.local.json'
        for raw in (b'{bad',b'{"same": 1, "same": 2}',b'{"example": NaN}'):
            with self.subTest(raw=raw):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):setup.apply_local(self.root)
                self.assertEqual(path.read_bytes(),raw)
                self.assertFalse((self.root/'.cache/agent/engineering-backups').exists())

    def test_path_escape_and_symlink_are_rejected_before_write(self):
        with self.assertRaises(ValueError):setup.safe_path(self.root,'../outside')
        with self.assertRaises(ValueError):setup.checked_root(Path(self.root.anchor))
        original=Path.is_symlink
        def pretend_link(path):
            if path.name=='settings.local.json':return True
            return original(path)
        with patch.object(Path,'is_symlink',pretend_link):
            with self.assertRaisesRegex(ValueError,'link'):setup.apply_local(self.root)
        self.assertFalse((self.root/'.claude/settings.local.json').exists())

    def test_actual_directory_symlink_escape_when_supported(self):
        target=ROOT/'.tmp'
        link=self.root/'.cache/context-mode'
        link.parent.mkdir(parents=True)
        try:
            link.symlink_to(target,target_is_directory=True)
        except (OSError,NotImplementedError):
            self.skipTest('Directory symlink creation unavailable on this host')
        local=self.root/'.claude/settings.local.json'
        with self.assertRaisesRegex(ValueError,'link'):setup.apply_local(self.root)
        self.assertFalse(local.exists())

    def test_mirror_drift_and_readonly_agent_writes_fail_static_validation(self):
        setup.apply_local(self.root)
        mirror=self.root/'.agents/skills/eog-context/SKILL.md'
        mirror.write_text('drift',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'mirror'):setup.validate(self.root)
        mirror.write_bytes((self.root/'skills/eog-context/SKILL.md').read_bytes())
        agent=self.root/'.claude/agents/eog-explorer.md'
        agent.write_text(agent.read_text(encoding='utf8').replace('tools: Read, Glob, Grep','tools: Read, Glob, Grep, Write'),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'Read-only'):setup.validate(self.root)

    def test_skill_lock_checks_lf_canonical_hashes_and_detects_drift(self):
        setup.apply_local(self.root)
        skill=self.root/'skills/eog-context/SKILL.md'
        crlf=skill.read_bytes().replace(b'\n',b'\r\n')
        for base in ('skills','.agents/skills','.claude/skills'):
            (self.root/base/'eog-context/SKILL.md').write_bytes(crlf)
        records=[]
        for name in setup.SKILLS:
            path='skills/'+name+'/SKILL.md'
            digest=hashlib.sha256((self.root/path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            records.append({'name':name,'path':path,'sha256_lf':digest})
        lock={'schema':'eog-skills-lock/v1','local_skills':records,'other_metadata':{'preserved':True}}
        self.write_json('.engineering/skills-lock.json',lock)
        self.assertTrue(setup.validate(self.root)['skill_lock_checked'])
        records[0]['sha256_lf']='0'*64
        self.write_json('.engineering/skills-lock.json',lock)
        with self.assertRaisesRegex(ValueError,'digest differs'):setup.validate(self.root)

    def test_locked_support_detects_drift_and_path_escape(self):
        setup.apply_local(self.root)
        records=[]
        for name in setup.SKILLS:
            path='skills/'+name+'/SKILL.md'
            digest=hashlib.sha256((self.root/path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            records.append({'name':name,'path':path,'sha256_lf':digest})
        reference=self.root/'skills/eog-context/REFERENCE.md'
        reference.write_bytes(b'original\r\n')
        for base in ('.agents/skills','.claude/skills'):
            (self.root/base/'eog-context/REFERENCE.md').write_bytes(reference.read_bytes())
        records[0]['supporting_files']=[{'path':'skills/eog-context/REFERENCE.md',
            'sha256_lf':hashlib.sha256(b'original\n').hexdigest()}]
        lock={'schema':'eog-skills-lock/v1','local_skills':records}
        self.write_json('.engineering/skills-lock.json',lock)
        self.assertTrue(setup.validate(self.root)['skill_lock_checked'])
        reference.write_bytes(b'changed\n')
        with self.assertRaisesRegex(ValueError,'support digest differs'):setup.validate(self.root)
        records[0]['supporting_files'][0]['path']='skills/eog-context/../../outside'
        self.write_json('.engineering/skills-lock.json',lock)
        with self.assertRaises(ValueError):setup.validate(self.root)

    def test_missing_lock_and_extra_discovered_skill_are_rejected(self):
        setup.apply_local(self.root)
        lock=self.root/'.engineering/skills-lock.json'
        saved=lock.read_bytes()
        lock.unlink()
        with self.assertRaisesRegex(ValueError,'lock is missing'):setup.validate(self.root)
        lock.write_bytes(saved)
        extra=self.root/'.claude/skills/unexpected/SKILL.md'
        extra.parent.mkdir(parents=True)
        extra.write_text('---\nname: unexpected\ndescription: Extra.\n---\n',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'skill inventory differs'):setup.validate(self.root)

    def test_supporting_skill_mirror_drift_is_rejected(self):
        setup.apply_local(self.root)
        paths=[self.root/base/'eog-context/REFERENCE.md' for base in ('skills','.agents/skills','.claude/skills')]
        for path in paths:path.write_bytes(b'correct\n')
        lockpath=self.root/'.engineering/skills-lock.json'
        lock=json.loads(lockpath.read_text(encoding='utf8'))
        lock['local_skills'][0]['supporting_files']=[{'path':'skills/eog-context/REFERENCE.md',
            'sha256_lf':hashlib.sha256(b'correct\n').hexdigest()}]
        self.write_json('.engineering/skills-lock.json',lock)
        self.assertEqual(setup.validate(self.root)['status'],'PASS')
        paths[-1].write_bytes(b'stale\n')
        with self.assertRaisesRegex(ValueError,'support mirror differs'):setup.validate(self.root)

    def test_context_path_symlink_is_refused_without_modifying_settings(self):
        path=self.root/'.claude/settings.local.json'
        before=b'{"unrelated": "preserved"}\n'
        path.write_bytes(before)
        original=Path.is_symlink
        def pretend_link(candidate):
            if candidate.name=='context-mode':return True
            return original(candidate)
        with patch.object(Path,'is_symlink',pretend_link):
            with self.assertRaisesRegex(ValueError,'link'):setup.apply_local(self.root)
        self.assertEqual(path.read_bytes(),before)
        self.assertFalse((self.root/'.cache/agent/engineering-backups').exists())

    def test_existing_non_object_env_is_not_overwritten(self):
        path=self.root/'.claude/settings.local.json'
        before=b'{"env": "not-an-object"}\n'
        path.write_bytes(before)
        with self.assertRaisesRegex(ValueError,'environment'):setup.apply_local(self.root)
        self.assertEqual(path.read_bytes(),before)
        self.assertFalse((self.root/'.cache/agent/engineering-backups').exists())

    def test_invalid_lock_identity_and_incomplete_inventory_are_rejected(self):
        setup.apply_local(self.root)
        records=[]
        for name in setup.SKILLS:
            path='skills/'+name+'/SKILL.md'
            digest=hashlib.sha256((self.root/path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            records.append({'name':name,'path':path,'sha256_lf':digest})
        lock={'schema':'eog-skills-lock/v1','local_skills':records}
        self.write_json('.engineering/skills-lock.json',lock)
        self.assertTrue(setup.validate(self.root)['skill_lock_checked'])
        records[0]['path']='../outside/SKILL.md'
        self.write_json('.engineering/skills-lock.json',lock)
        with self.assertRaisesRegex(ValueError,'identity'):setup.validate(self.root)
        records.pop(0)
        self.write_json('.engineering/skills-lock.json',lock)
        with self.assertRaisesRegex(ValueError,'inventory'):setup.validate(self.root)

    def test_model_mismatch_and_external_context_directory_are_rejected(self):
        setup.apply_local(self.root)
        shared_path=self.root/'.claude/settings.json'
        shared=json.loads(shared_path.read_text(encoding='utf8'))
        shared['model']='different'
        self.write_json('.claude/settings.json',shared)
        with self.assertRaisesRegex(ValueError,'model or effort'):setup.validate(self.root)
        shared['model']='claude-sonnet-5-5'
        self.write_json('.claude/settings.json',shared)
        local_path=self.root/'.claude/settings.local.json'
        local=json.loads(local_path.read_text(encoding='utf8'))
        local['env']['CONTEXT_MODE_DATA_DIR']=str(ROOT)
        self.write_json('.claude/settings.local.json',local)
        with self.assertRaisesRegex(ValueError,'Context Mode'):setup.validate(self.root)

    def test_unrelated_shared_keys_do_not_get_changed(self):
        path=self.root/'.claude/settings.json'
        obj=json.loads(path.read_text(encoding='utf8'))
        obj['unrelatedSetting']={'enabled':True}
        self.write_json('.claude/settings.json',obj)
        before=path.read_bytes()
        setup.apply_local(self.root)
        setup.validate(self.root)
        self.assertEqual(path.read_bytes(),before)


if __name__=='__main__':
    unittest.main()
