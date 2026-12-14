import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / "tools/agent"))
import manifest_side_dependency as m

class SideDependencyTests(unittest.TestCase):
    def setUp(self):
        self.manifest = [{"Mod":"Source","Side":"Both","Decision":"Include","Link":""},
                         {"Mod":"Target","Side":"Server only","Decision":"Library","Link":""}]
        self.policy = {"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.src = {"record_id":"manifest:000001","name":"Source","sha256":"a"*64,
                    "source_url":"https://example.org/source.jar",
                    "dependency_metadata_source":"META-INF/neoforge.mods.toml",
                    "mod_ids":["source"],"declared_mod_versions":{"source":"1"},
                    "declared_dependencies":{"source":[{"modId":"target","type":"required","side":"BOTH","versionRange":"[1,)"}]}}
        self.dst = {"record_id":"manifest:000002","name":"Target","sha256":"b"*64,
                    "source_url":"https://example.org/target.jar",
                    "dependency_metadata_source":"META-INF/neoforge.mods.toml",
                    "mod_ids":["target"],"declared_mod_versions":{"target":"1"},
                    "declared_dependencies":{}}
    def report(self):
        return m.calculate([self.src,self.dst],self.manifest,self.policy)
    def test_required_both_sides_finds_client_label_gap(self):
        rows=self.report()
        self.assertEqual(1, rows[0]["leads"])
        self.assertEqual(["CLIENT"], rows[1]["manifest_side_gap"])
        self.assertEqual("manifest:000002", rows[1]["target_record_id"])
    def test_optional_legacy_and_unowned_tables_are_not_claimed(self):
        self.src["declared_dependencies"]={"source":[{"modId":"target","type":"optional"},{"modId":"target","mandatory":True}],"foreign":[{"modId":"target","type":"required"}]}
        rows=self.report()
        self.assertEqual(0,rows[0]["leads"])
        self.assertEqual(1,rows[0]["skipped"]["legacy_mandatory_uninterpreted"])
        self.assertEqual(1,rows[0]["skipped"]["unowned_dependency_tables"])
    def test_held_id_and_hash_alias_are_never_providers(self):
        self.policy["sha256"].add("b"*64)
        rows=self.report()
        self.assertEqual(0,rows[0]["leads"])
        self.assertEqual(1,rows[0]["skipped"]["rights_held_candidates"])
        self.assertEqual(1,rows[0]["counts"]["no_other_main_manifest_provider_observed"])
    def test_dependency_side_outside_source_label_is_not_a_gap(self):
        self.manifest[0]["Side"]="Server only"
        self.src["declared_dependencies"]["source"][0]["side"]="CLIENT"
        rows=self.report()
        self.assertEqual(0,rows[0]["leads"])
        self.assertEqual(1,rows[0]["counts"]["source_side_excludes_dependency_side"])
    def test_explicit_name_mismatch_fails_closed(self):
        self.src["name"]="Wrong"
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            self.report()

if __name__=="__main__":
    unittest.main()
