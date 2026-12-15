# Modrinth source-finding candidates

`tools/agent/modrinth_source_candidates.py` reads one existing, locally retained Modrinth project/version capture and builds an **unmerged candidate** research row and immutable provenance manifest under `.cache/agent/modrinth-source-findings/candidates/`. It makes no network requests, does not run a model, does not merge the canonical index, and does not mark research complete. Run it only after the capture pipeline has saved the project response, an exact project-version listing, and the version response.

Before reading source bodies, the builder checks the current transitive record/alias rights classification under the shared state gate, verifies the version belongs to the exact project, and checks the current record and rights policy, source-list and research baselines, content-addressed response and receipt hashes, receipt identity and URLs, explicit Modrinth project/version IDs, and the release's Minecraft 1.21.1 and NeoForge labels. It emits only whitelisted literal IDs, side enums, target labels and dependency identifiers/types. Every finding includes the exact API URL, source and receipt SHA-256 values, and a JSON pointer to the literal value. Descriptions, changelogs, titles and other arbitrary source prose are ignored. A pending row becomes `in_progress` in the candidate only, because the index schema forbids a pending row with observations; an existing failed row is deferred for separate review. Other statuses are preserved.

Hashes and pointers allow verification of the locally retained bytes; they do not authenticate the provider, prove that the provider's statements are correct, prove artifact identity, establish redistribution rights, select a release, or establish behavior or runtime compatibility. An uncooperative writer can race checks because no shared lock covers all rights-policy and source-list writers. Check those conditions again before any separate merge. No merge workflow is provided or authorized by this tool.

With already-captured, independently identified values substituted for the example placeholders:

```powershell
Set-Location C:\EoG
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 180 -- .\.tools\venv\Scripts\python.exe tools\agent\modrinth_source_candidates.py --record-id manifest:000001 --project-id AbCd1234 --version-id Vrsn1234
```

Use the bounded runner for a whole-process deadline. `candidate_only` in the runner log means a candidate exists, not that it has been reviewed or merged. The sidecar records its hash, current research baseline, source-list hashes and policy fingerprint. The immutable source cache remains project-local and may contain third-party copyrighted material; retain and access it only as permitted by the provider and policy.

Offline tests: `.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 120 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_source_candidates.py -v`.
