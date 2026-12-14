import sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_compat as pair
import artifact_baseline as baseline

class DependencyOwnerTests(unittest.TestCase):
    def source(self):
        return {'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/source.jar',
                'dependency_metadata_source':'META-INF/neoforge.mods.toml',
                'mod_ids':['main'], 'declared_mod_versions':{'main':'1'},
                'declared_dependencies':{'main':[{'modId':'minecraft','versionRange':'[1.21,1.22)'}],
                                         'ghost':[{'modId':'minecraft','versionRange':'[9,)'},
                                                  {'modId':'lib','versionRange':'[9,)'}]}}
    def test_unowned_table_is_reported_not_compared(self):
        row=self.source()
        lib={'record_id':'manifest:000002','sha256':'b'*64,'source_url':'https://example.org/lib.jar',
             'dependency_metadata_source':'META-INF/neoforge.mods.toml','declared_mod_versions':{'lib':'1'},'declared_dependencies':{}}
        pairs=pair.build([row,lib])
        base=baseline.build([row,lib],{'minecraft':'1.21.1','neoforge':'21.1.268'},'lock')
        self.assertEqual({'main'}, {r['declaring_mod_id'] for r in pairs})
        self.assertEqual({'main'}, {r['declaring_mod_id'] for r in base})
        for report in (pair.coverage([row,lib]),baseline.coverage([row,lib])):
            skipped=report['unowned_dependency_tables']
            self.assertEqual(1,len(skipped))
            self.assertEqual('ghost',skipped[0]['declaring_mod_id'])
            self.assertEqual(2,skipped[0]['dependency_count'])
            self.assertEqual('owner_not_declared',skipped[0]['reason'])
            self.assertTrue(report['scan_incomplete'])
    def test_unknown_or_disagreeing_owners_do_not_become_valid(self):
        row=self.source()
        row['mod_ids']=['main']
        row['declared_mod_versions']={'main':'1','ghost':'1'}
        self.assertNotIn('ghost',pair.known_declared_owners(row))
        row.pop('mod_ids'); row.pop('declared_mod_versions')
        report=pair.coverage([row])
        self.assertEqual({'owner_not_established'}, {e['reason'] for e in report['unowned_dependency_tables']})
        self.assertEqual([],pair.build([row]))
    def test_mod_id_without_version_is_enough_to_bind_owner(self):
        row=self.source();row.pop('declared_mod_versions')
        self.assertIn('main',pair.known_declared_owners(row))
        self.assertEqual(1,len(baseline.build([row],{'minecraft':'1.21.1','neoforge':'21.1.268'},'lock')))

if __name__=='__main__':
    unittest.main()
