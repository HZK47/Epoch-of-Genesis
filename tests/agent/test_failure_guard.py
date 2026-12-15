import contextlib, hashlib, importlib.util, io, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'))
MODULE=Path(os.environ.get('EOG_TEST_MOD_INDEX',str(ROOT/'.tmp/failure-guard-stage/mod_index.py')))
spec=importlib.util.spec_from_file_location('failure_guard_index',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def subject(rid='manifest:000001'):
 return {'record_id':rid,'name':'Fixture','research_list':'manifest','list_entry':{'fields':{'Link':'https://example.org/project'}}}
def row(rid='manifest:000001',status='in_progress',attempts=None):
 return {'record_id':rid,'name':'Fixture','research_list':'manifest','source_link':'https://example.org/project','status':status,'attempts':attempts or [],'findings':[]}
def negatives():
 return [{'attempt_id':str(i),'method':'fixture','target':'https://example.invalid/project?page='+str(i),'observed_at':'2026-01-01T00:00:00Z','outcome':'not_found','evidence':'fixture'} for i in range(10)]
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.out=self.root/'docs/research';self.out.mkdir(parents=True);self.dest=self.out/m.RESEARCH_FILE;self.batch=self.root/'batch.jsonl'
  for obj,name,val in [(m,'ROOT',self.root),(m,'OUT',self.out),(m,'research_subjects',lambda:{rid:subject(rid) for rid in ('manifest:000001','manifest:000002')})]:
   p=mock.patch.object(obj,name,val);p.start();self.addCleanup(p.stop)
 def write(self,path,rows):path.write_text(''.join(json.dumps(v,sort_keys=True)+'\n' for v in rows),encoding='utf8')
 def merge(self):
  with contextlib.redirect_stdout(io.StringIO()):return m._merge_research_locked(self.batch,hashlib.sha256(self.dest.read_bytes()).hexdigest() if self.dest.exists() else None)
 def test_same_project_pagination_cannot_create_failed_transition(self):
  self.write(self.dest,[row()]);self.write(self.batch,[row(status='failed',attempts=negatives())]);before=self.dest.read_bytes()
  with self.assertRaisesRegex(ValueError,'new_failed_status_requires_verified_leads'):self.merge()
  self.assertEqual(self.dest.read_bytes(),before)
 def test_new_failed_row_rejected_without_creating_overlay(self):
  self.write(self.batch,[row(status='failed',attempts=negatives())])
  with self.assertRaisesRegex(ValueError,'new_failed_status_requires_verified_leads'):self.merge()
  self.assertFalse(self.dest.exists())
 def test_existing_failed_row_survives_unrelated_merge(self):
  old=row(status='failed',attempts=negatives());other=row('manifest:000002');self.write(self.dest,[old,other]);self.write(self.batch,[other]);self.assertEqual(self.merge(),0)
  rows={v['record_id']:v for v in map(json.loads,self.dest.read_text().splitlines())};self.assertEqual(rows['manifest:000001'],old)
 def test_one_rejected_row_prevents_other_rows_from_being_written(self):
  original=[row(),row('manifest:000002')];self.write(self.dest,original);changed=row('manifest:000002',attempts=[dict(negatives()[0],outcome='blocked')]);self.write(self.batch,[changed,row(status='failed',attempts=negatives())]);before=self.dest.read_bytes()
  with self.assertRaisesRegex(ValueError,'new_failed_status_requires_verified_leads'):self.merge()
  self.assertEqual(self.dest.read_bytes(),before)
if __name__=='__main__':unittest.main(verbosity=2)
