import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('jar_handoff', ROOT/'tools/agent/jar_handoff.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class HandoffTests(unittest.TestCase):
    def exercise(self, foreign=False, live=False, failed_restart=False):
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as tmp:
            base=Path(tmp); markers={n:base/n for n in ('nvidia','static','source','readme')}
            coordinator=base/'owner';coordinator.write_text('stop')
            if foreign: markers['source'].write_text('foreign')
            events=[];states=[]
            def bounded(script,args,seconds):
                if args == ['--stop']:
                    name=next(n for n,s in mod.SCRIPTS.items() if s==script)
                    events.append(('stop',name));markers[name].write_text(name)
                    return 'stop_requested','log'
                events.append(('scan',script))
                self.assertTrue(all(p.exists() for p in markers.values()))
                self.assertFalse(live)
                return 'batch_complete','log'
            def resume(name):
                def fn(*args): events.append(('resume',name));return 42
                return fn
            with patch.object(mod,'MARKERS',markers), patch.object(mod.census,'STOP',coordinator), \
                 patch.object(mod,'save',side_effect=lambda v:states.append(dict(v))), \
                 patch.object(mod,'bounded',side_effect=bounded), patch.object(mod,'stopped',return_value=True), \
                 patch.object(mod,'ready_to_resume',return_value=True), \
                 patch.object(mod.census,'no_matching_processes',return_value=True), \
                 patch.object(mod.scheduler,'original_process_dead',return_value=not live), \
                 patch.object(mod.handoff,'resume_nvidia',side_effect=(lambda *a: 'not_safely_stopped') if failed_restart else resume('nvidia')), \
                 patch.object(mod.handoff,'resume_waiter',side_effect=lambda name,*a:resume(name)()), \
                 patch.object(mod,'restore_static',side_effect=lambda *a: {'pid':resume('static')()}):
                result=mod.run(max_wait=1,batch_size=1)
            if foreign:
                self.assertEqual(result['error_code'],'preexisting_stop_marker')
                self.assertEqual(markers['source'].read_text(),'foreign')
                self.assertEqual(events,[])
            elif live:
                self.assertEqual(result['error_code'],'legacy_process_live_or_unknown')
                self.assertFalse(any(x[0]=='scan' for x in events))
                self.assertEqual(len([x for x in events if x[0]=='resume']),4)
            else:
                self.assertEqual(result['scan'],'batch_complete')
                self.assertEqual(result['state'],'restoration_incomplete' if failed_restart else 'finished')
                self.assertEqual(len([x for x in events if x[0]=='resume']),3 if failed_restart else 4)
                if not failed_restart:
                    self.assertLess(events.index(('scan','static_jar_batch.py')),events.index(('resume','nvidia')))
    def test_clean(self): self.exercise()
    def test_foreign_stop_preserved(self): self.exercise(foreign=True)
    def test_legacy_process_blocks_scan(self): self.exercise(live=True)
    def test_failed_restart_not_reported_as_finished(self): self.exercise(failed_restart=True)

if __name__ == '__main__': unittest.main()
