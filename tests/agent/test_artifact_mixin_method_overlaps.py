"""Tests for bounded, rights-aware Mixin method-overlap screening."""
import hashlib, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_mixin_method_overlaps as m

class OverlapTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".tmp",prefix="mixin-method-")
        self.root=Path(self.temp.name)
        self.inventory=self.root/"inventory.jsonl"; self.inventory.write_text("{}\n",encoding="utf-8")
        self.rows=[]; self.parts=[]
        for i in (1,2):
            path=self.root/("candidate%d.jar"%i)
            with zipfile.ZipFile(path,"w") as archive:
                archive.writestr("fixture/Mixin%d.class"%i,b"class%d"%i)
            sha=hashlib.sha256(path.read_bytes()).hexdigest()
            rid="manifest:%06d"%i
            self.rows.append({"record_id":rid,"sha256":sha,"path":str(path),"source_url":"https://example.org/x.jar"})
            self.parts.append({"artifact":{"record_id":rid,"sha256":sha},"class":"fixture.Mixin%d"%i,
                               "side":"common","config":"mixins.json","plugin":None})
        self.source=[{"type":"scan_summary","catalog_sha256_lf_canonical":"digest","scan_incomplete":False},
                     {"type":"possible_target_overlap","target_symbol":"net.minecraft.Target","participants":self.parts}]
        self.policy={"record_ids":set(),"sha256":set()}

    def tearDown(self): self.temp.cleanup()

    @staticmethod
    def fake_parser(data):
        return [{"handler":"h","handler_descriptor":"()V","kind":"Inject",
                 "selectors":["targetMethod(I)V"],"at":[{"value":"HEAD"}],"cancellable":True}]

    def build(self,policy):
        with patch.object(m,"INVENTORY",self.inventory), patch.object(m.jar_audit,"local_path",side_effect=lambda p:Path(p)), patch.object(m.mixin_injection_parser,"injections",side_effect=self.fake_parser):
            return m.build(self.rows,self.source,"digest",policy)

    def test_identical_literal_selectors_are_only_possible_overlaps(self):
        rows=self.build(self.policy)
        self.assertEqual(1,rows[0]["possible_method_overlaps"])
        self.assertFalse(rows[0]["scan_incomplete"])
        self.assertEqual("targetMethod(I)V",rows[1]["selector"])
        self.assertEqual(2,len(rows[1]["participants"]))
        self.assertIn("not",rows[0]["scope"].lower())

    def test_rights_hold_prevents_open_and_reports_incomplete(self):
        held=self.rows[1]
        policy={"record_ids":{held["record_id"]},"sha256":set()}
        seen=[]
        def allowed_path(path):
            seen.append(path)
            if path==held["path"]:raise AssertionError("held archive touched")
            return Path(path)
        with patch.object(m,"INVENTORY",self.inventory), patch.object(m.jar_audit,"local_path",side_effect=allowed_path), patch.object(m.mixin_injection_parser,"injections",side_effect=self.fake_parser):
            rows=m.build(self.rows,self.source,"digest",policy)
        self.assertEqual(1,rows[0]["counts"]["rights_held"])
        self.assertTrue(rows[0]["scan_incomplete"])
        self.assertEqual(0,rows[0]["possible_method_overlaps"])
        self.assertNotIn(held["path"],seen)

    def test_global_zip_entry_budget_fails_closed(self):
        with patch.object(m, "MAX_ENTRIES", 1):
            with self.assertRaisesRegex(m.BudgetExceeded, "ZIP entry budget"):
                self.build(self.policy)

    def test_stale_inventory_fails_closed(self):
        with self.assertRaisesRegex(ValueError,"different catalog"):
            m.inputs(self.rows,self.source,"other-digest")

    def test_artifact_hash_mismatch_is_reported(self):
        self.rows[1]["sha256"]="0"*64
        self.parts[1]["artifact"]["sha256"]="0"*64
        rows=self.build(self.policy)
        self.assertEqual(1,rows[0]["counts"]["artifact_errors"])
        self.assertTrue(rows[0]["scan_incomplete"])

if __name__=="__main__":unittest.main()
