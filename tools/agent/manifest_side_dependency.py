"""Compare candidate dependency sides with the original manifest's side labels."""
from __future__ import annotations
import argparse, collections, csv, hashlib, io, json, sys
from pathlib import Path
import artifact_compat, artifact_rights

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/research/manifest-side-dependency-leads.jsonl"
LABELS = {"Both": frozenset({"CLIENT", "SERVER"}),
          "Client only": frozenset({"CLIENT"}), "Server only": frozenset({"SERVER"})}
SIDES = {"BOTH": frozenset({"CLIENT", "SERVER"}), "CLIENT": frozenset({"CLIENT"}),
         "SERVER": frozenset({"SERVER"})}
SCOPE = ("Original manifest side labels and unselected exact-candidate outer metadata only; "
         "not a final pack, effective side, complete provider set, loader result or runtime test. "
         "Nested providers, other aliases, alternative selections, configuration and exports remain unresolved.")

def digest(raw):
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()

def load_inputs(base):
    policy_path = base / "docs/research/artifact-rights-hold.json"
    artifact_rights.POLICY_PATH = policy_path
    artifact_rights.CATALOG_PATH = base / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = base / "docs/research/artifact-acquisition-backlog.jsonl"
    catalog_raw = artifact_rights.CATALOG_PATH.read_bytes()
    manifest_raw = (base / "docs/spec/csv/mod_manifest.csv").read_bytes()
    catalog = [json.loads(line) for line in catalog_raw.decode("utf-8-sig").splitlines() if line]
    manifest = list(csv.DictReader(io.StringIO(manifest_raw.decode("utf-8-sig"), newline="")))
    if not manifest or not {"Mod", "Side", "Decision", "Link"} <= set(manifest[0]):
        raise ValueError("manifest columns missing")
    policy = artifact_rights.load_policy_with_backlog(catalog)
    return catalog, manifest, policy, {"manifest_sha256_lf":digest(manifest_raw),
            "catalog_sha256_lf":digest(catalog_raw), "policy_sha256_lf":digest(policy_path.read_bytes())}

def calculate(catalog, manifest, policy):
    originals = {f"manifest:{i:06}": row for i, row in enumerate(manifest, 1)}
    candidates, skipped = [], collections.Counter()
    for r in catalog:
        rid = r.get("record_id")
        if rid not in originals:
            continue
        if artifact_rights.is_held(r, policy):
            skipped["rights_held_candidates"] += 1
            continue
        if r.get("name") is not None and r.get("name") != originals[rid]["Mod"]:
            raise ValueError("catalog/manifest identity mismatch: " + rid)
        if originals[rid]["Side"] not in LABELS:
            skipped["unknown_manifest_side"] += 1
            continue
        if r.get("dependency_metadata_source") != artifact_compat.NEOFORGE_METADATA:
            skipped["non_neoforge_metadata"] += 1
            continue
        candidates.append(r)
    providers = collections.defaultdict(list)
    for r in candidates:
        for modid in artifact_compat.known_declared_owners(r):
            providers[modid].append(r)
    rows, counts = [], collections.Counter()
    for source in candidates:
        src = originals[source["record_id"]]
        owners = artifact_compat.known_declared_owners(source)
        for owner, deps in source.get("declared_dependencies", {}).items():
            if owner not in owners:
                skipped["unowned_dependency_tables"] += 1
                continue
            for dep in deps:
                if not isinstance(dep, dict):
                    skipped["malformed_dependency"] += 1
                    continue
                raw_type = dep.get("type")
                if raw_type is None and "mandatory" in dep:
                    skipped["legacy_mandatory_uninterpreted"] += 1
                    continue
                kind = raw_type.lower() if isinstance(raw_type, str) else ("required" if raw_type is None else "unknown")
                if kind != "required":
                    counts["non_required_or_unknown_type"] += 1
                    continue
                dep_id = dep.get("modId")
                dep_side = dep.get("side", "BOTH")
                if not isinstance(dep_id, str) or not dep_id or not isinstance(dep_side, str) or dep_side.upper() not in SIDES:
                    skipped["unknown_dependency_side_or_id"] += 1
                    continue
                dep_side = dep_side.upper()
                applicable = SIDES[dep_side] & LABELS[src["Side"]]
                counts["required_declarations"] += 1
                if not applicable:
                    counts["source_side_excludes_dependency_side"] += 1
                    continue
                alternatives = [r for r in providers.get(dep_id, []) if r["sha256"] != source["sha256"]]
                if not alternatives:
                    counts["no_other_main_manifest_provider_observed"] += 1
                    continue
                for target in alternatives:
                    dst = originals[target["record_id"]]
                    missing = sorted(applicable - LABELS[dst["Side"]])
                    counts["candidate_provider_pairs"] += 1
                    if not missing:
                        continue
                    rows.append({"type":"lead", "status":"side_label_gap_if_candidates_selected",
                      "source_record_id":source["record_id"], "source_name":src["Mod"], "source_manifest_side":src["Side"],
                      "source_manifest_decision":src["Decision"], "source_sha256":source["sha256"], "source_url":source["source_url"],
                      "declaring_mod_id":owner, "dependency_mod_id":dep_id, "declared_dependency_type":kind,
                      "declared_dependency_side":dep_side, "declared_dependency_range":dep.get("versionRange"),
                      "target_record_id":target["record_id"], "target_name":dst["Mod"], "target_manifest_side":dst["Side"],
                      "target_manifest_decision":dst["Decision"], "target_sha256":target["sha256"], "target_url":target["source_url"],
                      "target_declared_version":target.get("declared_mod_versions",{}).get(dep_id),
                      "manifest_side_gap":missing, "scope":SCOPE})
    rows.sort(key=lambda r:(r["source_record_id"], r["source_sha256"], r["dependency_mod_id"],r["target_record_id"],r["target_sha256"]))
    coverage = {"type":"coverage", "schema":"eog-manifest-side-dependency/v1",
                "manifest_records":len(originals), "examined_main_candidates":len(candidates),
                "counts":dict(sorted(counts.items())), "skipped":dict(sorted(skipped.items())),
                "leads":len(rows), "scan_incomplete":True, "scope":SCOPE}
    return [coverage] + rows

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", default="C:/EoG")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = p.parse_args()
    try:
        base = Path(args.input_root).resolve(strict=True)
        if not ROOT.is_relative_to(base) or not (base / ".git").exists():
            raise ValueError("input root must contain this worktree")
        catalog, manifest, policy, fingerprint = load_inputs(base)
        result = calculate(catalog, manifest, policy)
        result[0].update(fingerprint)
        if artifact_rights.load_policy_with_backlog(catalog) != policy:
            raise ValueError("rights policy changed")
        output = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for row in result)
        if args.write:
            OUTPUT.write_text(output, encoding="utf8", newline="\n")
            print("Wrote", len(result)-1, "candidate side leads")
        elif not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf8").replace("\r\n","\n") != output:
            raise ValueError("report missing or stale")
        else:
            print("Candidate side report matches")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
