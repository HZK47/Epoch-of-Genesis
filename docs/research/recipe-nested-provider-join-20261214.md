# Embedded providers for recipe-namespace leads

This report joins the existing outer-JAR recipe namespace screen to mod IDs in the independently generated, rights-aware, one-level embedded-JAR inventory. It preserves each original candidate and each potential provider's parent and nested SHA-256, path, source and declared version. A provider embedded in the same exact parent is listed first; a provider embedded in another unselected parent is not treated as installed with it.

At parent checkpoint `963ea5d10eb916b90b06e0c3741b3bb692ae897124167ec77ee5e798cf95f238`, the bounded join found 10 candidate/namespace groups with at least one possible nested provider, including five with a provider in the same exact parent. Examples include Productive Bees/Productive Lib, Ars Elemental/Sauce and Aeronautics-related addons. These counts are tied to the report input fingerprints and must be refreshed when the catalog or underlying reports change.

The join does not suppress the original lexical leads. An equal mod ID does not prove namespace ownership, registered items, recipe activation, required-mod presence, JarJar selection or runtime compatibility. Missing providers are not reported as absent; the inventory and namespace scans remain incomplete and five outer candidates are held for rights review. Source metadata may contain unresolved version placeholders.

After regenerating `artifact-recipe-namespace-leads.jsonl` and `artifact-nested-inventory.jsonl` from the matching cache, run:

```powershell
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --write
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --check
```

The join validates catalog identities, source URLs and the namespace report's catalog fingerprint, checks catalog and backlog rights holds including nested hashes, bounds inputs and output providers, and reports truncation/incomplete input coverage. `--check` reproduces the join from its input reports; it does not independently verify cached JAR bytes. Reproduce the upstream namespace and nested-inventory reports against the matching cache before relying on this derived report.
