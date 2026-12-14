import sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import mixin_method_leads as m

class MixinLeadsTests(unittest.TestCase):
    def setUp(self):
        self.ids=("manifest:000001","manifest:000002")
        self.sha=("a"*64,"b"*64)
        self.catalog=[{"record_id":rid,"sha256":sha,"source_url":"https://example.org/"+str(i)+".jar"} for i,(rid,sha) in enumerate(zip(self.ids,self.sha))]
        self.identity={rid:{"record_id":rid,"name":rid,"research_list":"manifest","source_link":"","status":"in_progress"} for rid in self.ids}
        self.policy={"record_ids":set(),"sha256":set()}
        self.report=[{"type":"scan_summary","catalog_sha256_lf_canonical":"digest","rights_held_record_ids":[],"rights_held_sha256":[]},
                     {"type":"possible_method_overlap","target_symbol":"net.example.Target","selector":"doThing(I)V",
                      "participants":[{"record_id":rid,"sha256":sha,"kind":"Inject"} for rid,sha in zip(self.ids,self.sha)]}]

    def test_per_record_leads_are_version_scoped_and_not_conflicts(self):
        rows=m.build(self.report,self.catalog,self.identity,self.policy,"digest","f"*64,"2026-12-14T14:39:37Z")
        self.assertEqual(2,len(rows))
        self.assertEqual("literal_mixin_method_overlap_screen",rows[0]["findings"][0]["field"])
        self.assertIn("not proof of a conflict",rows[0]["findings"][0]["summary"])
        self.assertIn(self.sha[0],rows[0]["findings"][0]["summary"])

    def test_stale_rights_policy_is_rejected_before_processing(self):
        self.policy["record_ids"].add(self.ids[0])
        with self.assertRaisesRegex(ValueError,"rights policy changed"):
            m.build(self.report,self.catalog,self.identity,self.policy,"digest","f"*64,"2026-12-14T14:39:37Z")

    def test_held_candidate_is_never_emitted_even_if_header_claims_current_policy(self):
        self.policy["record_ids"].add(self.ids[0])
        self.report[0]["rights_held_record_ids"]=[self.ids[0]]
        with self.assertRaises(m.artifact_rights.RightsHoldError):
            m.build(self.report,self.catalog,self.identity,self.policy,"digest","f"*64,"2026-12-14T14:39:37Z")

    def test_stale_catalog_and_invalid_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError,"stale"):
            m.build(self.report,self.catalog,self.identity,self.policy,"wrong","f"*64,"2026-12-14T14:39:37Z")
        with self.assertRaises(ValueError):m.timestamp("not-a-time")

if __name__=="__main__":unittest.main()
