#!/usr/bin/env python3
"""Small, explicit Claude context indicator and task-boundary handoff.

The status line is observational; it never terminates, resets or resumes Claude.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

PROJECT = Path(__file__).resolve().parents[2]
MAX_INPUT = 65536
SECRET = re.compile(r"(?i)(?:\b(?:sk|nvapi|ghp|github_pat)-[a-z0-9_-]{12,}|\b(?:github_pat_|gh[pousr]_)[a-z0-9_.-]{12,}|\b(?:api[_-]?key|password|secret|token)\s*[:=]\s*\S+|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
FIELDS = ("objective", "owner_constraints", "git_state", "impact_map", "verification_targets", "verified_results", "unresolved", "next_actions", "active_workers")

def parse_stdin(stream):
    data = stream.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError("input_too_large")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("invalid_input")
    return value

def telemetry(value):
    window = value.get("context_window")
    if not isinstance(window, dict):
        return {"state": "unknown"}
    size = window.get("context_window_size")
    used = window.get("total_input_tokens")
    output = window.get("total_output_tokens")
    if any(type(x) is not int for x in (size, used, output)) or size <= 0 or used < 0 or output < 0 or used + output == 0:
        return {"state": "unknown"}
    threshold = min(800000, size * 4 // 5)
    estimate = used + output
    return {"state": "checkpoint_due" if estimate >= threshold else "below_threshold", "window": size, "estimated_tokens": estimate, "threshold": threshold}

def handoff(value, project=PROJECT):
    if value.get("safe_task_boundary") is not True or value.get("in_flight_or_pending") is not False:
        raise ValueError("unsafe_boundary")
    if set(value) != set(FIELDS) | {"safe_task_boundary", "in_flight_or_pending"}:
        raise ValueError("invalid_fields")
    payload = {}
    for name in FIELDS:
        item = value[name]
        if not isinstance(item, str) or not item.strip() or len(item) > 2000 or SECRET.search(item):
            raise ValueError("invalid_or_sensitive_field")
        payload[name] = item.strip()
    target_dir = project / ".cache" / "agent" / "context-handoffs"
    # Refuse symlinked ancestors; keep the handoff project-local.
    for p in (project / ".cache", project / ".cache" / "agent", target_dir):
        if p.exists() and (p.is_symlink() or getattr(os.lstat(p), "st_file_attributes", 0) & 0x400):
            raise ValueError("symlinked_destination")
        p.mkdir(exist_ok=True)
    record = {"schema": "eog-context-handoff/v1", "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "boundary_asserted_by_caller": True, **payload}
    name = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex + ".json"
    target = target_dir / name
    fd, temporary = tempfile.mkstemp(prefix=".handoff-", dir=target_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            json.dump(record, out, indent=2, ensure_ascii=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("statusline", "handoff"))
    args = parser.parse_args(argv)
    try:
        value = parse_stdin(sys.stdin)
        if args.action == "statusline":
            result = telemetry(value)
            if result["state"] == "unknown":
                print("EoG context: unknown")
            else:
                print("EoG context: {estimated_tokens}/{window} | handoff at {threshold} | {state}".format(**result))
        else:
            target = handoff(value)
            print("Handoff saved: " + str(target.relative_to(PROJECT)))
            print("At a safe boundary, start a fresh Claude Code session in C:\\EoG without --resume, --continue or --fork-session and read this handoff. In an interactive session, /clear is a user-controlled alternative. Compaction is not a reset.")
    except (ValueError, OSError, json.JSONDecodeError):
        if args.action == "statusline":
            print("EoG context: unknown")
        else:
            print("Handoff rejected; check schema, safety assertion and sensitive content.", file=sys.stderr)
            return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
