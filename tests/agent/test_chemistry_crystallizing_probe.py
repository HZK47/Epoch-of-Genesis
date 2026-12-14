import importlib.util, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('chemistry_probe', ROOT / 'tools/agent/chemistry_crystallizing_probe.py')
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

class ChemistryProbeTests(unittest.TestCase):
    def setUp(self):
        self.recipe = {'type':'mekanism:crystallizing', 'neoforge:conditions':[{'type':'neoforge:mod_loaded','modid':'chemlib'}], 'input':{'amount':1000,'chemical':'mekanismelements:americium'}, 'output':{'id':'chemlib:americium'}}
    def parse(self, value): return p.read_recipe(json.dumps(value).encode('utf-8'))
    def test_records_exact_unit_and_names(self):
        result = self.parse(self.recipe)
        self.assertEqual(('mekanismelements:americium',1000,'chemlib:americium',1), (result['chemical'],result['amount'],result['output'],result['output_count']))
    def test_unconditional_wrong_amount_and_unsafe_ids_are_rejected(self):
        for section, key, value in (('input','amount',999), ('input','chemical','mekanismelements:../x'), ('output','id','chemlib:../x')):
            with self.subTest(section=section,key=key):
                altered = json.loads(json.dumps(self.recipe)); altered[section][key] = value
                with self.assertRaises(ValueError): self.parse(altered)
        altered = json.loads(json.dumps(self.recipe)); altered.pop('neoforge:conditions')
        with self.assertRaises(ValueError): self.parse(altered)
    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaises(ValueError): p.read_recipe(b'{"type":"a","type":"b"}')

if __name__ == '__main__': unittest.main()
