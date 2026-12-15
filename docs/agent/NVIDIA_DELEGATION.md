# NVIDIA delegation for Claude Code

The project MCP server `eog-nvidia` exposes `delegate_nvidia`, `delegate_opencode` and `nvidia_bug_review_team`. It requests `nvidia/nemotron-3-ultra-550b-a55b`. NVIDIA receives the prompts, submitted context and any explicitly staged files. Never include credentials or unrelated sensitive information. Claude remains responsible for evidence, file access, decisions and changes; model output does not prove a claim or action.

`delegate_nvidia` accepts 1–16 independent, self-contained tasks. These workers have no browsing, filesystem or editing tools. The default is medium reasoning and a 4,096-token output budget; each task can specify `none`, `medium` or `high` reasoning and 128–32,768 output tokens. Its timeout is 360 seconds by default and can be set from 30–900 seconds. Reasoning consumes the output budget, so an empty or truncated answer is incomplete; reduce routine-task complexity or adjust the budget within those bounds, then verify the result. Avoid unnecessary model calls.

`delegate_opencode` stages copies of at most 20 selected project text files for a read-only worker, limited to 200,000 bytes per file and 500,000 bytes in total. It rejects private/cache/tool paths, restricts editing, shell and web access, and runs in a bounded process. The earlier implementation passed a staged-file smoke test; the current bounded transport should be verified in the actual reconnected session before assuming end-to-end operation. A broken response stream cannot be replayed from the middle. Verify all findings.

`nvidia_bug_review_team` has two crawlers, a risk assessor and a reviewer. It uses four agent leases while all four roles run. Crawlers use `none` reasoning and a 2,048-token cap; the risk assessor and reviewer use medium reasoning and an 8,192-token cap. Only independently reproduced supported parser errors enter its confirmed list; Java and other hypotheses remain unverified advisories. See [NVIDIA bug-review team](NVIDIA_BUG_REVIEW.md) for operation and limits.

## Keys, shared limits and failures

Store keys locally in the Git-ignored `C:\EoG\.cache\agent\nvidia-private\nvidia.env`, for example `NVIDIA_API_KEY_1=...`, `NVIDIA_API_KEY_2=...`. Do not paste them into chat or commit them. The file is not an encrypted vault. A populated legacy `NVIDIA_API_KEY` has priority; numbered keys follow in numeric order. Every task begins with the first eligible configured key and proceeds in order on a failed or unavailable key, subject to its cooldown and the overall deadline. A global limiter or cancellation can stop processing before every key is attempted. If the bridge returns `NVIDIA_ALL_KEYS_FAILED`, Claude chooses and reports the next action; inspect sanitized failure categories rather than assuming every key was tried.

The installed v2 limiter coordinates participating project clients: at most 16 lifetime agent leases and 16 in-flight request slots, 80 local HTTPS request starts per rolling 60 seconds across keys, and 40 starts per key in that window. These are local limits, not a provider entitlement or a guarantee of throughput. They depend on a functioning shared project cache, locks and clock. Never delete active limiter state or locks. Old already-running bridge instances, older scripts and external applications may not use v2 and can consume provider quota outside these counts; drain or restart old clients before relying on the shared limits.

HTTP 429 can reflect provider quota or rate limiting even below the local ceiling. The bridge puts the affected key on cooldown, respecting a usable `Retry-After`; without one it defaults to 60 seconds. A delay longer than a day is not shortened and requires explicit recovery. A cooled or locally rate-limited key can be skipped for the next eligible key. HTTP 401/403 warrants checking the key and entitlement. Socket failures, timeouts and incomplete responses are not successful reviews.

## Connection and offline check

Start Claude Code in `C:\EoG` with the project launcher, enable `eog-nvidia` if prompted, and use `/mcp` to check the connection. Restart or reconnect an existing MCP session after bridge updates. Ask Claude to provide only the context needed by an independent task, and verify the answer. Availability, account quotas and costs remain provider-dependent; the model is not universally stronger than Haiku. See [model routing](MODEL_ROUTING.md).

Run the adapted bridge regression suite with fake NVIDIA transport. It also runs the actual local OpenCode executable; its child process is not OS-level network-isolated:

```powershell
& .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tools\agent\run_bounded.py --seconds 120 -- .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_nvidia_mcp.py
```

References: [Claude Code MCP configuration](https://code.claude.com/docs/en/mcp), [NVIDIA model and API](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/apireference).
