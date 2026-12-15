# Preparation review batch

The checklist names canonical skills and guides, six Claude role prompts, owner decisions and selected toolchain/research code. Each source is read through project containment, rights and credential checks, then split into numbered, overlapping windows. A window sees only one file slice: cross-file relationships and unseen callers remain unknown. All model output is an unverified hypothesis, not a confirmed defect, completed research or readiness.

The installed runner is enabled and was independently reviewed with its guard callbacks, Job-owned worker and budget behavior. The first live pilot returned connection-or-timeout failures; a later source-free check and full 101-window response collection succeeded. Do not repeatedly retry provider failures without first diagnosing them. See PREPARATION_REVIEW_DIAGNOSTICS.md and NOTEBOOK.md. It uses the existing NVIDIA bridge's shared cooperating 16-agent and 80-actual-starts/minute limits, including its per-key 40/minute cap and ordered failover. Other clients outside the bridge are not controlled. Credential detection is heuristic and cannot prove a source contains no secret.

Before the next review, create a fresh plan in a selected project-local Python environment. The bounded wrapper prints the log path; read that log to obtain the plan ID. Do not reset previous attempt files:

```powershell
$py = 'C:\EoG\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $py -I -B C:\EoG\tools\agent\run_bounded.py --seconds 45 -- $py -I -B C:\EoG\tools\agent\preparation_review_batch.py --plan
# Read the log path printed above and copy its plan_id into $plan.
$plan = '<plan_id from the plan log>'
& $py -I -B C:\EoG\tools\agent\run_bounded.py --seconds 420 -- $py -I -B C:\EoG\tools\agent\preparation_review_batch.py --run --plan-id $plan --limit 4
```

The four-window pilot can reserve up to three actual requests per window, at most twelve actual provider starts, including failover. The plan has a finite ceiling of three attempts per planned window, never more than 600 for the 200-window maximum. Existing budgets and content-hash caches are retained across restarts; a changed checklist, source, or prompt yields a new identity. Repeating `--run` with the same plan resumes cached windows. `--limit` bounds scheduled pending windows per invocation. An explicit `--attempt-limit 1` or `2` lowers the per-window cap; it can stop key failover early. Inspect `.cache/agent/preparation-review-batch/progress.json` and the referenced plan/cache files for deferred and pending windows. A partial run returns exit code 2 even when selected windows succeeded; inspect the progress file. `all_responses_collected` means only that responses were gathered and rechecked for the named windows; it is not factual validation.

A modified source or checklist invalidates the affected run and needs a new `--plan`. Source files over 512 KiB, binary data, rights-held files and potential credentials are deferred. Nothing writes to the canonical research index or bug list. Check all useful hypotheses independently against the exact source before using them.
