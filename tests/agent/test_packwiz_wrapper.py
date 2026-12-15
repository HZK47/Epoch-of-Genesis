"""Offline tests for the project-local Packwiz wrapper."""
import json, os, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(os.environ.get('EOG_TEST_PROJECT_ROOT', str(Path(__file__).resolve().parents[2])))
SOURCE = Path(os.environ.get('EOG_TEST_PACKWIZ_WRAPPER', str(ROOT/'tools/toolchain/packwiz-wrapper.go')))
GO = ROOT/'.tools/go/bin/go.exe'
ACTIVATE = Path(os.environ.get('EOG_TEST_ACTIVATE', str(ROOT/'tools/toolchain/activate.ps1')))
SETUP_PS = Path(os.environ.get('EOG_TEST_SETUP_PS', str(ROOT/'tools/toolchain/setup.ps1')))

class PackwizWrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='packwiz-wrapper test ', dir=ROOT/'.tmp')
        cls.project = Path(cls.tmp.name)
        cls.bin = cls.project/'.tools/bin'; cls.bin.mkdir(parents=True)
        cls.wrappers = cls.project/'.tools/wrappers'; cls.wrappers.mkdir(parents=True)
        cls.exe = cls.wrappers/'packwiz.exe'
        fake = cls.project/'fixture.go'
        fake.write_text('package main\nimport("encoding/json";"os")\nfunc main(){json.NewEncoder(os.Stdout).Encode(os.Args[1:]); for _,a:=range os.Args[1:]{if a=="--fake-exit=7"{os.Exit(7)}}}\n', encoding='utf8')
        env=os.environ.copy()
        env.update({'GOCACHE':str(ROOT/'.tools/gocache'),'GOPATH':str(ROOT/'.tools/gopath'), 'GOMODCACHE':str(ROOT/'.tools/gomodcache'), 'GOTOOLCHAIN':'local','GOENV':'off','GOPROXY':'off','GOSUMDB':'off','GOWORK':'off','GO111MODULE':'off','APPDATA':str(ROOT/'.tools/go-appdata'),'TEMP':str(ROOT/'.tmp'),'TMP':str(ROOT/'.tmp')})
        for src,out in ((SOURCE,cls.exe),(fake,cls.bin/'packwiz.exe')):
            subprocess.run([str(GO),'build','-o',str(out),str(src)],cwd=ROOT,env=env,timeout=60,check=True,capture_output=True)

        activation=cls.project/'tools/toolchain/activate.ps1'; activation.parent.mkdir(parents=True)
        shutil.copyfile(ACTIVATE,activation)
        shutil.copyfile(ROOT/'tools/toolchain/activate-python-local.ps1',activation.parent/'activate-python-local.ps1')
        shutil.copyfile(SETUP_PS,activation.parent/'setup.ps1')
        (activation.parent/'setup.py').write_text('# fixture', encoding='utf8')
        (cls.project/'tools/agent').mkdir(parents=True)
        (cls.project/'tools/agent/run_bounded.py').write_text('# fixture',encoding='utf8')
        install=cls.project/'.tools/python-local/installs/eog-py31317'
        runtime=install/'runtime'; runtime.mkdir(parents=True)
        (runtime/'python.exe').write_bytes(b'fixture')
        venv=install/'venv'; scripts=venv/'Scripts'; scripts.mkdir(parents=True)
        shutil.copyfile(cls.bin/'packwiz.exe',scripts/'python.exe')
        (install/'complete.json').write_text('{"schema":"eog-local-python-install/v1","version":"3.13.17","archive_sha256":"b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f"}',encoding='utf8')
        (venv/'pyvenv.cfg').write_text(f'home = {runtime}\nexecutable = {runtime / "python.exe"}\nversion = 3.13.17\ninclude-system-site-packages = false\n',encoding='utf8')

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_shell_free_arguments_and_local_defaults(self):
        args=['alpha beta','a&b','quoted"word','unicodé','empty:', 'tail\\','--cache','explicit path']
        result=subprocess.run([str(self.exe),*args],capture_output=True,text=True,encoding='utf8',timeout=10,check=True)
        actual=json.loads(result.stdout)
        self.assertEqual(actual[:4],['--cache',str(self.project/'.tools/packwiz-cache'),'--config',str(self.project/'.tools/packwiz-config.toml')])
        self.assertEqual(actual[4:],args)

    def test_exit_status_is_preserved(self):
        result=subprocess.run([str(self.exe),'--fake-exit=7'],capture_output=True,timeout=10)
        self.assertEqual(result.returncode,7)

    def test_activation_prefers_wrapper_and_forwards_arguments(self):
        script=self.project/'activation-test.ps1'
        script.write_text(". (Join-Path $PSScriptRoot 'tools/toolchain/activate.ps1')\n& packwiz 'space value' 'a&b'\n",encoding='utf8')
        result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script)],capture_output=True,text=True,encoding='utf8',timeout=20,check=True)
        values=json.loads(result.stdout)
        self.assertEqual(values[1],str(self.project/'.tools/packwiz-cache'))
        self.assertEqual(values[3],str(self.project/'.tools/packwiz-config.toml'))
        self.assertEqual(values[4:],['space value','a&b'])

    def test_activation_refuses_missing_wrapper_before_mutating_path(self):
        script=self.project/'missing-activation-test.ps1'
        script.write_text("$before=$env:PATH\ntry { . (Join-Path $PSScriptRoot 'tools/toolchain/activate.ps1'); exit 9 } catch { if($env:PATH -ne $before) {exit 8}; exit 0 }\n",encoding='utf8')
        original=self.exe; temporary=self.wrappers/'missing-wrapper.exe'; original.rename(temporary)
        try: self.assertEqual(subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script)],capture_output=True,timeout=20).returncode,0)
        finally: temporary.rename(original)
    def test_tagged_setup_bootstraps_even_if_wrapper_missing(self):
        original=self.exe; temporary=self.wrappers/'missing-wrapper.exe'; original.rename(temporary)
        try:
            setup=self.project/'tools/toolchain/setup.ps1'
            result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(setup),'-PythonTag','eog-py31317'],capture_output=True,text=True,encoding='utf8',timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('Setup completed.',result.stdout)
        finally: temporary.rename(original)
    def test_missing_binary_is_an_error(self):
        original=self.bin/'packwiz.exe'; temporary=self.bin/'missing-fixture.exe'; original.rename(temporary)
        try: self.assertNotEqual(subprocess.run([str(self.exe)],capture_output=True,timeout=10).returncode,0)
        finally: temporary.rename(original)

if __name__=='__main__': unittest.main(verbosity=2)