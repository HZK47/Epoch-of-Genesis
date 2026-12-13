from contextlib import closing
import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[2]
TOOLS=ROOT/'tools/agent'

def load(name):
    spec=importlib.util.spec_from_file_location(name,TOOLS/(name+'.py')); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

class ToolTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)

    def test_index_refresh_and_deletion(self):
        m=load('context'); (self.path/'docs').mkdir(); f=self.path/'docs'/'x.csv'; f.write_text('ID,Text\nPKG-001,"headless\nserver"\n',encoding='utf-8')
        with closing(m.connect(self.path/'db.sqlite')) as con:
            self.assertEqual(m.refresh(con,self.path)['changed_files'],1)
            self.assertEqual(m.refresh(con,self.path)['changed_files'],0)
            hit=m.search(con,'PKG-001')[0]; self.assertEqual((hit['first_line'],hit['last_line']),(2,3))
            f.write_text('ID,Text\nNEW-001,changed\n',encoding='utf-8'); m.refresh(con,self.path)
            self.assertFalse(m.search(con,'PKG-001')); self.assertTrue(m.search(con,'NEW-001'))
            f.unlink(); self.assertEqual(m.refresh(con,self.path)['removed_files'],1); self.assertFalse(m.search(con,'NEW-001'))

    def test_texture_starters(self):
        m=load('texture')
        for kind in ('ingot','crystal','ore','tile','machine'):
            for palette in m.PALETTES:
                p=self.path/(kind+'-'+palette+'.png'); pixels=m.draw(kind,palette); p.write_bytes(m.encode(pixels)); result=m.inspect(p)
                self.assertEqual(result['size'],[16,16]); self.assertLessEqual(result['opaque_colors'],10)
                self.assertEqual(result['alpha_values'],[0,255] if kind in ('ingot','crystal') else [255]); self.assertEqual(result['visual_review'],'PENDING')
        p.write_bytes(p.read_bytes()[:-1]); self.assertRaises(ValueError,m.inspect,p)

    def test_timeout(self):
        cmd=[sys.executable,str(TOOLS/'run_bounded.py'),'--seconds','1','--',sys.executable,'-c','import time; time.sleep(20)']
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,124,result.stderr); self.assertIn('exit=124',result.stdout)

    def test_bounded_success_failure_and_descendant_cleanup(self):
        wrapper = [sys.executable, str(TOOLS/'run_bounded.py'), '--seconds', '5', '--', sys.executable]
        success = subprocess.run(wrapper + ['-c', 'pass'], capture_output=True, text=True, timeout=20)
        self.assertEqual(success.returncode, 0, success.stderr)
        failure = subprocess.run(wrapper + ['-c', 'raise SystemExit(7)'], capture_output=True, text=True, timeout=20)
        self.assertEqual(failure.returncode, 7, failure.stderr)
        sentinel = self.path/'descendant-survived'
        child = 'import time,pathlib; time.sleep(4); pathlib.Path(' + repr(str(sentinel)) + ').write_text("survived")'
        parent = 'import subprocess,sys,time; subprocess.Popen([sys.executable,"-c",' + repr(child) + ']); time.sleep(30)'
        timeout = subprocess.run([sys.executable, str(TOOLS/'run_bounded.py'), '--seconds', '1', '--', sys.executable, '-c', parent], capture_output=True, text=True, timeout=30)
        self.assertEqual(timeout.returncode, 124, timeout.stderr)
        time.sleep(4.5)
        self.assertFalse(sentinel.exists(), 'Descendant survived the bounded timeout')

    def test_digest_redaction(self):
        m=load('log_digest'); p=self.path/'test.log'; p.write_text('Error token=supersecret\nError token=supersecret\nNormal\n')
        result=m.digest(p); self.assertEqual(result[0][0],2); self.assertNotIn('supersecret',str(result))

    def test_scheduler(self):
        m=load('tasks'); plan=[{'Step':'0.1','Task':'A','Depends on':'—','Requirements':'A','Exit check':'A'},{'Step':'0.2','Task':'B','Depends on':'0.1, Q-003','Requirements':'B','Exit check':'B'}]
        self.assertEqual([r['step'] for r in m.ready(plan,{})],['0.1'])
        self.assertEqual([r['step'] for r in m.ready(plan,{'0.1':{'status':'done','evidence':'checkpoint'}})],['0.2'])
        self.assertEqual(m.ready(plan,{'0.1':{'status':'done'}}),[])
        plan.append({'Step':'1.1','Task':'C','Depends on':'0.x','Requirements':'C','Exit check':'C'})
        self.assertEqual([r['step'] for r in m.ready(plan,{'0.1':{'status':'done','evidence':'a'}})],['0.2'])

if __name__=='__main__': unittest.main()
