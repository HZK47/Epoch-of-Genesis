import importlib.util,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('corpse_queue_probe',ROOT/'tools/agent/corpse_curios_queue_probe.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
QUEUE='''  public static void scheduleCurioRestoration(java.lang.Object, java.util.List);
    Code:
       0: getstatic #1 // Field pendingItems:Ljava/util/Map;
       5: invokeinterface #2 // InterfaceMethod java/util/Map.put:(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
      10: pop
      11: getstatic #3 // Field scheduledTimes:Ljava/util/Map;
      16: invokeinterface #2 // InterfaceMethod java/util/Map.put:(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
      20: return
  private static void processPendingItems(java.lang.Object);
    Code:
       0: getstatic #1 // Field pendingItems:Ljava/util/Map;
       5: invokeinterface #4 // InterfaceMethod java/util/Map.remove:(Ljava/lang/Object;)Ljava/lang/Object;
      10: invokestatic #5 // Method top/theillusivec4/curios/api/CuriosApi.getCuriosInventory:(Lx;)Ljava/util/Optional;
      15: invokevirtual #6 // Method java/util/Optional.ifPresent:(Ljava/util/function/Consumer;)V
      20: return
  private static void other();
'''
CONTAINER='''  private void transferItemsToCurios(java.lang.Object);
    Code:
       0: invokeinterface #1 // InterfaceMethod java/util/function/Consumer.accept:(Ljava/lang/Object;)V
       5: invokeinterface #2 // InterfaceMethod java/util/List.set:(ILjava/lang/Object;)Ljava/lang/Object;
      10: invokestatic #3 // Method com/leclowndu93150/corpsecurioscompat/util/DelayedCurioHandler.scheduleCurioRestoration:(Lx;)V
      15: return
  private void another();
'''
class ProbeTests(unittest.TestCase):
 def test_expected_sequences(self):self.assertTrue(all(p.flags(QUEUE,CONTAINER).values()))
 def test_missing_discard_or_optional_or_schedule_is_rejected(self):
  for q,c in ((QUEUE.replace('pop','nop'),CONTAINER),(QUEUE.replace('Optional.ifPresent','Optional.other'),CONTAINER),(QUEUE,CONTAINER.replace('List.set','List.add'))):
   with self.subTest(),self.assertRaises(ValueError):p.flags(q,c)
 def test_hash_mismatch_prevents_javap(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   jar=Path(d)/'fixture.jar';jar.write_bytes(b'not the expected JAR')
   with patch.object(p.subprocess,'run',side_effect=AssertionError('javap ran')):
    with self.assertRaisesRegex(ValueError,'SHA-256'):p.inspect(jar,'0'*64,javap='javap')
if __name__=='__main__':unittest.main()
