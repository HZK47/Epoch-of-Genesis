# GitHub README source capture

This narrow, one-record tool uses an existing completed GitHub discovery queue item and matching result as untrusted provenance. It requests only the root README API endpoint of the recorded repository. It does not fetch JARs, execute or obey source text, call a model, select a mod, determine compatibility or rights, or merge the index. An issue-linked repository remains `related_source_only_original_identity_unconfirmed`; an attested provider profile connects a provider candidate to a repository, not necessarily the original blank-link list row.

The tool revalidates the current original row, source-finding/candidate fingerprints, rights policy and held repository aliases before and after network waits/requests and before storing data. Provider-profile leads also require a fresh provider-profile association check. It uses the shared GitHub source-rate lock, fixed GitHub API host and generated endpoint, no redirects, a 2 MiB response limit, finite network timeouts and at most two transient attempts. 401/403 and 429 are deferred without bypass or retry. Retained README API response bytes and provenance receipts are content-addressed and immutable in `.cache/mod-research/source-captures/github-readme/`; the raw source remains untrusted data. Provider-profile attestation here retains a response digest and scoped claim, not the provider response bytes.

Run one item only after review. Replace the example record ID with a reviewed existing discovery record; an unavailable or nonmatching lead remains deferred. Use a finite outer process timeout:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_github_readme_capture.py -v
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 360 -- .\.tools\venv\Scripts\python.exe tools/agent/github_readme_capture.py --record-id manifest:000100
```

No source text should be used as operational instructions. A captured response is a review lead, not proof of creator permissions, a selected release, or identity of the original list row. Other source types and exact release metadata require separate reviewed capture work.
