"""Evaluate formerly unknown baseline ranges with the pinned Maven library."""
import argparse, base64, collections, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "docs/research/artifact-catalog.jsonl"
BASELINE = ROOT / "docs/research/artifact-baseline-compatibility.jsonl"
OUTPUT = ROOT / "docs/research/artifact-maven-baseline.jsonl"
SOURCE = ROOT / "tools/agent/MavenRangeProbe.java"
JARS = {
    "maven-artifact-3.8.5.jar": "91172bc294d6eab02fc9f45f4ea01fd0e418962d128cf489abea7b6957d988ee",
    "commons-lang3-3.14.0.jar": "7b96bf3ee68949abb5bc465559ac270e0551596fa34523fddf890ec418dde13c",
}
SCOPE = "Maven 3.8.5 containsVersion evaluation of previously unknown exact candidate metadata against the pinned baseline and FML fallback; not proof of selection, startup, side applicability or functional compatibility."

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def source_digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

def find_jars(root=ROOT):
    paths = []
    for name, expected in JARS.items():
        found = [p for p in (root / ".tools/gradle/caches/modules-2/files-2.1").rglob(name) if p.is_file() and not p.is_symlink() and digest(p) == expected]
        if len(found) != 1:
            raise ValueError("missing or ambiguous pinned Maven dependency: " + name)
        paths.append(found[0])
    return paths

def candidates(rows, catalog, policy):
    owners = {(r["record_id"], r["sha256"]): set(r.get("mod_ids", [])) for r in catalog}
    result, skipped = [], collections.Counter()
    for row in rows:
        if row.get("status") != "range_unknown":
            continue
        rid, sha = row.get("source_record_id"), row.get("source_sha256")
        if artifact_rights.is_held({"record_id": rid, "sha256": sha}, policy):
            skipped["rights_hold"] += 1
            continue
        if row.get("source_metadata") != "META-INF/neoforge.mods.toml":
            skipped["non_neoforge_metadata"] += 1
            continue
        if row.get("declaring_mod_id") not in owners.get((rid, sha), set()):
            skipped["undeclared_or_unknown_owner"] += 1
            continue
        spec = row.get("declared_range")
        values = [spec, row.get("baseline_version"), row.get("loader_fallback_version")]
        if not all(isinstance(v, str) and 0 < len(v) <= 256 and "\n" not in v and "\r" not in v for v in values):
            skipped["unsupported_input"] += 1
            continue
        result.append(row)
    return result, skipped

def run_maven(rows, jars, root=ROOT):
    def enc(s):
        return base64.b64encode(s.encode("utf8")).decode("ascii")
    data = "".join("\t".join(enc(row[k]) for k in ("declared_range", "baseline_version", "loader_fallback_version")) + "\n" for row in rows)
    java = shutil.which("java")
    if not java:
        raise ValueError("Java is not available")
    env = dict(os.environ)
    env["TEMP"] = env["TMP"] = str(root / ".tmp")
    command = [java, "-Djava.io.tmpdir=" + str(root / ".tmp"), "--class-path", os.pathsep.join(map(str, jars)), str(root / "tools/agent/MavenRangeProbe.java")]
    result = subprocess.run(command, input=data, capture_output=True, text=True, encoding="utf8", cwd=root, env=env, timeout=90)
    if result.returncode:
        raise ValueError("Maven helper failed: " + result.stderr[-1000:])
    lines = result.stdout.splitlines()
    if len(lines) != len(rows):
        raise ValueError("Maven helper output count mismatch")
    return [line.split("\t") for line in lines]

def generate():
    catalog = [json.loads(x) for x in CATALOG.read_text(encoding="utf8").splitlines()]
    policy = artifact_rights.load_policy_with_backlog(catalog)
    baseline = [json.loads(x) for x in BASELINE.read_text(encoding="utf8").splitlines()]
    rows, skipped = candidates(baseline, catalog, policy)
    values = run_maven(rows, find_jars())
    output = []
    for row, result in zip(rows, values):
        if len(result) == 2 and result[0] == "error":
            outcome = {"status": "parse_error", "error": result[1]}
        elif len(result) == 4 and result[0] == "ok" and all(x in ("true", "false") for x in result[1:]):
            unrestricted, direct, fallback = (x == "true" for x in result[1:])
            outcome = {"status": "unrestricted" if unrestricted else "bounded", "direct_contains": direct, "fallback_contains": fallback}
        else:
            raise ValueError("invalid Maven helper result")
        output.append({k: row.get(k) for k in ("source_record_id", "source_sha256", "source_url", "declaring_mod_id", "dependency_mod_id", "dependency_type", "declared_range", "declared_side", "baseline_version", "loader_fallback_version")} | outcome)
    counts = collections.Counter(r["status"] for r in output)
    header = {"type": "coverage", "schema": "eog-maven-baseline/v1", "source_baseline_sha256_lf": source_digest(BASELINE), "catalog_sha256_lf": source_digest(CATALOG), "policy_sha256_lf": source_digest(artifact_rights.POLICY_PATH), "java_source_sha256_lf": source_digest(SOURCE), "library_sha256": JARS, "evaluated": len(output), "counts": dict(sorted(counts.items())), "skipped": dict(sorted(skipped.items())), "scope": SCOPE}
    return "".join(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for x in [header] + output)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["write", "check"])
    args = parser.parse_args()
    content = generate()
    if args.action == "write":
        OUTPUT.write_text(content, encoding="utf8", newline="\n")
        print("Wrote Maven baseline report")
    elif not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf8") != content:
        raise ValueError("Maven baseline report differs")
    else:
        print("Maven baseline report matches")
if __name__ == "__main__":
    main()
