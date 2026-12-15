import contextlib,json,unittest
from unittest import mock
import test_nvidia_canary as base
class LateArrival(base.CanaryTests):
 def test_lower_sorted_new_source_found_after_wrap(self):
  cache=self.root/'cache';state=cache/'state';state.mkdir(parents=True)
  snapshot={'statuses':{},'project_candidates':{},'held_keys':[]}
  def add(i):
   rid='manifest:%06d'%i;snapshot['statuses'][rid]='allowed';snapshot['project_candidates'][rid]=['modrinth:abcd1234']
   (state/('manifest-%06d--AbCd1234--Vrsn1234.json'%i)).write_text(json.dumps({'stages':{'project':{'receipt_sha256':'a'*64}}}))
  add(10)
  with mock.patch.object(base.child.builder.capture,'CACHE',cache),mock.patch.object(base.child,'source_admission',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(base.scheduler.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(base.scheduler.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(snapshot)),mock.patch.object(base.scheduler.rights,'check_unchanged'),mock.patch.object(base.child,'_load_guarded',return_value={'has_useful_text':True}):
   tasks,_=base.scheduler.build_plan(limit=16,after='',scan_cap=128);self.assertEqual(tasks[-1]['record_id'],'manifest:000010')
   add(5)
   tasks,scan=base.scheduler.build_plan(limit=16,after='manifest:000010',scan_cap=128);self.assertEqual(tasks,[]);self.assertEqual(scan['last_checked'],'')
   tasks,_=base.scheduler.build_plan(limit=16,after='',scan_cap=128);self.assertIn('manifest:000005',[x['record_id'] for x in tasks])
if __name__=='__main__':unittest.main(verbosity=2)