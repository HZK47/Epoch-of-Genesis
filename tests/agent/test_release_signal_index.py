import hashlib, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import release_signal_index as m

class ReleaseSignalTests(unittest.TestCase):
    def row(self,rid="manifest:000001",sha="a"*64):
        return {"record_id":rid,"sha256":sha,"path":".cache/mod-research/artifacts/x.jar",
                "source_url":"https://api.modrinth.com/maven/maven/modrinth/Abcd1234/Zyxw9876/x.jar",
                "upstream_checksum_algorithm":"sha512","upstream_checksum":"c"*128}
    def test_selection_skips_held_ids_and_same_hash_aliases(self):
        policy={"record_ids":{"manifest:000002"},"sha256":{"b"*64}}
        selected,held=m.select([self.row(),self.row("manifest:000002"),self.row("manifest:000003","b"*64)],policy)
        self.assertEqual(2,held)
        self.assertEqual(["manifest:000001"],[x["record_id"] for x in selected])
    def test_matching_requires_project_version_and_provider_checksum(self):
        row=m.select([self.row()],{"record_ids":set(),"sha256":set()})[0][0]
        version={"id":"Zyxw9876","project_id":"Abcd1234","files":[{"hashes":{"sha512":"c"*128}}]}
        self.assertTrue(m.matches(row,version))
        for key,value in (("id","Wrong000"),("project_id","Wrong000"),("files",[{"hashes":{"sha512":"d"*128}}])):
            bad=dict(version);bad[key]=value
            self.assertFalse(m.matches(row,bad))
    def test_cues_are_lexical_and_return_only_github_issue_links(self):
        found=m.cues("Fix crash with recipes; duplicate data. https://github.com/example/proj/issues/42 https://example.org/issues/17")
        self.assertEqual(1,found["categories"]["crash_or_hang"])
        self.assertIn("loss_or_duplication",found["categories"])
        self.assertEqual(["https://github.com/example/proj/issues/42"],found["issue_urls"])
        self.assertNotIn("Fix crash",json.dumps(found))
    def test_large_or_empty_notes_are_explicit(self):
        self.assertEqual("empty_changelog",m.cues(" ")["status"])
        with patch.object(m,"MAX_NOTES",3):
            out=m.cues("four")
        self.assertEqual("changelog_too_large",out["status"])
        self.assertEqual({},out["categories"])
    def test_build_preserves_artifact_hash_and_reports_exclusions(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            fixture=Path(d); artifacts=fixture/".cache/mod-research/artifacts"; artifacts.mkdir(parents=True)
            content=b"bounded candidate fixture"; (artifacts/"x.jar").write_bytes(content)
            row=self.row(sha=hashlib.sha256(content).hexdigest())
            selected,_=m.select([row],{"record_ids":set(),"sha256":set()})
            cache=fixture/"cache"; cache.mkdir()
            version={"id":"Zyxw9876","project_id":"Abcd1234","version_number":"1", "changelog":"fix crash", "files":[{"hashes":{"sha512":"c"*128}}]}
            (cache/"Zyxw9876.json").write_text(json.dumps({"version":version,"request_url":"https://api.modrinth.com/v2/versions","observed_at":"2026-12-14T00:00:00+00:00"}),encoding="utf-8")
            identity={"record_id":row["record_id"],"name":"Fixture","research_list":"x","source_link":"x","status":"in_progress"}
            with patch.object(m,"ROOT",fixture), patch.object(m,"CACHE",cache):
                report,batch=m.build(selected,0,{row["record_id"]:identity},{"record_ids":set(),"sha256":set()},2)
            self.assertEqual(row["sha256"],report[1]["sha256"])
            self.assertEqual(hashlib.sha256(b"fix crash").hexdigest(),report[1]["changelog_sha256"])
            self.assertEqual(3,report[0]["catalog_manifest_candidates"])
            self.assertEqual(2,report[0]["not_eligible_candidates"])
            self.assertTrue(report[0]["scan_incomplete"])
            self.assertEqual(1,len(batch))

    def test_fetch_caches_and_never_accepts_unrequested_version(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        row=m.select([self.row()],{"record_ids":set(),"sha256":set()})[0][0]
        payload=json.dumps([{"id":"Zyxw9876","project_id":"Abcd1234","files":[{"hashes":{"sha512":"c"*128}}]}]).encode()
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d, patch.object(m,"CACHE",Path(d)):
            with patch.object(m.urllib.request,"urlopen",return_value=io.BytesIO(payload)) as call:
                self.assertEqual(1,m.fetch([row]))
                self.assertEqual(0,m.fetch([row]))
                self.assertEqual(1,call.call_count)
            self.assertEqual("Zyxw9876",json.loads((Path(d)/"Zyxw9876.json").read_text())["version"]["id"])
        bad=json.dumps([{"id":"Wrong000"}]).encode()
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d, patch.object(m,"CACHE",Path(d)):
            with patch.object(m.urllib.request,"urlopen",return_value=io.BytesIO(bad)):
                with self.assertRaisesRegex(ValueError,"unexpected"):m.fetch([row])
            self.assertEqual([],list(Path(d).iterdir()))

if __name__=="__main__":unittest.main()
