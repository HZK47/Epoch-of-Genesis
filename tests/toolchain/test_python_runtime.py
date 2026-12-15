import base64, ctypes, os, pathlib, stat, subprocess, sys, tempfile, time, unittest, zipfile

ROOT = pathlib.Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'))
SCRIPT = pathlib.Path(os.environ.get('EOG_TEST_PYTHON_RUNTIME',str(ROOT/'tools/toolchain/python-runtime.ps1')))

class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'.tmp')
        self.addCleanup(self.temp.cleanup)
        self.base = pathlib.Path(self.temp.name)
        self.archive = self.base/'fixture.zip'
        self.output = self.base/'output'

    def archive_with(self, names, link=False):
        with zipfile.ZipFile(self.archive,'w') as out:
            for name in names:
                info=zipfile.ZipInfo(name)
                if link: info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
                out.writestr(info,b'test')

    def command(self, code):
        ps = ". '"+str(SCRIPT)+"'; "+code
        data=base64.b64encode(ps.encode('utf-16le')).decode('ascii')
        return subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand',data],stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)

    def extract(self):
        return self.command("Expand-SafeArchive '"+str(self.archive)+"' '"+str(self.output)+"'")

    def test_valid_extract(self):
        self.archive_with(['a/b.txt'])
        self.assertEqual(self.extract().returncode,0)
        self.assertEqual((self.output/'a/b.txt').read_bytes(),b'test')

    def test_parent_traversal_refused_before_extract(self):
        self.archive_with(['../escape.txt'])
        self.assertNotEqual(self.extract().returncode,0)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.base/'escape.txt').exists())

    def test_absolute_colon_and_backslash_refused(self):
        for name in ['/absolute', 'C:/absolute', 'dir//file']:
            self.archive_with([name]);self.assertNotEqual(self.extract().returncode,0);self.assertFalse(self.output.exists())
        self.archive_with(['dir/file'])
        self.archive.write_bytes(self.archive.read_bytes().replace(b'dir/file',b'dir\\file'))
        self.assertNotEqual(self.extract().returncode,0);self.assertFalse(self.output.exists())

    def test_case_collision_refused(self):
        self.archive_with(['Foo.txt','foo.txt']);self.assertNotEqual(self.extract().returncode,0);self.assertFalse(self.output.exists())

    def test_symlink_refused(self):
        self.archive_with(['link'],link=True);self.assertNotEqual(self.extract().returncode,0);self.assertFalse(self.output.exists())

    def test_reserved_and_trailing_dot_refused(self):
        for name in ['con.txt','bad./file']:
            self.archive_with([name]);self.assertNotEqual(self.extract().returncode,0);self.assertFalse(self.output.exists())

    def test_existing_destination_preserved(self):
        self.archive_with(['good']);self.output.mkdir();(self.output/'keep').write_text('preserved')
        self.assertNotEqual(self.extract().returncode,0);self.assertEqual((self.output/'keep').read_text(),'preserved')

    def test_digest_mismatch_refused(self):
        self.archive_with(['good']);result=self.command("Check-Archive '"+str(self.archive)+"' '"+('0'*64)+"'")
        self.assertNotEqual(result.returncode,0)

    def test_repair_quarantines_corrupt_cache_before_bounded_retry(self):
        self.archive.write_bytes(b'corrupt');url='http://127.0.0.1:1/unavailable'
        code="Get-Pinned '"+str(self.base)+"' '"+url+"' '"+str(self.archive)+"' '"+('0'*64)+"' $true"
        self.assertNotEqual(self.command(code).returncode,0)
        self.assertFalse(self.archive.exists())
        preserved=list(self.base.glob('fixture.zip.corrupt-*'))
        self.assertEqual(len(preserved),1);self.assertEqual(preserved[0].read_bytes(),b'corrupt')

    @unittest.skipUnless(os.name=='nt','Windows process tree')
    def test_watchdog_terminates_hanging_process_tree(self):
        child=self.base/'child.py'; pids=self.base/'pids.txt'
        child.write_text("import os,pathlib,subprocess,sys,time\nchild=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\npathlib.Path(sys.argv[1]).write_text(str(os.getpid())+' '+str(child.pid))\ntime.sleep(60)\n")
        code="Invoke-Watchdog '"+sys.executable+"' @('"+str(child)+"','"+str(pids)+"') '"+str(self.base)+"' 3"
        result=self.command(code)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('watchdog_timeout_log_',result.stderr.decode(errors='replace'))
        self.assertTrue(pids.exists())
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.WaitForSingleObject.restype=ctypes.c_uint32
        kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        for pid in map(int,pids.read_text().split()):
            handle=kernel.OpenProcess(0x00100000,False,pid)
            if handle:
                try:self.assertEqual(kernel.WaitForSingleObject(handle,5000),0)
                finally:kernel.CloseHandle(handle)

if __name__ == '__main__': unittest.main()
