import sys, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import boat_fall_probe as probe

class BoatFallProbeTests(unittest.TestCase):
    def fixture(self):
        return '''#8 = Utf8 Lnet/minecraft/world/entity/vehicle/Boat;
  private void checkFallDamage(double, boolean, Object x);
    Code:
         0: iload_3
         1: ifeq          9
         4: aload         6
         6: invokevirtual #28 // Method org/spongepowered/asm/mixin/injection/callback/CallbackInfo.cancel:()V
         9: return
    RuntimeVisibleAnnotations:
        method=["checkFallDamage"]
        value="HEAD"
        cancellable=true
}
'''
    def test_conditional_ground_cancel_anchor(self):
        x=self.fixture();probe.verify_mixin(x,'original')
        for bad in (x.replace('ifeq','ifne'),x.replace('cancellable=true','cancellable=false'),x.replace('value="HEAD"','value="TAIL"')):
            with self.assertRaises(ValueError):probe.verify_mixin(bad,'original')
    def test_method_boundary_cannot_borrow_another_annotation(self):
        x=self.fixture().replace('method=["checkFallDamage"]','method=["wrong"]\n  private void unrelated();\n    RuntimeVisibleAnnotations:\n        method=["checkFallDamage"]')
        with self.assertRaises(ValueError):probe.verify_mixin(x,'original')
    def test_boatload_default_false_anchor(self):
        x='String Boat fall damage\n  49: iconst_0\n  50: invokevirtual #19 // Method net/neoforged/neoforge/common/ModConfigSpec$Builder.define:(Ljava/lang/String;Z)Lx;\n  53: putfield #41 // Field boatFallDamage:Lx;'
        probe.verify_config(x)
        with self.assertRaises(ValueError):probe.verify_config(x.replace('iconst_0','iconst_1'))
    def test_rights_gate_precedes_any_archive_open(self):
        exists=Path.exists
        with patch.object(Path,'exists',autospec=True,side_effect=lambda p:p.name=='.git' or exists(p)),patch.object(probe.artifact_rights,'load_current_policy',return_value={}),patch.object(probe.artifact_rights,'assert_allowed',side_effect=probe.artifact_rights.RightsHoldError('held')),patch.object(probe.zipfile,'ZipFile') as opened:
            with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.inspect(ROOT)
            opened.assert_not_called()
if __name__=='__main__':unittest.main()
