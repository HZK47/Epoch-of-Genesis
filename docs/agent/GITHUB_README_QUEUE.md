# GitHub README capture queue

This finite, resumable, one-worker queue wraps `github_readme_capture.py` over the completed GitHub discovery queue. Preparation preserves every discovery record, including deferred and unavailable entries; only matching `source_leads_only` or `source_partial` results become capture jobs. It binds each job to the complete discovery item, raw discovery queue SHA-256 and raw discovery-result SHA-256. Current row, source-finding/candidate provenance, rights and held aliases are rechecked before and after every child; the child repeats those checks around its shared GitHub rate lock, network request and immutable retention. Any changed or unconfirmed identity remains a deferral. Related repositories remain related-only; provider-profile associations do not establish the original blank-link list identity.

Per-child runtime is capped at 360 seconds with process-tree cleanup and a streamed 64 KiB output limit. The underlying capture tool bounds response sizes, source requests and retries, refuses redirects and does not bypass or retry 403. The queue retries transient unavailability, rate deferrals or timeouts at most once, and opens a circuit after three consecutive provider-related errors. Stop requests take effect between children. Each attempt, receipt pointer, exact source scope and progress count is stored atomically in the project-local queue cache. The finite queue has no overall wall-clock deadline. It makes no NVIDIA/model calls, downloads no JARs, selects no mod or version, follows no source instructions and does not merge canonical research. A source-unavailable or circuit-deferred entry is not a failed mod.

Prior standalone captures are not automatically reused: this queue records and independently rechecks its own attempts. The completed discovery and raw README capture caches are not modified by preparation. Existing queue state is never overwritten by `--prepare`; use `--status`, bounded `--stop` or `--resume` to preserve history. Re-running after a circuit break retains each item's attempt budget. No canonical merger consumes these raw source captures without separate review.

After review, from `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_github_readme_queue.py -v
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 120 -- .\.tools\venv\Scripts\python.exe tools/agent/github_readme_queue.py --prepare
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools/agent/github_readme_queue.py --status
```

Only after reviewing the prepared queue, launch it as a hidden project-local `Start-Process` with separate project-local stdout/stderr logs, as in `MODRINTH_CANDIDATE_QUEUE.md`, substituting `github_readme_queue.py`. Do not impose an overall queue deadline; each child is individually bounded.
