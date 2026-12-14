"""Rights, provenance, cache-boundary and hash checks for coverage reporting."""
import hashlib,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_cache_coverage as m

class CoverageTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".tmp")
        self.base=Path(self.temp.name);self.cache=self.base/".cache/mod-research/artifacts";self.cache.mkdir(parents=True)
        self.paths=[self.base/("policy%d.json"%i) for i in range(3)]
        for path in self.paths:path.write_text("{}",encoding="utf-8")
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.records=[];self.catalog=[];self.backlog=[]

    def tearDown(self):self.temp.cleanup()

    def add(self,rid,link=True,wrong_hash=False,sha512=None):
        actual_path=self.cache/"temp.jar"
        with zipfile.ZipFile(actual_path,"w") as z:z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\n")
        data=actual_path.read_bytes();digest=("a"*64 if wrong_hash else hashlib.sha256(data).hexdigest())
        stem=rid.replace(":","-")+"--"+digest
        jar=self.cache/(stem+".jar");actual_path.replace(jar)
        source="https://example.org/"+rid.replace(":","-")+".jar"
        record={"record_id":rid,"name":"Fixture "+rid,"research_list":rid.split(":")[0],"findings":[]}
        if link:record["findings"].append({"source_url":source,"summary":"SHA-256 "+digest})
        self.records.append(record)
        receipt={"record_id":rid,"name":record["name"],"sha256":digest,"source_url":source,
                 "path":jar.relative_to(self.base).as_posix(),"size_bytes":len(data)}
        if sha512 is not None:receipt["sha512"]=sha512
        (self.cache/(stem+".json")).write_text(json.dumps(receipt),encoding="utf-8")
        return digest

    def build(self):
        return m.build(self.base,self.policy,self.records,self.catalog,self.backlog,{},self.paths)

    def test_source_linked_hash_verified_and_uncatalogued_is_counted(self):
        digest=self.add("manifest:000001",sha512=None)
        rows=self.build();summary=rows[0]
        self.assertEqual(1,summary["verified_record_count"])
        self.assertEqual(1,summary["verified_uncatalogued_candidates"])
        self.assertEqual(digest,rows[1]["candidates"][0]["sha256"])
        self.assertEqual("local_sha256_only",rows[1]["candidates"][0]["checksum_validation"])
        self.assertTrue(summary["scan_incomplete"])

    def test_no_source_link_never_becomes_verified(self):
        self.add("excluded:000001",link=False)
        rows=self.build()
        self.assertEqual(0,rows[0]["verified_record_count"])
        self.assertEqual(1,rows[0]["receipt_issues"]["receipt_source_not_linked"])
        self.assertEqual(0,rows[0]["budget_used"]["archive_bytes_hashed"])

    def test_held_ids_and_same_hash_alias_are_not_opened(self):
        held="excluded:000002";alias="excluded:000003";digest="b"*64
        self.records=[{"record_id":held,"name":"Held","research_list":"excluded","findings":[]},{"record_id":alias,"name":"Alias","research_list":"excluded","findings":[]}]
        self.policy["record_ids"].add(held);self.policy["sha256"].add(digest)
        for rid in (held,alias):
            stem=rid.replace(":","-")+"--"+digest
            (self.cache/(stem+".json")).write_text("not JSON",encoding="utf-8")
            (self.cache/(stem+".jar")).write_bytes(b"not a jar")
        rows=self.build()
        self.assertEqual(0,rows[0]["verified_record_count"])
        self.assertEqual(2,rows[0]["receipt_issues"]["held_canonical_json"])
        self.assertNotIn("receipt_unreadable",rows[0]["receipt_issues"])
        self.assertEqual("rights_held",rows[1]["status"])
        self.assertEqual("rights_held_alias",rows[2]["status"])
        self.assertEqual([alias],rows[0]["held_alias_record_ids"])
        self.assertEqual(0,rows[0]["budget_used"]["archive_bytes_hashed"])

    def test_non_jar_receipt_is_reported_without_opening_zip(self):
        rid="manifest:000001";digest="c"*64
        self.records=[{"record_id":rid,"name":"Expected","research_list":"manifest","findings":[]}]
        stem=rid.replace(":","-")+"--"+digest
        receipt={"record_id":rid,"sha256":digest,"path":".cache/mod-research/artifacts/"+stem+".zip"}
        (self.cache/(stem+".json")).write_text(json.dumps(receipt),encoding="utf-8")
        rows=self.build()
        self.assertEqual(1,rows[0]["receipt_issues"]["non_jar_receipt"])
        self.assertEqual(0,rows[0]["budget_used"]["archive_bytes_hashed"])
        receipt.pop("path")
        receipt["filename"]="official-datapack.zip"
        (self.cache/(stem+".json")).write_text(json.dumps(receipt),encoding="utf-8")
        self.assertEqual(1,self.build()[0]["receipt_issues"]["non_jar_receipt"])

    def test_wrong_sha256_and_sha512_are_explicit(self):
        self.add("manifest:000001",wrong_hash=True)
        self.add("manifest:000002",sha512="0"*128)
        rows=self.build()
        self.assertEqual(0,rows[0]["verified_record_count"])
        self.assertEqual(1,rows[0]["receipt_issues"]["jar_sha256_mismatch"])
        self.assertEqual(1,rows[0]["receipt_issues"]["jar_sha512_mismatch"])
        self.assertGreater(rows[0]["budget_used"]["archive_bytes_hashed"],0)

    def test_source_linked_noncanonical_catalog_path_is_verified(self):
        rid="manifest:000096";jar=self.cache/"manifest-000096-special-release.jar"
        with zipfile.ZipFile(jar,"w") as z:z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\\n")
        digest=hashlib.sha256(jar.read_bytes()).hexdigest();source="https://example.org/release.jar"
        self.records=[{"record_id":rid,"name":"Special","research_list":"manifest","findings":[{"source_url":source,"summary":"SHA-256 "+digest}]}]
        self.catalog=[{"record_id":rid,"sha256":digest,"path":jar.relative_to(self.base).as_posix(),"size_bytes":jar.stat().st_size,"source_url":source}]
        rows=self.build()
        self.assertEqual(1,rows[0]["verified_record_count"])
        self.assertTrue(rows[1]["candidates"][0]["cataloged"])
        self.assertEqual("catalog_or_backlog",rows[1]["candidates"][0]["evidence_kind"])

    def test_direct_path_requires_source_link_before_opening_and_rejects_traversal(self):
        rid="manifest:000096";digest="a"*64;source="https://example.org/release.jar"
        self.records=[{"record_id":rid,"name":"Special","research_list":"manifest","findings":[]}]
        row={"record_id":rid,"sha256":digest,"path":"../outside.jar","source_url":source}
        self.catalog=[row]
        rows=self.build()
        self.assertEqual(1,rows[0]["receipt_issues"]["direct_source_not_linked"])
        self.assertEqual(0,rows[0]["budget_used"]["archive_bytes_hashed"])
        self.records[0]["findings"]=[{"source_url":source,"summary":"SHA-256 "+digest}]
        rows=self.build()
        self.assertEqual(1,rows[0]["receipt_issues"]["direct_path_invalid"])

    def test_direct_held_candidate_rejected_before_path_access(self):
        row={"record_id":"manifest:000096","sha256":"a"*64,"path":"../forbidden.jar","source_url":"https://example.org/x"}
        self.policy["record_ids"].add(row["record_id"])
        with self.assertRaises(m.artifact_rights.RightsHoldError):
            m.verify_direct(self.base,self.cache,row,{"findings":[]},self.policy,{"archive_bytes_hashed":0})

    def test_oversized_input_rejected_before_read(self):
        source=self.base/"oversized.jsonl";source.write_text("1234",encoding="utf-8")
        with patch.object(Path,"read_bytes",side_effect=AssertionError("unexpected read")) as reader:
            with self.assertRaisesRegex(ValueError,"input file exceeds size"):
                m.read_jsonl(source,limit=3)
            reader.assert_not_called()

    def test_budget_fails_closed(self):
        self.add("manifest:000001")
        with patch.object(m,"MAX_TOTAL",1):
            with self.assertRaisesRegex(m.BudgetExceeded,"byte budget"):self.build()

    def test_cache_entry_limit_fails_before_archive_read(self):
        self.add("manifest:000001")
        with patch.object(m,"MAX_FILES",1):
            with self.assertRaisesRegex(m.BudgetExceeded,"entry count"):self.build()

    def test_policy_input_change_aborts_scan(self):
        self.add("manifest:000001")
        with patch.object(m,"fingerprint",side_effect=[(1,),(2,)]):
            with self.assertRaisesRegex(ValueError,"rights inputs changed"):self.build()

if __name__=="__main__":unittest.main()
