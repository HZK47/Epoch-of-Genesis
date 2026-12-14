"""Inspect exact FTB Quests team progress/cooldown bytecode without executing it."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

RECORD = "manifest:000096"
SHA = "e2e87e3ff029c09412f5e6484eff96a14c9ad6e026bc8872dff2a9fbef11ec9f"
JAR = ROOT / ".cache/mod-research/artifacts/manifest-000096-ftb-quests-neoforge-2101.1.33.jar"
OUTPUT = ROOT / "docs/research/ftb-team-cooldown-evidence.json"
CLASSES = ("dev.ftb.mods.ftbquests.quest.TeamData", "dev.ftb.mods.ftbquests.quest.ServerQuestFile")


def method(text, name):
    pattern = r"(?m)^  (?:public|private|protected).* " + re.escape(name) + r"\(.*;\s*$"
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    start = matches[0].end()
    end = re.search(r"(?m)^  (?:public|private|protected|static)\b|^}\s*$", text[start:])
    return text[start:start + end.start()] if end else text[start:]


def require_all(text, tokens):
    for token in tokens:
        if token not in text:
            raise ValueError("Missing bytecode token: " + token)


def verify_disassembly(team, server):
    lookup = method(team, "getMilliSecondsUntilRepeatable")
    require_all(lookup, ("Quest.canBeRepeated:", "Quest.getRepeatCooldown:", "Field questRepeatableTime:", "Quest.getId:", "Long2LongMap.getOrDefault:"))
    mark = method(team, "markRewardAsClaimed")
    require_all(mark, ("Field claimedRewards:", "Quest.resetProgressIfRepeatable:", "Quest.getRepeatCooldown:", "Field questRepeatableTime:", "Long2LongMap.put:"))
    for name in ("mergeData", "copyData"):
        data = method(team, name)
        require_all(data, ("Field taskProgress:", "Field claimedRewards:", "Field started:", "Field completed:", "Field perPlayerData:"))
        if "Field questRepeatableTime:" in data:
            raise ValueError(name + " now references the cooldown map")
    created = method(server, "teamCreated")
    require_all(created, ("TeamCreatedEvent.getTeam:", "PartyTeam", "getPlayerTeamForPlayerID:", "Optional.ifPresent:"))
    require_all(method(server, "lambda$teamCreated$7"), ("getOrCreateTeamData:", "TeamData.copyData:"))
    changed = method(server, "lambda$playerChangedTeam$9")
    require_all(changed, ("Team.isPlayerTeam:", "Team.isPartyTeam:", "TeamData.mergeData:", "TeamData.mergeClaimedRewards:"))
    return {"cooldown_queried_from_team_map": True, "reward_claim_can_write_team_cooldown": True, "copy_and_merge_do_not_reference_cooldown_map": True, "party_event_and_named_callbacks_present": True}


def inspect(jar=JAR, expected=SHA, javap=None):
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": expected}, artifact_rights.load_current_policy())
    jar = jar_audit.local_path(jar)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate SHA-256 mismatch")
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            jar_audit.validate_entries(z.infolist())
            hashes = {}
            for cls in CLASSES:
                info = z.getinfo(cls.replace(".", "/") + ".class")
                hashes[cls] = hashlib.sha256(jar_audit.read_limited(z, info, jar_audit.MAX_CLASS)).hexdigest()
    exe = javap or shutil.which("javap")
    if not exe:
        raise ValueError("javap unavailable; activate project toolchain")
    outputs = []
    for cls in CLASSES:
        try:
            result = subprocess.run([str(exe), "-c", "-p", "-classpath", str(jar), cls], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if result.returncode or len(result.stdout) > 2 * 1024 * 1024:
            raise ValueError("javap failed or exceeded output limit")
        outputs.append(result.stdout)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate changed during inspection")
    return {"schema": "eog-ftb-team-cooldown/v1", "record_id": RECORD, "version": "2101.1.33", "artifact_sha256": expected, "class_sha256": hashes, "flags": verify_disassembly(*outputs), "limits": ["Exact unselected candidate and static bytecode only; no mod, loader or game code executed.", "A method not directly referencing a field does not exclude indirect changes elsewhere; callback names do not alone prove invocation or player-visible behavior.", "Team-event ordering, persistence, reward settings, version compatibility and runtime behavior remain unverified."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = p.parse_args()
    try:
        result = inspect()
        if args.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Saved evidence differs")
        print("PASS: exact FTB team cooldown static evidence")
        return 0
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
