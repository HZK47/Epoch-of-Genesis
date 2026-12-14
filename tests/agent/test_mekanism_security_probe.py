import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/agent"))
import mekanism_security_probe as m

class SecurityProbeTests(unittest.TestCase):
    def setUp(self):
        self.outputs=[
            "  public void handle(X);\n String.isEmpty InputValidator.test PacketUtils.blockEntity TileEntitySecurityDesk.addTrusted\n  public final java.lang.String toString();",
            "  public static net.minecraft.world.level.block.entity.BlockEntity blockEntity(net.neoforged.neoforge.network.handling.IPayloadContext, net.minecraft.core.BlockPos);\n IPayloadContext.player Player.level WorldUtils.getTileEntity\n  public static net.minecraft.world.level.block.entity.BlockEntity blockEntity(net.neoforged.neoforge.network.handling.IPayloadContext, long);",
            "  public void addTrusted(java.lang.String);\n GameProfileCache.get SecurityFrequency.addTrusted\n  public mekanism.common.lib.security.SecurityFrequency getFreq();",
        ]
    def test_expected_static_anchors(self):
        self.assertTrue(m.evaluate(self.outputs)["no_common_direct_authorization_symbols_in_handler"])
    def test_new_direct_authorization_requires_review(self):
        self.outputs[0]=self.outputs[0].replace("PacketUtils.blockEntity","SecurityUtils.canAccess PacketUtils.blockEntity")
        with self.assertRaisesRegex(ValueError,"authorization anchor changed"):
            m.evaluate(self.outputs)
    def test_missing_method_boundary_fails_closed(self):
        self.outputs[0]="not a disassembly"
        with self.assertRaisesRegex(ValueError,"method boundary"):
            m.evaluate(self.outputs)
if __name__=="__main__":unittest.main()
