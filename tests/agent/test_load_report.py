import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import load_report  # noqa: E402

LOG = """\
[01:54:31] [main/ERROR] [ne.ne.fm.lo.ModSorter/LOADING]: Missing or unsupported mandatory dependencies:
\tMod ID: 'libx', Requested by: 'a', Expected range: '[1.0,)', Actual version: '[MISSING]'
\tMod ID: 'libx', Requested by: 'b', Expected range: '[1.0,)', Actual version: '[MISSING]'
\tMod ID: 'neoforge', Requested by: 'c', Expected range: '[21.1.200,21.1.248]', Actual version: '21.1.268'
[01:54:31] [main/ERROR] [ne.ne.fm.lo.ModSorter/LOADING]: Unsupported installed optional dependencies:
\tMod ID: 'ftbquests', Requested by: 'd', Expected range: '[2101.1.40,)', Actual version: '2101.1.33'
[01:54:31] [main/ERROR] [ne.ne.fm.lo.ModSorter/LOADING]: Incompatibilities between mods:
[01:54:39] [main/FATAL] [ne.ne.fm.ModLoader/CORE]: Error during pre-loading phase: File C:\\x\\Bad_26.2.jar is not a valid mod file
"""


class LoadReportTest(unittest.TestCase):
    def test_groups_dependencies_by_name_and_counts_requesters(self):
        report = load_report.summarise(LOG)
        mandatory = {item["dependency"]: item for item in report["mandatory"]}
        self.assertEqual(set(mandatory), {"libx", "neoforge"})
        self.assertEqual(mandatory["libx"]["needed_by"], 2)
        self.assertEqual(mandatory["neoforge"]["actual"], "21.1.268")
        self.assertEqual(report["mandatory"][0]["dependency"], "libx")  # most requested first

    def test_optional_section_is_separate(self):
        report = load_report.summarise(LOG)
        self.assertEqual([item["dependency"] for item in report["optional"]], ["ftbquests"])

    def test_invalid_mod_files_are_listed(self):
        self.assertEqual(load_report.summarise(LOG)["invalid_files"], ["C:\\x\\Bad_26.2.jar"])

    def test_clean_log_gives_an_empty_report(self):
        report = load_report.summarise("[00:00:01] [main/INFO] started\n")
        self.assertEqual((report["mandatory"], report["optional"], report["invalid_files"]), ([], [], []))


if __name__ == "__main__":
    unittest.main()
