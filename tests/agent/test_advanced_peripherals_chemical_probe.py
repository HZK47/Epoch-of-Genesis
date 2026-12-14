import importlib.util, io, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ap_probe', ROOT / 'tools/agent/advanced_peripherals_chemical_probe.py')
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
SAMPLE = '''  public static long moveChemical(mekanism.api.chemical.IChemicalHandler, mekanism.api.chemical.IChemicalHandler, de.srendi.advancedperipherals.common.util.inventory.ChemicalFilter);
    Code:
       1: getstatic #1 // Field mekanism/api/Action.SIMULATE:Lmekanism/api/Action;
       2: invokeinterface #2 // InterfaceMethod mekanism/api/chemical/IChemicalHandler.extractChemical:(I)V
       3: invokeinterface #3 // InterfaceMethod de/srendi/advancedperipherals/common/util/inventory/ChemicalUtil$ChemicalInserter.insertChemical:(I)V
       4: getstatic #4 // Field mekanism/api/Action.EXECUTE:Lmekanism/api/Action;
       5: invokeinterface #5 // InterfaceMethod mekanism/api/chemical/IChemicalHandler.extractChemical:(I)V
  private static void another();
'''

def archive(a=b'lang', b=b'lang', extra=()):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr(p.LANG[0], a); z.writestr(p.LANG[1], b); z.writestr(p.CLASS, b'class')
        for name, data in extra: z.writestr(name, data)
    out.seek(0); return out

class ProbeTests(unittest.TestCase):
    def test_expected_operation_order_and_wrong_order(self):
        self.assertTrue(all(p.method_flags(SAMPLE).values()))
        for bad in ('', SAMPLE.replace('Action.SIMULATE', 'Action.EXECUTE'), SAMPLE.replace('ChemicalInserter.insertChemical', 'ChemicalInserter.other')):
            with self.subTest(bad=bad), self.assertRaises(ValueError): p.method_flags(bad)

    def test_identical_named_language_pair_can_be_checked_without_extraction(self):
        with zipfile.ZipFile(archive()) as z:
            data, digest = p.checked_class(z)
        self.assertEqual(data, b'class'); self.assertEqual(len(digest), 64)

    def test_different_or_additional_case_collisions_and_unsafe_paths_rejected(self):
        for stream in (archive(a=b'a', b=b'b'), archive(extra=[('assets/other/A', b'x'), ('assets/other/a', b'x')]), archive(extra=[('../escape', b'x')])):
            with self.subTest(), zipfile.ZipFile(stream) as z, self.assertRaises(ValueError): p.checked_class(z)

    def test_hash_mismatch_stops_before_javap(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / '.tmp') as d:
            jar = Path(d) / 'bad.jar'; jar.write_bytes(b'not a JAR')
            with patch.object(p.artifact_rights, 'assert_allowed'), patch.object(p.subprocess, 'run', side_effect=AssertionError('javap ran')):
                with self.assertRaisesRegex(ValueError, 'SHA-256'): p.inspect(jar, '0' * 64, javap='javap')

if __name__ == '__main__': unittest.main()
