# Excluded open-license-labeled candidate acquisition

This research pass obtained 115 exact, unselected excluded-list candidate JARs (304,589,897 bytes). Provider project labels include Apache-2.0, BSD-3-Clause, CC0-1.0, MPL-2.0, GPL, LGPL and AGPL variants. These are project-level claims; exact-release and bundled-asset terms remain independently unverified. Existing exclusions and rights holds remain unchanged.

Each official version and project ID, primary CDN URL, loader/game filter, provider file size and SHA-512 was checked; a local SHA-256 was calculated. All 115 completed the bounded outer audit, with at most 10,000 classes scanned per file. Nested archives, bulk data, effective loader behavior, selection and runtime are not established. No JAR is installed or committed. Receipts and audits remain in the project cache, and findings are in inspections/excluded-spdx-artifacts-20261214.jsonl.

Seventy-four JAR license labels were absent or not identical to their provider project labels and are flagged for exact-release and asset review. This string comparison is not a legal conclusion or distribution grant. No mod-list decisions were changed.

From the project root, with matching local caches and pinned acquisition helpers:

    python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/excluded_spdx_acquire.py --check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_excluded_spdx_acquire.py -v

The check re-hashes both digests and validates audit receipts and the pinned guarded helper code. To fetch further eligible uncached candidates, use --fetch --limit 50; --after excluded:NNNNNN resumes a bounded batch. --write regenerates the research batch. The wrapper reuses existing rights checks, provider identity checks, byte budgets and transient retry bounds; changing a pinned helper requires review and an updated hash. It does not promote candidates to the catalog.

Verified in the isolated worktree: all 115 cached candidates passed --check, five focused tests passed, the batch merged and the index rebuilt and checked, and 16 mod-index tests passed. These static checks do not establish a playable or compatible pack.