import sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import listed_project_discovery as m

class Tests(unittest.TestCase):
    def record(self,rid,kind,slug,findings=None):
        return {"record_id":rid,"name":"Fixture","research_list":kind,"source_link":"https://modrinth.com/mod/"+slug,"status":"in_progress","findings":findings or []}

    def test_selection_respects_scope_rights_aliases_and_existing_profiles(self):
        records=[self.record("manifest:000001","manifest","held"),self.record("reserve:000001","reserve","held"),
                 self.record("manifest:000002","manifest","valid"),self.record("reserve:000002","reserve","reserve-ok"),
                 self.record("excluded:000002","excluded","excluded"),self.record("manifest:000003","manifest","profiled",[{"field":"provider_project_discovery_profile"}])]
        rows=m.select(records,{"record_ids":{"manifest:000001"},"sha256":set()})
        self.assertEqual(["manifest:000002","reserve:000002"],[r["record_id"] for r,_ in rows])

    def test_dotted_slug_is_safe_but_path_traversal_is_rejected(self):
        records=[self.record("manifest:000005","manifest","port-1.21.1"),
                 self.record("manifest:000006","manifest","bad..slug"),
                 self.record("manifest:000007","manifest",".leading"),
                 self.record("manifest:000008","manifest","trailing.")]
        rows=m.select(records,{"record_ids":set(),"sha256":set()})
        self.assertEqual(["manifest:000005"],[r["record_id"] for r,_ in rows])
        old=m.shared.SLUG
        with m.safe_slug_support():
            self.assertTrue(m.shared.SLUG.fullmatch("port-1.21.1"))
            self.assertFalse(m.shared.SLUG.fullmatch("../escape"))
        self.assertIs(old,m.shared.SLUG)

    def test_provider_report_has_correct_scope_and_no_selection(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        rec=self.record("manifest:000002","manifest","valid")
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            cache=Path(d);pid="Abcd1234"
            m.shared.save(cache,"checks","valid",{"status":"ok","project_id":pid})
            profile=m.shared.profiles.profile({"id":pid,"description":"Current provider description."})
            m.shared.save(cache,"projects",pid,{"profile":profile,"observed_at":"2026-12-14T00:00:00Z","request_url":"https://api.modrinth.com/v2/projects"})
            m.shared.save(cache,"versions",pid,{"status":"ok","total":0,"versions":[],"observed_at":"2026-12-14T00:00:00Z","request_url":"https://api.modrinth.com/v2/project/Abcd1234/version"})
            report,batch=m.build(cache,[(rec,"valid")],set())
            self.assertEqual({"manifest":1},report[0]["records_by_list"])
            self.assertFalse(report[0]["scan_incomplete"])
            self.assertEqual("in_progress",batch[0]["status"])
            self.assertTrue(all(x["attempt_id"].startswith("listed-") for x in batch[0]["attempts"]))
            self.assertIn("not mod-level research failure",batch[0]["findings"][1]["scope"])
            self.assertIn("No download",report[0]["scope"])
            self.assertNotIn("excluded",batch[0]["findings"][0]["field"])

    def test_held_project_id_is_not_profiled(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        rec=self.record("reserve:000002","reserve","alias")
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            cache=Path(d); m.shared.save(cache,"checks","alias",{"status":"ok","project_id":"Abcd1234"})
            self.assertEqual(set(),m.shared.allowed_projects(cache,[(rec,"alias")],{"Abcd1234"}))
            report,batch=m.build(cache,[(rec,"alias")],{"Abcd1234"})
            self.assertEqual("rights_held_alias",report[1]["status"]);self.assertEqual([],batch)

    def test_missing_identity_is_unresolved_not_failed(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        rec=self.record("manifest:000002","manifest","valid")
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            report,batch=m.build(Path(d),[(rec,"valid")],set())
            self.assertTrue(report[0]["scan_incomplete"])
            self.assertEqual("identity_missing",report[1]["status"])
            self.assertEqual([],batch)

if __name__=="__main__":unittest.main()
