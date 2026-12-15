import importlib.util, json, os, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2]))).resolve()
TOOLS=Path(os.environ.get('EOG_TEST_TOOLCHAIN',str(ROOT/'tools/toolchain'))).resolve()
sys.path.insert(0,str(TOOLS))
sys.path.insert(0,str(ROOT/'tools/agent'))
import selected_python

class SelectionTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='selection-',dir=ROOT/'.tmp')
        self.root=Path(self.temp.name)
        tool=self.root/'tools/toolchain';tool.mkdir(parents=True)
        agent=self.root/'tools/agent';agent.mkdir(parents=True)
        shutil.copy2(ROOT/'tools/agent/run_bounded.py',agent/'run_bounded.py')
        shutil.copy2(ROOT/'tools/toolchain/lock.json',tool/'lock.json')
        (tool/'readiness.json').write_text('{"checks": []}',encoding='utf-8')
        self.install=self.root/'.tools/python-local/installs/good'
        exe=self.install/'venv/Scripts/python.exe';exe.parent.mkdir(parents=True)
        exe.write_bytes(b'fixture')
        self.runtime=self.install/'runtime';self.runtime.mkdir();self.base=self.runtime/'python.exe';self.base.write_bytes(b'base')
        self.venv=self.install/'venv';self.cfg=self.venv/'pyvenv.cfg'
        self.cfg.write_text(f'home = {self.runtime}\nexecutable = {self.base}\nversion = 3.13.17\ninclude-system-site-packages = false\n')
        (self.install/'complete.json').write_text(json.dumps(selected_python.MARKER))
        self.exe=exe
    def tearDown(self): self.temp.cleanup()
    def test_selection_identity_and_bad_tags(self):
        self.assertEqual(selected_python.select(self.root,'good',require_current=False),self.exe)
        for tag in ('../bad','', 'Good', 'bad/file', 'bad\\file','a'*49):
            with self.subTest(tag=tag),self.assertRaises(ValueError): selected_python.select(self.root,tag,require_current=False)
        with self.assertRaises(ValueError): selected_python.select(self.root,'good')
        with mock.patch.object(sys,'executable',str(self.exe)),mock.patch.object(sys,'_base_executable',str(self.base)),mock.patch.object(sys,'prefix',str(self.venv)),mock.patch.object(sys,'base_prefix',str(self.runtime)),mock.patch.object(sys,'version_info',(3,13,17)):
            self.assertEqual(selected_python.select(self.root,'good'),self.exe)
        with mock.patch.object(sys,'executable',str(self.exe)),mock.patch.object(sys,'_base_executable',str(self.exe)),mock.patch.object(sys,'prefix',str(self.venv)),mock.patch.object(sys,'base_prefix',str(self.runtime)),mock.patch.object(sys,'version_info',(3,13,17)):
            with self.assertRaisesRegex(ValueError,'interpreter_mismatch'): selected_python.select(self.root,'good')
        original=self.cfg.read_text();self.cfg.write_text(original.replace(str(self.runtime),'C:\\outside-python'))
        with self.assertRaisesRegex(ValueError,'config_mismatch'):selected_python.select(self.root,'good',require_current=False)
        self.cfg.write_text(original);marker=self.install/'complete.json';marker.write_text('{}')
        with self.assertRaisesRegex(ValueError,'marker_mismatch'):selected_python.select(self.root,'good',require_current=False)
        (self.install/'complete.json').unlink()
        with self.assertRaises((ValueError,FileNotFoundError)): selected_python.select(self.root,'good',require_current=False)
    def run_preflight(self,tag):
        name='fixture_preflight_'+('selected' if tag else 'default')
        spec=importlib.util.spec_from_file_location(name,TOOLS/'preflight.py')
        # Module's ROOT follows file location; rebind and substitute lock JSON load during import.
        with mock.patch('pathlib.Path.read_text',return_value=(ROOT/'tools/toolchain/lock.json').read_text(encoding='utf-8')):
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        mod.ROOT=self.root;calls=[]
        shard=mock.Mock(return_value=({'failed':0,'passed':2},self.root/'.cache/toolchain/preflight-test-runs/fixture/summary.json'))
        def command(args,**kwargs): calls.append(args);return 'ok'
        args=['preflight.py']+(['--python-tag',tag] if tag else [])
        patches=[mock.patch.object(sys,'argv',args), mock.patch.object(mod,'command',side_effect=command),
                 mock.patch.object(mod,'fts',return_value='ok'),mock.patch.object(mod,'java_version',return_value='ok'),
                 mock.patch.object(mod,'go_telemetry_path',return_value='ok'),mock.patch.object(mod,'version_check',return_value='ok'),
                 mock.patch.object(mod,'file_hash',return_value='ok'),
                 mock.patch.object(mod.preflight_test_shards,'run_agent_shards',shard)]
        if not tag: patches.append(mock.patch.object(sys,'executable',str(self.root/'.tools/venv/Scripts/python.exe')))
        if tag: patches.extend([mock.patch.object(sys,'executable',str(self.exe)),mock.patch.object(sys,'_base_executable',str(self.base)),mock.patch.object(sys,'prefix',str(self.venv)),mock.patch.object(sys,'base_prefix',str(self.runtime)),mock.patch.object(sys,'version_info',(3,13,17))])
        with __import__('contextlib').ExitStack() as stack:
            for p in patches:stack.enter_context(p)
            self.assertEqual(mod.main(),1) # full checks deliberately remain blocked
        shard.assert_called_once()
        shard_call=shard.call_args
        self.assertEqual(shard_call.args[0],self.root)
        self.assertIs(shard_call.args[2],mod.run_bounded.stop_tree)
        self.assertEqual(shard_call.kwargs,{'timeout':120,'scope':'project','python_tag':tag})
        self.assertTrue(any(x['check']=='Project test shards' and x['status']=='PASS' for x in mod.results))
        return calls,shard_call
    def test_setup_selected_probe_never_repairs_in_place(self):
        spec=importlib.util.spec_from_file_location('fixture_setup',TOOLS/'setup.py')
        with mock.patch('pathlib.Path.read_text',return_value=(ROOT/'tools/toolchain/lock.json').read_text(encoding='utf-8')):
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        with mock.patch.object(mod.subprocess,'run',return_value=mock.Mock(returncode=1)) as run, mock.patch.object(mod,'download') as download:
            with self.assertRaisesRegex(RuntimeError,'side-by-side Repair'):
                mod.ensure_python(self.exe,{})
            self.assertEqual(run.call_count,1)
            download.assert_not_called()
        with mock.patch.object(mod.subprocess,'run',return_value=mock.Mock(returncode=0)) as run:
            self.assertEqual(mod.ensure_python(self.exe,{}),self.exe)
            self.assertEqual(run.call_count,2)
            self.assertTrue(all(c.args[0][0]==str(self.exe) for c in run.call_args_list))
    def test_preflight_selected_and_default_children(self):
        selected,selected_shard=self.run_preflight('good')
        self.assertEqual(selected_shard.args[1],str(self.exe))
        python_commands=[c for c in selected if c[0]==str(self.exe)]
        self.assertTrue(any('-c' in c and 'nbtlib' in c[-1] for c in python_commands))
        for script in ('sync_skills.py','engineering_setup.py','install_jdtls.py'):
            self.assertTrue(any(any(str(arg).endswith(script) for arg in c) for c in python_commands),script)
        default,default_shard=self.run_preflight(None)
        old=str(self.root/'.tools/venv/Scripts/python.exe')
        self.assertEqual(default_shard.args[1],old)
        self.assertTrue(any(c[0]==old and '-c' in c for c in default))
        for script in ('sync_skills.py','engineering_setup.py','install_jdtls.py'):
            self.assertTrue(any(c[0]==old and any(str(arg).endswith(script) for arg in c) for c in default),script)

if __name__=='__main__': unittest.main(verbosity=2)
