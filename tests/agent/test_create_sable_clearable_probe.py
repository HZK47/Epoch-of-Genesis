import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import create_sable_clearable_probe as probe

def fixture():
    start = 'public class Example extends Base'
    write = '  public void write(Tag t);\n    getfield // Field heldItem:LItem;\n    ldc // String HeldItem\n'
    return {
        'drain': start + ' implements Other {\n' + write + '}\n',
        'arm': start + ' implements Other {\n' +
            '  public void destroy();\n    getfield // Field heldItem:LItem;\n    invokevirtual // Method ItemStack.isEmpty:()Z\n    invokestatic // Method Block.popResource:()V\n' + write + '}\n',
        'depot': start + ' implements net.minecraft.world.Clearable {\n' +
            '  public void clearContent();\n    getfield // Field processingOutputBuffer:LBuffer;\n    invokevirtual // Method net/minecraft/core/NonNullList.clear:()V\n    getfield // Field incoming:Ljava/util/List;\n    invokeinterface // InterfaceMethod java/util/List.clear:()V\n    aconst_null\n    putfield // Field heldItem:LItem;\n' +
            write + '    ldc // String OutputBuffer\n    ldc // String Incoming\n}\n',
    }

class ProbeTests(unittest.TestCase):
    def test_expected_anchors(self):
        self.assertTrue(all(probe.verify(fixture()).values()))

    def test_arm_field_write_is_rejected(self):
        data = fixture()
        data['arm'] = data['arm'].replace('    invokestatic // Method Block.popResource:()V', '    putfield // Field heldItem:LItem;\n    invokestatic // Method Block.popResource:()V')
        with self.assertRaises(ValueError):
            probe.verify(data)

    def test_neighboring_method_cannot_supply_clear_anchor(self):
        data = fixture()
        data['depot'] = data['depot'].replace('    invokeinterface // InterfaceMethod java/util/List.clear:()V\n', '')
        data['depot'] += '  public void unrelated();\n    invokeinterface // InterfaceMethod java/util/List.clear:()V\n'
        with self.assertRaises(ValueError):
            probe.verify(data)

    def test_policy_rejection_precedes_jar_open(self):
        with patch.object(probe, 'ROOT', Path('C:/EoG') / 'isolated-checkout'), \
             patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed', side_effect=ValueError('held')), \
             patch.object(probe.zipfile, 'ZipFile') as archive:
            with self.assertRaisesRegex(ValueError, 'held'):
                probe.inspect('C:/EoG')
            archive.assert_not_called()

if __name__ == '__main__':
    unittest.main()
