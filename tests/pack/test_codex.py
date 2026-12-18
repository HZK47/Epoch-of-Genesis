"""QST-002: the generated Codex pages match the committed files."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('eog_gen_codex', ROOT / 'tools/pack/gen_codex.py')
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


class CodexTest(unittest.TestCase):
    def test_one_entry_per_custom_content_row_in_a_known_category(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(141, gen.generate(out))
            known = {'cdg:' + key for key, _, _, _ in gen.CATEGORIES}
            for path in (out / 'en_us' / 'entries').glob('*.json'):
                entry = json.loads(path.read_text(encoding='utf-8'))
                self.assertIn(entry['category'], known, path.name)
                self.assertTrue(entry['pages'], path.name)
                committed = gen.BOOK / 'en_us' / 'entries' / path.name
                self.assertEqual(committed.read_bytes(), path.read_bytes(), path.name)


if __name__ == '__main__':
    unittest.main()
