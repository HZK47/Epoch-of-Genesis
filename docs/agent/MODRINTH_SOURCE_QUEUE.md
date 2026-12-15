# Modrinth source-capture queue

This finite, resumable, **single-worker** queue wraps `tools/agent/modrinth_source_capture.py`. It reads only saved provider candidate IDs from the prior scheduler, never model text as evidence. It chooses at most one deterministic saved 1.21.1 NeoForge candidate per explicitly linked Modrinth record. This is a candidate-only capture, not a mod or release selection. Missing metadata, mismatches, held identities, absent target labels and unlinked records remain deferred. It performs no NVIDIA calls, JAR downloads, installation or research-index merges.

Before project/version metadata is retained, the capture tool independently rechecks the live original source slug and project ID, version-project relationship, exact loader/game labels, local rights and held aliases. It uses the scheduler's shared Modrinth provider-rate lock, immutable raw-byte objects and receipts. Provider metadata does not establish artifact rights, compatibility or runtime behavior. Each queue item has a 240-second subprocess deadline and a streamed 64 KiB combined-output ceiling; timeout or overflow invokes the project's bounded process-tree cleanup. The queue runs one item at a time, attempts retryable unavailability, HTTP 500/502/503/504, rate limiting, timeouts, and changed rights inputs at most twice; every retry rechecks the full current rights classification, and opens a circuit after three consecutive provider-blocked/transient outcomes. Stop is checked between items; an active item may finish or reach its deadline. Identity changes are deferred without accessing the provider. A local lock excludes concurrent workers or preparation. Progress is atomically refreshed after each attempt with counts and the last reason, without raw provider output.

State, immutable capture objects and receipts remain in the project cache. Creating a new queue with --prepare is temporarily blocked: the old preparation path does not yet apply the transitive rights guard when it reads legacy results. Resume the existing reviewed queue only. The existing queue cannot be overwritten. Do not delete the queue to silently reset attempts; create a separately reviewed run if fresh metadata is needed. The queue snapshot hashes the overlay for provenance, but an unrelated overlay append does not stop the queue; the relevant record identity and rights are checked live. Saved scheduler candidate IDs are untrusted until the capture tool verifies them.

From `C:\EoG`, using a finite outer deadline suitable for the finite queue:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_capture_queue.py -v
# --prepare is intentionally blocked pending a transitive-rights-safe queue builder.
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools/agent/modrinth_capture_queue.py --status
# Resume the existing queue with a chosen outer deadline; every item also has a bounded deadline:
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 3600 -- .\.tools\venv\Scripts\python.exe tools/agent/modrinth_capture_queue.py --resume
```

Use `--stop` from a second shell to request a graceful stop. A stopped queue stays stopped; `--resume` explicitly clears that request and resumes with the existing attempt history. A circuit break returns a nonzero status and can be investigated before another `--work`; each item retains its bounded attempt count. `--status` reports counts and stop state. Results and progress are project-local cached operational data, not canonical index facts. A complete queue does not imply a complete mod index.
