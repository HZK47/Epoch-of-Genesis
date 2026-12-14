import sys, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import integrated_crafting_conservation_probe as probe

HELPER = """  public static Object insertIngredients(Object a);
    Code:
      98: invokeinterface #746, 3 // InterfaceMethod org/cyclops/commoncapabilities/api/ingredient/storage/IIngredientComponentStorage.insert:(Ljava/lang/Object;Z)Ljava/lang/Object;
     103: astore        10
     107: aload         10
     109: invokeinterface #659, 2 // InterfaceMethod org/cyclops/commoncapabilities/api/ingredient/IIngredientMatcher.isEmpty:(Ljava/lang/Object;)Z
     114: ifne          161\n     151: aload         11
     153: aload         10
     155: invokeinterface #395, 2 // InterfaceMethod java/util/List.add:(Ljava/lang/Object;)Z
}
"""
HANDLER = """  protected boolean insertCrafting(Object a);
    Code:
      83: invokestatic #669 // Method org/cyclops/integratedcrafting/core/CraftingHelpers.getCraftingJobBufferStorageGetter:(Lorg/cyclops/integratedcrafting/api/crafting/CraftingJob;)Ljava/util/function/Function;
      86: iload         7
      88: invokestatic #764 // Method org/cyclops/integratedcrafting/core/CraftingHelpers.insertCrafting:(Ljava/util/function/Function;)Z
  protected boolean consumeAndInsertCrafting(Object a);
    Code:
     133: invokevirtual #787 // Method removeCraftingJobProcessingPendingIngredientsEntry:(LJob;Ljava/util/Map;)Z
     136: ifeq          193
     187: invokevirtual #630 // Method unregisterIngredientObserver:(LObject;)V
     196: invokevirtual #680 // Method org/cyclops/integratedcrafting/api/crafting/CraftingJob.setInvalidInputs:(Z)V
}
"""

class ConservationProbeTests(unittest.TestCase):
    def test_remainder_uses_storage_result(self):
        self.assertEqual(10, probe.verify_remainder(HELPER)['returned_slot'])
        with self.assertRaisesRegex(ValueError, 'remainder'):
            probe.verify_remainder(HELPER.replace('153: aload         10', '153: aload         9'))
        with self.assertRaisesRegex(ValueError, 'Empty remainder'):
            probe.verify_remainder(HELPER.replace('ifne          161', 'ifne          150'))
    def test_failure_checks_fallback_and_observer_branch(self):
        self.assertTrue(probe.verify_failure(HANDLER)['pending_entry_removal_guards_observer_cleanup'])
        with self.assertRaisesRegex(ValueError, 'false branch'):
            probe.verify_failure(HANDLER.replace('ifeq          193', 'ifeq          180'))
        with self.assertRaisesRegex(ValueError, 'fallback'):
            probe.verify_failure(HANDLER.replace('getCraftingJobBufferStorageGetter:', 'getNetworkStorageGetter:'))
    def test_duplicate_method_is_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, 'one disassembled method'):
            probe.verify_remainder(HELPER[:-2] + HELPER)
    def test_current_rights_gate_precedes_archive_read(self):
        original_exists=Path.exists
        with patch.object(Path, 'exists', autospec=True, side_effect=lambda p: p.name=='.git' or original_exists(p)), \
             patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed', side_effect=probe.artifact_rights.RightsHoldError('held')), \
             patch.object(probe.zipfile, 'ZipFile') as opened:
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT)
            opened.assert_not_called()

if __name__=='__main__': unittest.main()
