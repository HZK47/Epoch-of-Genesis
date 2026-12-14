import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_loader_range_conflicts as audit


class LoaderRangeConflictTests(unittest.TestCase):
    baseline={'minecraft':'1.21.1','neoforge':'21.1.268'}
    def row(self,rid,expression,side='BOTH'):
        return {'record_id':rid,'sha256':rid*64,'source_url':'https://example.org/'+rid+'.jar',
                'dependency_metadata_source':'META-INF/neoforge.mods.toml',
                'declared_mod_versions':{rid:'1'}, 'declared_dependencies':{rid:[{'modId':'neoforge','type':'required','versionRange':expression,'side':side}]}}

    def test_known_disjoint_ranges_and_pinned_result(self):
        a=self.row('a','[21.1.200,21.1.248]');b=self.row('b','[21.1.265,21.2)')
        result=audit.build([a,b],self.baseline)
        self.assertEqual(result[0]['counts']['eligible'],2)
        self.assertEqual(len(result),2)
        self.assertEqual(result[1]['pinned_result'],'not_both_match_pinned_loader_model')
        self.assertEqual(result[1]['shared_sides'],['CLIENT','SERVER'])

    def test_direct_disjoint_ranges_can_both_pass_loader_fallback(self):
        a=self.row('a','[21.0,21.1)');b=self.row('b','[21.1.265,21.2)')
        pair=audit.build([a,b],self.baseline)[1]
        self.assertEqual(pair['pinned_result'],'both_match_pinned_loader_model')
        self.assertTrue(pair['left']['pinned_match']['fallback'])

    def test_bounds_sides_and_unsupported_expressions_are_conservative(self):
        self.assertFalse(audit.disjoint(audit.bounds('[21.1,21.2]'),audit.bounds('[21.2,21.3)')))
        self.assertTrue(audit.disjoint(audit.bounds('[21.1,21.2)'),audit.bounds('[21.2,21.3)')))
        self.assertIsNone(audit.bounds('[21.0-beta,21.1)'))
        self.assertIsNone(audit.bounds('[21.0,21.1),[21.2,21.3)'))
        a=self.row('a','[21.1,21.2)','CLIENT');b=self.row('b','[21.2,21.3)','SERVER');c=self.row('c','[21.0-beta,21.1)')
        result=audit.build([a,b,c],self.baseline)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['counts']['unsupported_range'],1)

    def test_unowned_required_range_is_visible_but_not_compared(self):
        a=self.row('a','[21.1.200,21.1.248]')
        b=self.row('b','[21.1.265,21.2)')
        b['declared_dependencies']={'wrong_owner':b['declared_dependencies']['b']}
        result=audit.build([a,b],self.baseline)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['counts']['unowned_required_declarations'],1)
        self.assertEqual(result[0]['unowned_dependency_tables'][0]['declaring_mod_id'],'wrong_owner')
        self.assertTrue(result[0]['scan_incomplete'])

    def test_unverified_loader_fallback_is_not_assumed(self):
        result=audit.pinned_match('[21.0,21.1)',{'minecraft':'1.21.1','neoforge':'21.1.267'})
        self.assertFalse(result['direct'])
        self.assertIsNone(result['effective_static_model'])


if __name__=='__main__':unittest.main()
