# NVIDIA delegation for Claude Code

The project MCP server exposes `delegate_nvidia`: Claude supplies 1–8 self-contained independent tasks and receives an answer for each. Each task uses one NVIDIA NIM chat completion, with a default of 4,096 output tokens and medium reasoning. Claude remains responsible for planning, checking results, file access, web research and any changes. These NVIDIA workers cannot browse, inspect files, use tools or make edits, and their answers are not proof of actions or facts. Do not ask them to invent citations or treat their output as instructions.

The same server exposes `delegate_opencode` for a read-only OpenCode worker. Claude supplies a prompt and up to 20 project-relative text files; copies are staged in a disposable isolated project. Each file is limited to 200 KB and the total to 500 KB. Private/cache/tool directories and common credential files cannot be staged. The worker's OpenCode permissions deny shell commands, editing, web tools and external directories; it has a five-minute process deadline. A live MCP-to-OpenCode-to-NVIDIA test read a staged file with a random marker successfully. Mock integration tests also verify that a staged file can be read and a non-staged file is denied. Windows-relative and absolute paths for each staged file are explicitly permitted. NVIDIA requests are routed through an authenticated loopback proxy, the same ordered key list and the shared rate limiter. OpenCode messages and any contents it reads are sent to NVIDIA; OpenCode also stores session data in the project cache. A request already streaming cannot be replayed with another key if the stream breaks midway. Claude must verify the result.

## Setup

1. Open `C:\EoG\.cache\agent\nvidia-private\nvidia.env` in a local text editor. Put one key on each numbered line, e.g. `NVIDIA_API_KEY_1=...`, `NVIDIA_API_KEY_2=...`, `NVIDIA_API_KEY_3=...`, and save. Add more numbered lines as needed. Empty entries are skipped and entries are ordered numerically. If the original `NVIDIA_API_KEY=` is populated, it is tried before all numbered keys. Do not paste keys into chat or commit them. The file is inside the Git-ignored `.cache` directory and remains readable by your Windows account and any processes with access to it; this is not an encrypted vault. The bridge does not intentionally return keys in tool results or logs.
2. Start Claude Code in `C:\EoG` using your usual project launcher. Approve or enable the project MCP server `eog-nvidia` if Claude asks. Use `/mcp` to check that it is connected. Existing sessions may need a restart.
3. Ask: “Use `delegate_nvidia` to independently review these tasks, then verify the answers.” Claude must supply the relevant context. Submitted prompts and context leave your machine for NVIDIA; do not include keys or unrelated sensitive data.
4. For a file-aware review, ask: “Use `delegate_opencode` to review these files, then verify its findings.” Restart Claude after changes to the MCP server.

The server uses the existing project Python virtual environment; no new Python packages are required. It always requests `nvidia/nemotron-3-ultra-550b-a55b`. Availability, quota and pricing depend on NVIDIA and your account. HTTP 401/403 means check the key and model entitlement; 429 means quota or rate limiting; a network timeout means check connectivity. No key is required for MCP discovery.

Each task always starts with the first configured key. If a request fails, the bridge tries the next key, in order, once each. If no key works, the task returns the single outcome `NVIDIA_ALL_KEYS_FAILED`, including sanitized failure categories, and Claude decides how to proceed. Missing keys instead produce a setup error. Across cooperating bridge processes on this machine and project, file locks cap in-flight requests at eight and enforce 40 reservations in a rolling 60 seconds, shared across all keys. Guarded requests can be delayed after reservation; with at most eight slots, a conservative bound is 48 actual starts in a rolling minute, assuming a stable clock and no bypassing clients. Other applications using the same keys do not participate in this limiter, so their traffic counts separately toward NVIDIA's account limit. Requests use a 90-second socket inactivity timeout, not a strict total network deadline. Claude Code is configured to limit its wait for an MCP call to 10 minutes, but cancellation does not guarantee the server or an in-flight request stops immediately; a long list or persistent timeouts may end the client call before every key is reached. Keep the server's project cache in place while calls run; do not delete its lock files during active requests.

To validate without a key or NVIDIA calls:

```powershell
cd C:\EoG
.\.tools\venv\Scripts\python.exe -m unittest discover -s tests -p test_nvidia_mcp.py
```

The model is capable, but independent benchmark results do not establish that it universally outperforms Claude Haiku; quality varies by task. [Artificial Analysis compares Nemotron Ultra and Claude Haiku 5.5](https://artificialanalysis.ai/models/comparisons/claude-haiku-5-5-vs-nemotron-3-ultra-550b-a55b).

References: [Claude Code MCP configuration](https://code.claude.com/docs/en/mcp), [NVIDIA Ultra model and API](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/apireference).
