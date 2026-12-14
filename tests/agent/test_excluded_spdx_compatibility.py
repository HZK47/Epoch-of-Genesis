import copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_spdx_compatibility as m

class SpdxScreenTests(unittest.TestCase):
    def test_dependency_owner_filter_excludes_unowned_tables_without_mutation(self):
        row={"record_id":"excluded:000001","declared_mod_versions":{"mod_a":"1"},"declared_dependencies":{"mod_a":[{"modId":"forge"}],"other":[{"modId":"minecraft"},{"modId":"x"}]}}
        original=copy.deepcopy(row)
        clean,unowned=m.filter_unowned(row)
        self.assertEqual(row,original)
        self.assertEqual(set(clean["declared_dependencies"]),{"mod_a"})
        self.assertEqual(unowned,[{"record_id":"excluded:000001","declaring_mod_id":"other","dependency_count":2}])
    def test_multiple_declared_mods_keep_their_own_tables(self):
        row={"record_id":"excluded:000002","declared_mod_versions":{"a":"1","b":"2"},"declared_dependencies":{"a":[],"b":[{"modId":"x"}]}}
        clean,unowned=m.filter_unowned(row)
        self.assertEqual(clean["declared_dependencies"],row["declared_dependencies"])
        self.assertEqual(unowned,[])
    def test_batch_links_spdx_field_and_matching_attempt(self):
        rid="excluded:000001";sha="a"*64
        row={"record_id":rid,"sha256":sha,"source_url":"https://example.org/mod.jar"}
        identities={rid:{"record_id":rid,"name":"Example","research_list":"excluded","source_link":"https://example.org","status":"in_progress"}}
        results=m.make_batch([{"type":"baseline","source_record_id":rid,"source_sha256":sha,"status":"within_baseline_range"}],[row],identities,"2026-12-14T16:21:41Z")
        self.assertEqual(len(results),1)
        attempt=results[0]["attempts"][0];finding=results[0]["findings"][0]
        self.assertEqual(attempt["attempt_id"],finding["attempt_id"])
        self.assertTrue(attempt["attempt_id"].startswith("excluded-spdx-dependency-screen-"))
        self.assertEqual(finding["field"],"excluded_spdx_dependency_screen")
        self.assertIn("excluded-spdx-compatibility.jsonl",finding["summary"])

if __name__=="__main__":unittest.main()
