"""QST-001: the generator yields exactly 42 distinct chapters."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('eog_gen_quests', ROOT / 'tools/pack/gen_quest_chapters.py')
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


class QuestChapterTest(unittest.TestCase):
    def test_forty_two_chapters(self):
        items = gen.chapters()
        self.assertEqual(42, len(items))
        self.assertEqual(24, sum(1 for c in items if c[0].startswith('era')))
        self.assertEqual(16, sum(1 for c in items if c[0].startswith('realm_')))
        self.assertEqual(42, len({c[0] for c in items}))
        self.assertEqual(42, len({gen.quest_id('chapter:' + c[0]) for c in items}))

    def test_every_era_lane_chapter_has_a_content_quest_and_an_exit_quest(self):
        rows = gen.era_rows()
        self.assertEqual(8, len(rows))
        total = 0
        for filename, _, _, _ in gen.chapters():
            quests = gen.lane_quests(filename, rows)
            if filename.startswith('era'):
                self.assertEqual(2, len(quests), filename)
                self.assertEqual(quests[0][0], quests[1][6])
            else:
                self.assertEqual([], quests, filename)
            total += len(quests)
        self.assertEqual(48, total)

    def test_every_realm_chapter_has_a_conquest_and_a_survey_quest(self):
        rows = gen.realm_rows()
        self.assertEqual(16, len(rows))
        for filename, _, _, _ in gen.chapters():
            if filename.startswith('realm_'):
                self.assertEqual(2, len(gen.realm_quests(filename, rows)), filename)

    def test_output_is_deterministic_and_matches_the_committed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(42, gen.generate(out))
            for path in sorted((out / 'chapters').glob('*.snbt')):
                committed = gen.OUT / 'chapters' / path.name
                self.assertEqual(committed.read_bytes(), path.read_bytes(), path.name)


if __name__ == '__main__':
    unittest.main()
