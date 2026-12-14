import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import thirst_jade_probe as probe


class ThirstJadeProbeTests(unittest.TestCase):
    def fixture(self):
        source=('org.spongepowered.asm.mixin.injection.Redirect(\n'
                ' method=["readDefault"]\n target="'+probe.ANNOTATION+'"\n'
                'value=[class Lsnownee/jade/api/view/FluidView;]')
        target=('  public static snownee.jade.api.view.FluidView readDefault(one);\n'
                ' invokestatic Method '+probe.TARGET+'\n'
                '  public static snownee.jade.api.view.FluidView readDefault(two);\n return')
        return source,target

    def test_counts_target_invocations_without_runtime_verdict(self):
        source,target=self.fixture()
        self.assertEqual(probe.compare(source,target),{'jade_readDefault_overloads':2,'overloads_with_literal_target_invocation':1})
        evidence=json.loads((ROOT/'docs/research/thirst-jade-bytecode-evidence.json').read_text(encoding='utf8'))
        self.assertIn('not proof',evidence['scope'])

    def test_missing_redirect_is_not_silently_accepted(self):
        source,target=self.fixture()
        with self.assertRaisesRegex(ValueError,'Redirect'):
            probe.compare(source.replace('readDefault','other'),target)

    def test_held_candidate_is_rejected_before_path_access(self):
        policy={'record_ids':frozenset({'excluded:000189'}),'sha256':frozenset(),'reason':'test'}
        with patch.object(probe.jar_audit,'local_path',side_effect=AssertionError('opened')):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.checked(probe.THIRST,policy,'some.class')


if __name__=='__main__':unittest.main()
