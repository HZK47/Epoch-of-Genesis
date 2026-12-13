"""Static syntax checks, including negative fixtures under the project root."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('eog_format_validator', ROOT / 'tools/validation/validate.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class FormatValidation(unittest.TestCase):
    def setUp(self):
        directory = ROOT / '.tmp'
        directory.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='format-validation-', dir=directory)
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check_example(self, name, content, passes):
        path = self.root / name
        path.write_text(content, encoding='utf-8')
        kind, error = validator.validate(path)
        self.assertEqual(not bool(error), passes, f'{kind}: {error}')

    def test_json(self):
        self.check_example('valid.json', '{"a": [1, true, null]}', True)
        self.check_example('bad.json', '{"a": 1, "a": 2}', False)
        self.check_example('bad_number.json', '{"a": NaN}', False)
        self.check_example('pack.mcmeta', '{"pack": {"pack_format": 34}}', True)

    def test_toml(self):
        self.check_example('valid.toml', '[pack]\nname = "fixture"\n', True)
        self.check_example('bad.toml', 'name = [\n', False)

    def test_snbt(self):
        self.check_example('valid.snbt', '{foo: [hello, world], bar: [I; 1, 2, 3]}', True)
        self.check_example('bad.snbt', '{foo: [1, }', False)

    def test_javascript(self):
        self.assertIsNotNone(shutil.which('node'), 'Node is required for this check')
        self.check_example('valid.js', 'const valid = () => 42;\n', True)
        self.check_example('bad.js', 'const = ;\n', False)

    def test_project_containment(self):
        with self.assertRaises(ValueError):
            validator.files([str(self.root / 'missing.json')])
        with self.assertRaises(ValueError):
            validator.files([str(ROOT.parent)])


if __name__ == '__main__':
    unittest.main()
