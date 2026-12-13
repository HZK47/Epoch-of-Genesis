import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest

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

if __name__=="__main__":unittest.main()
