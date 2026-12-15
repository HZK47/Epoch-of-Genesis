# Modrinth primary-source capture (offline-tested vertical slice)

`tools/agent/modrinth_source_capture.py` is an isolated capture prototype. It accepts one exact research-record ID, an explicit Modrinth project ID and explicit Modrinth version ID. The original research record must already link to that project's Modrinth slug or ID. The API project must return the same project ID and slug. A retained exact project-version listing must bind the requested version ID to that project before its version response is read; the version must then return the same IDs and explicitly list Minecraft 1.21.1 and NeoForge. These are provider declarations, not proof of runtime compatibility, artifact identity, release selection, distribution rights, or source authenticity.

Project, project-version listing and version response bytes are stored under `.cache/mod-research/source-captures/modrinth/objects/` by SHA-256. Immutable content-addressed receipts record the original source, provider URLs, canonical lead keys, identity, capture time, size, hashes and scope; per-record atomic state enables verified reuse after interruption. The tool rechecks current rights and alias holds and the project identity before source access and before storing bytes. A shared Modrinth scheduler rate lock controls provider requests; requests have bounded reads, finite retries and no redirects. Blocked/rate-limited/error outcomes exit nonzero and do not register a failure. A changed identity or rights policy prevents reuse until explicitly re-evaluated. No canonical research is merged and no NVIDIA model is called.

After independently establishing permitted source access and concrete provider IDs, an example invocation is:

```powershell
Set-Location C:\EoG
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 360 -- .\.tools\venv\Scripts\python.exe tools\agent\modrinth_source_capture.py --record-id manifest:000001 --project-id AbCd1234 --version-id Vrsn1234
```

The `run_bounded.py` wrapper is required for a strict overall process-tree deadline; socket timeouts and the per-transfer clock alone do not enforce a total wall-clock bound. Rights and identity are checked before and after each shared rate-limit wait and each HTTP attempt, including retryable failures. A simultaneous uncooperative policy change can still race any individual check.

The example IDs are placeholders. A live canary and the resumed source queue have exercised the guarded capture; see the successor notebook for the current checkpoint. The operation is content capture, not a complete research pipeline: it does not discover or verify cross-provider identities, retain failure-attempt journals, count ten distinct leads, interpret descriptions, establish source licensing/permission, or produce source-backed canonical findings. It only covers explicit Modrinth project and version endpoints. Provider restrictions, holds, unknown IDs, non-Modrinth mods and inaccessible releases require further work. Provider response bytes may be copyrighted or sensitive; keep them in the ignored project-local cache, honor upstream terms, and never commit or redistribute them without permission. A receipt hash proves which bytes were retained, not that the provider's claims are true.

The capture shares the scheduler's cross-process Modrinth rate lock. The existing `excluded_project_discovery.py` has an independent, in-process limiter and does not honor that lock. Do not run the capture and discovery concurrently until they share a tested cross-process rate limit; this prototype does not modify either running tool. A concurrent unrelated policy writer is not locked, so rights rechecks reduce but cannot eliminate policy-change races.

Offline fixtures: `python tools/agent/run_bounded.py --seconds 120 -- .tools/venv/Scripts/python.exe -m unittest discover -s tests/agent -p test_modrinth_source_capture.py -v`.
