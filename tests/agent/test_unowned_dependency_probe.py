import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import unowned_dependency_probe as m

class UnownedTableTests(unittest.TestCase):
    def test_confirmed_owner_mismatch(self):
        meta = {"mods":[{"modId":"actual"}], "dependencies":{"other":[{"modId":"dep"}]}}
        self.assertEqual(["actual"], m.verify_table(meta, "other", 1))
    def test_declared_owner_cannot_be_called_unowned(self):
        meta = {"mods":[{"modId":"actual"}], "dependencies":{"actual":[{"modId":"dep"}]}}
        with self.assertRaisesRegex(ValueError,"ownership"):
            m.verify_table(meta, "actual", 1)
    def test_missing_ids_and_changed_dependency_count_fail_closed(self):
        with self.assertRaisesRegex(ValueError,"no declared"):
            m.verify_table({"mods":[], "dependencies":{"other":[]}}, "other", 0)
        with self.assertRaisesRegex(ValueError,"count"):
            m.verify_table({"mods":[{"modId":"actual"}], "dependencies":{"other":[]}}, "other", 1)

if __name__ == "__main__":
    unittest.main()
