import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
from unittest.mock import patch
import router_moving_probe as probe

SAMPLE = """  public void onRemove(A, boolean);
    Code:
      29: iload         5
      36: invokedynamic #105, 0 // InvokeDynamic #0:accept:(Lme/desht/modularrouters/block/ModularRouterBlock;ZLthing;)V
  private void lambda$onRemove$0(boolean);
    Code:
       0: iload_1
       1: ifne          14
       8: invokevirtual #480 // getBuffer
      11: invokestatic #490 // dropInventoryItems
      14: aload_2
BootstrapMethods:
  0: #721
    Method arguments:
      REF_invokeVirtual me/desht/modularrouters/block/ModularRouterBlock.lambda$onRemove$0:(ZLthing;)V
"""
class Tests(unittest.TestCase):
    def test_valid_structure(self): self.assertTrue(probe.verify(SAMPLE)['true_flag_skips_direct_buffer_drop'])
    def test_reversed_guard_rejected(self):
        with self.assertRaises(ValueError): probe.verify(SAMPLE.replace('ifne          14', 'ifeq          14'))
    def test_wrong_capture_rejected(self):
        with self.assertRaises(ValueError): probe.verify(SAMPLE.replace('iload         5', 'iload         4'))
    def test_wrong_linkage_rejected(self):
        with self.assertRaises(ValueError): probe.verify(SAMPLE.replace('REF_invokeVirtual', 'REF_invokeStatic'))
    def test_rights_hold_precedes_artifact_read(self):
        with patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), patch.object(probe.artifact_rights, 'assert_allowed', side_effect=ValueError('hold')), patch.object(probe.zipfile, 'ZipFile') as opened:
            with self.assertRaisesRegex(ValueError, 'hold'): probe.inspect('C:/EoG')
            opened.assert_not_called()
if __name__ == '__main__': unittest.main()
