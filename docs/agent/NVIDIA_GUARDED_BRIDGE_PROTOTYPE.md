# Guarded NVIDIA bridge — offline prototype only

`tools/agent/nvidia_guarded_bridge_prototype.py` explores a guarded opener in a dedicated, single-threaded child process. Its only command-line mode accepts fixed synthetic fixture names and a project-local temporary limiter directory. It has **no live API or source-transmission entry point**: the fixture uses fixed synthetic prompts and credentials, replaces its opener with an in-memory transport, disables sockets in the child, and restores process-local patches before exit. It does not modify the live bridge, running scheduler, NVIDIA keys, or the shared live limiter state.

The fixture invokes the existing pinned `nvidia_mcp.query()` implementation. That implementation acquires the existing request slot and rolling-rate reservation before the injected opener runs. The prototype guard runs immediately before the synthetic HTTP attempt, after an HTTP/open error, and after response-body completion; a rejected guard raises a dedicated exception that the bridge's key-failover handler does not catch. The bridge source SHA-256, model, eight-slot limit and 40-request rolling limit are pinned for this prototype; a change fails closed pending review. The tests use isolated real lock files to exercise ordered two-key failover, the eight-process slot capacity and the 40-reservation rolling gate, plus synthetic policy/identity changes during waits, errors and body reads.

`make_readme_guard()` is a separately testable local guard: it accepts only an explicit original GitHub project association, checks the exact receipt, retained response hash, discovery identity and current rights policy, and rechecks the policy before and after source-object reads. Held or ambiguous sources are rejected. No production path invokes it or transmits source content.

**Not production-ready.** There is not yet a reviewed mechanism proving that a proposed model prompt contains only bytes from the guarded, authorized README, nor strict README decoding/citation validation, durable budget accounting, result review, or a live child-process integration. A guard check cannot eliminate an uncooperative policy change between the final check and network transmission. The fixture's network-free results demonstrate control flow, not provider behavior or factual correctness. Do not enable live requests until those components are independently designed, tested and coordinated with the existing scheduler, under the current owner instructions and rights policy.

Run the offline tests from `C:\EoG` with a bounded process tree:

```powershell
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 120 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_nvidia_guarded_bridge_prototype.py -v
```
