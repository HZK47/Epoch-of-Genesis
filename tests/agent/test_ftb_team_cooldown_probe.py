"""Check the FTB static evidence parser and artifact access guards."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ftb_team_cooldown_probe", ROOT / "tools/agent/ftb_team_cooldown_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

TEAM = """  public long getMilliSecondsUntilRepeatable(Quest);
    Quest.canBeRepeated: Quest.getRepeatCooldown: Field questRepeatableTime: Quest.getId: Long2LongMap.getOrDefault:
  public boolean markRewardAsClaimed(Reward);
    Field claimedRewards: Quest.resetProgressIfRepeatable: Quest.getRepeatCooldown: Field questRepeatableTime: Long2LongMap.put:
  public void mergeData(TeamData);
    Field taskProgress: Field claimedRewards: Field started: Field completed: Field perPlayerData:
  public void copyData(TeamData);
    Field taskProgress: Field claimedRewards: Field started: Field completed: Field perPlayerData:
}
"""
SERVER = """  public void teamCreated(Event);
    TeamCreatedEvent.getTeam: PartyTeam getPlayerTeamForPlayerID: Optional.ifPresent:
  private void lambda$teamCreated$7(TeamData, Team);
    getOrCreateTeamData: TeamData.copyData:
  private void lambda$playerChangedTeam$9(Event, Team);
    Team.isPlayerTeam: Team.isPartyTeam: TeamData.mergeData: TeamData.mergeClaimedRewards:
}
"""


class FtbTeamCooldownProbeTests(unittest.TestCase):
    def test_expected_candidate_patterns_are_recognized(self):
        self.assertTrue(all(probe.verify_disassembly(TEAM, SERVER).values()))

    def test_changed_copy_or_event_patterns_are_rejected(self):
        cases = ((TEAM.replace("Field perPlayerData:", "Field questRepeatableTime: Field perPlayerData:", 1), SERVER), (TEAM.replace("Quest.getRepeatCooldown:", "Other:", 1), SERVER), (TEAM, SERVER.replace("TeamData.mergeData:", "Other:")))
        for team, server in cases:
            with self.subTest(team=team[-80:], server=server[-80:]):
                with self.assertRaises(ValueError):
                    probe.verify_disassembly(team, server)

    def test_rights_hold_blocks_before_file_access(self):
        policy = {"record_ids": frozenset({probe.RECORD}), "sha256": frozenset()}
        with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT / ".tmp/nonexistent-ftb.jar", javap="javap")

    def test_wrong_hash_blocks_disassembly(self):
        policy = {"record_ids": frozenset(), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as directory:
            path = Path(directory) / "fixture.jar"
            path.write_bytes(b"not the expected candidate")
            with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(path, "0" * 64, javap="javap")


if __name__ == "__main__":
    unittest.main()
