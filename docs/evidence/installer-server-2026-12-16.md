# Server installer run, 2026-12-16 (OD-013)

- Build: staged `server.zip` from `tools/pack/build_release.py --companion-jar ...` at commit 92f74f79 (SHA-256 object id `92f74f7997f33651b07fea39f557256b0871babaa607c8931318deca754eb46d`), server.zip SHA-256 `3cfdf89df73333804d9892e2f01b8f763c6b4d3ab13e7883040690774cf2d572`, 31,159 bytes.
- Command: ZIP extracted into the disposable folder `.tmp/install-server` (ignored by Git); `tools/agent/run_headless.py --seconds 1500 --grace-seconds 60 --cwd .tmp/install-server -- powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File install.ps1`.
- Result: exit 0, 148.46 s, `Finished successfully!`. The script downloaded the pinned packwiz bootstrap and installer, verified their SHA-256 values, and ran `java -jar ... --bootstrap-no-update --bootstrap-main-jar ... -g -s server <raw GitHub pack.toml at the commit>`.
- Counts from the installer log: 1,140 downloaded, 232 skipped as "wrong side", no failures (one log line contains the mod name "Shut Up GL Error"). The pin sides are 232 client and 1,140 both, so the counts match exactly. 1,141 JARs on disk including the bundled `cdg_core`, 3.2 GB.
- Not verified: that packwiz-installer's hash check applies to every file type (it reported no mismatch), the client path (`-s client`), re-running on an existing install (updates, removals), any game boot with this folder, and mod-to-mod load compatibility.

## Client path, same build and day

- `client.zip` (same commit) extracted into `.tmp/install-client`; same runner and bounds, `-s client`.
- Result: exit 0, 288.16 s, `Finished successfully!`. 1,372 downloaded, 0 skipped, 0 failures; 1,373 JARs on disk including the bundled `cdg_core`, 3.9 GB. 1,372 = 232 client-only + 1,140 both-side pins.
- Not verified: a client boot, rendering, resource packs, and any mod-to-mod load compatibility.
