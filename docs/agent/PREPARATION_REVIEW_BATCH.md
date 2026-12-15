# Preparation review batch

The checklist names canonical skills and guides, six Claude role prompts, owner decisions and selected toolchain/research code. Each source is read through project containment, rights and credential checks, then split into numbered, overlapping windows. A window sees only one file slice: cross-file relationships and unseen callers remain unknown. All model output is an unverified hypothesis, not a confirmed defect, completed research or readiness.

This staged revision has `LIVE_ENABLED=False` and cannot send requests. Do not enable or deploy until the exact enabled revision, guard callbacks, Job-owned worker and budget behavior have been independently reviewed. It uses the existing NVIDIA bridge's shared cooperating 16-agent and 80-actual-starts/minute limits, including its per-key 40/minute cap and ordered failover. Other clients outside the bridge are not controlled. Credential detection is heuristic and cannot prove a source contains no secret.

After reviewed installation and a separately reviewed enablement, run in a selected project-local Python environment:

```powershell
$py = 'C:\EoG\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
$plan = (& $py -I -B C:\EoG\tools\agent\preparation_review_batch.py --plan | ConvertFrom-Json).plan_id
& $py -I -B C:\EoG\tools\agent\preparation_review_batch.py --run --plan-id $plan --limit 4
```

The four-window pilot can reserve up to three actual requests per window, at most twelve actual provider starts, including failover. The plan has a finite ceiling of three attempts per planned window, never more than 600 for the 200-window maximum. Existing budgets and content-hash caches are retained across restarts; a changed checklist, source, or prompt yields a new identity. Repeating `--run` with the same plan resumes cached windows. `--limit` bounds scheduled pending windows per invocation. An explicit `--attempt-limit 1` or `2` lowers the per-window cap; it can stop key failover early. Inspect `.cache/agent/preparation-review-batch/progress.json` and the referenced plan/cache files for deferred and pending windows. `all_responses_collected` means only that responses were gathered and rechecked for the named windows; it is not factual validation.

A modified source or checklist invalidates the affected run and needs a new `--plan`. Source files over 512 KiB, binary data, rights-held files and potential credentials are deferred. Nothing writes to the canonical research index or bug list. Check all useful hypotheses independently against the exact source before using them.
