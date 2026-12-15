import csv
import hashlib
import json
import struct
import subprocess
import sys
import zlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("item_coverage",ROOT/"tools/agent/item_coverage.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ItemCoverageTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/".tmp");self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)
    def csv(self,name,fields,rows):
        p=self.path/name
        with p.open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
        return p
    def test_report_counts_and_modded_scope(self):
        registry=self.csv("registry.csv",["item_id"],[{"item_id":"minecraft:apple"},{"item_id":"minecraft:book"},{"item_id":"example:widget"}])
        coverage=self.csv("coverage.csv",["item_id","status","texture_path","review_evidence"],[{"item_id":"minecraft:apple","status":"planned"}])
        result=m.report(registry,coverage,"1.21.1","test fixture")
        self.assertEqual(result["registry_items"],3);self.assertEqual(result["vanilla_registry_items"],2);self.assertEqual(result["other_registry_items"],1)
        self.assertEqual(result["counts"]["planned"],1);self.assertEqual(result["counts_by_scope"]["other"]["missing"],1);self.assertEqual(result["missing_items"],["example:widget","minecraft:book"])
    def test_invalid_evidence_unknown_and_duplicates(self):
        registry=self.csv("registry.csv",["item_id"],[{"item_id":"minecraft:apple"}])
        fields=["item_id","status","texture_path","review_evidence"]
        coverage=self.csv("coverage.csv",fields,[{"item_id":"minecraft:apple","status":"reviewed"}])
        with self.assertRaises(ValueError):m.report(registry,coverage)
        coverage=self.csv("coverage.csv",fields,[{"item_id":"minecraft:missing","status":"planned"}])
        with self.assertRaises(ValueError):m.report(registry,coverage)
        registry=self.csv("registry.csv",["item_id"],[{"item_id":"minecraft:apple"},{"item_id":"minecraft:apple"}])
        with self.assertRaises(ValueError):m.report(registry)
    def test_requires_real_registry_and_local_path(self):
        registry=self.csv("empty.csv",["item_id"],[])
        with self.assertRaises(ValueError):m.report(registry)
        with self.assertRaises(ValueError):m.local("../outside.csv")

class StrictCoverageTests(ItemCoverageTests):
    def png(self,name,raw=None):
        path=self.path/name
        def chunk(kind,data):
            return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
        header=struct.pack('>IIBBBBB',1,1,8,6,0,0,0)
        payload=zlib.compress(b'\x00\xff\x00\x00\xff') if raw is None else raw
        path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',payload)+chunk(b'IEND',b''))
        return path
    def inputs(self,png):
        registry=self.csv('strict-registry.csv',['item_id'],[{'item_id':'minecraft:apple'},{'item_id':'example:widget'}])
        coverage=self.csv('strict-coverage.csv',['item_id','status','texture_path','review_evidence'],[
            {'item_id':'minecraft:apple','status':'reviewed','texture_path':str(png.relative_to(ROOT)),'review_evidence':'review record'},
            {'item_id':'example:widget','status':'reviewed','texture_path':str(png.relative_to(ROOT)),'review_evidence':'review record'}])
        return registry,coverage,hashlib.sha256(registry.read_bytes()).hexdigest()
    def test_strict_checks_integrity_warns_on_shared_bytes_and_never_claims_completion(self):
        registry,coverage,sha=self.inputs(self.png('valid.png'))
        r=m.strict_report(registry,coverage,'1.21.1','https://example.com/registry',sha)
        self.assertTrue(r['strict']['validation_pass']); self.assertTrue(r['strict']['all_supplied_items_marked_reviewed']); self.assertTrue(r['strict']['reviewed_coverage_complete'])
        self.assertFalse(r['strict']['complete_registry_or_visual_acceptance_proven'])
        self.assertEqual(r['strict']['warnings'][0]['type'],'identical_png_bytes_reused')
        self.assertEqual(r['strict']['registry_sha256'],sha)
    def test_missing_or_wrong_provenance_version_and_digest_block_strict(self):
        registry,coverage,sha=self.inputs(self.png('valid.png'))
        r=m.strict_report(registry,coverage,'1.20.1','unknown','0'*64)
        self.assertFalse(r['strict']['validation_pass']); kinds={x['type'] for x in r['strict']['issues']}
        self.assertIn('registry_version_mismatch_or_missing',kinds); self.assertIn('registry_provenance_missing_or_invalid',kinds); self.assertIn('registry_sha256_mismatch',kinds)
        r=m.strict_report(registry,coverage,None,None,None)
        self.assertIn('registry_expected_sha256_missing_or_invalid',{x['type'] for x in r['strict']['issues']})
    def test_invalid_png_crc_and_decompression_are_rejected(self):
        invalid=self.png('invalid.png',b'not-a-zlib-stream'); registry,coverage,sha=self.inputs(invalid)
        strict=m.strict_report(registry,coverage,'1.21.1','https://example.com/registry',sha)['strict']
        self.assertFalse(strict['validation_pass']); self.assertFalse(strict['reviewed_coverage_complete'])
        valid=self.png('valid.png'); data=bytearray(valid.read_bytes()); data[29]^=1; valid.write_bytes(data)
        registry,coverage,sha=self.inputs(valid)
        self.assertFalse(m.strict_report(registry,coverage,'1.21.1','https://example.com/registry',sha)['strict']['validation_pass'])
    def test_empty_and_partial_coverage_are_not_complete(self):
        registry,coverage,sha=self.inputs(self.png('valid.png'))
        empty=m.strict_report(registry,None,'1.21.1','https://example.com/registry',sha)
        self.assertTrue(empty['strict']['validation_pass'])
        self.assertFalse(empty['strict']['reviewed_coverage_complete'])
        self.assertFalse(empty['strict']['complete_registry_or_visual_acceptance_proven'])
        partial=self.csv('partial.csv',['item_id','status','texture_path','review_evidence'],[
            {'item_id':'minecraft:apple','status':'reviewed','texture_path':str((self.path/'valid.png').relative_to(ROOT)),'review_evidence':'review record'}])
        r=m.strict_report(registry,partial,'1.21.1','https://example.com/registry',sha)
        self.assertTrue(r['strict']['validation_pass'])
        self.assertFalse(r['strict']['reviewed_coverage_complete'])
        self.assertEqual(r['missing_items'],['example:widget'])
        self.assertIn('not independently authenticated',r['strict']['reviewed_coverage_basis'])

    def test_registry_hash_and_counts_come_from_same_snapshot(self):
        registry,coverage,sha=self.inputs(self.png('valid.png'))
        original=m.report
        def mutate_after_snapshot(*args,**kwargs):
            registry.write_text('item_id\nminecraft:changed\n',encoding='utf-8')
            return original(*args,**kwargs)
        with mock.patch.object(m,'report',side_effect=mutate_after_snapshot):
            result=m.strict_report(registry,coverage,'1.21.1','https://example.com/registry',sha)
        self.assertTrue(result['strict']['validation_pass'])
        self.assertEqual(result['strict']['registry_sha256'],sha)
        self.assertEqual(result['registry_items'],2)
        self.assertNotEqual(hashlib.sha256(registry.read_bytes()).hexdigest(),sha)

    def test_strict_cli_uses_failure_exit_code_for_missing_evidence(self):
        registry,coverage,sha=self.inputs(self.png('valid.png'))
        base=[sys.executable,str(ROOT/'tools/agent/item_coverage.py'),str(registry),'--coverage',str(coverage),'--strict']
        incomplete=subprocess.run(base,cwd=ROOT,capture_output=True,text=True,timeout=10)
        self.assertEqual(incomplete.returncode,2)
        valid=subprocess.run(base+['--registry-version','1.21.1','--provenance','https://example.com/registry','--registry-sha256',sha],cwd=ROOT,capture_output=True,text=True,timeout=10)
        self.assertEqual(valid.returncode,0,valid.stderr)
        self.assertFalse(json.loads(valid.stdout)['strict']['complete_registry_or_visual_acceptance_proven'])

    def test_default_mode_remains_compatible_with_existing_file_check(self):
        fake=self.path/'fake.png'; fake.write_bytes(b'not png'); registry,coverage,sha=self.inputs(fake)
        self.assertEqual(m.report(registry,coverage,'1.21.1','test')['counts']['reviewed'],2)
        self.assertFalse(m.strict_report(registry,coverage,'1.21.1','https://example.com/registry',sha)['strict']['validation_pass'])

if __name__=="__main__":unittest.main()
