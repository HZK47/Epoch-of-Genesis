# Project metrics — Epochs of Genesis

Baseline: 13 December 2026 handoff snapshot, updated by owner decisions OD-001–008. All measured values require reproducible evidence. This scorecard distinguishes the original baseline, live requirement status, and new acceptance rules; it does not imply a tested build.


## Autonomous validation overlay (mandatory)

**Headless dedicated servers and server-side GameTests are authorized; Minecraft client launches are prohibited.** Run applicable static and headless checks. Separate external client/manual subchecks and report them as pending until attributable evidence exists. Required functionality, compatibility, legal delivery and stability remain mandatory. The original numerical RAM and load-time goals are nonblocking optimization targets under OD-006; document measured misses and reasons to retain content.

| Metric | Gate / reporting rule | Initial measured state |
|---|---|---|
| Implemented requirements | Count implemented features separately from decision-only requirements | No code implementation established |
| Static-passed requirements | Evidence for applicable static checks | Not established |
| Fully accepted requirements | Actual applicable acceptance evidence | 1 decision-only requirement (LOC-001); zero implementation claims |
| Headless runtime checks | Count applicable passed, failed, blocked and not-run checks; attach server logs and GameTest evidence | Not run |
| External client/manual checks | Count pending and externally verified checks separately | Not run |
| Shell timeout coverage | 100% agent-issued shell commands bounded | Not measured |
| Tested checkpoints pushed | 100% of safe tested changes pushed or explicit remote blocker | Not measured |
| Published version pair | Both legal ZIPs and exact manifest checksums match source | No version built |
| Main freshness | Latest integrated source with applicable static and headless checks passed and corresponding ZIPs | Not verified locally |
| Notebook freshness | Update at each tested checkpoint/session end | Initial template only |
| Subagent parallelism | Use independent work where supported; report actual delegation | Not measured |

**Release tiers:** static-only prerelease (early stage when headless checks are not applicable; runtime unverified); headless-validated prerelease (applicable static/headless gates pass, client/manual evidence pending); fully accepted release (all applicable required functional checks pass). All versions require verified legal automatic-download packaging, matched ZIPs, and exact source identity. A numerical performance miss is a recorded optimization exception, not a passed benchmark. Known required functional/headless failures block promotion.

## 1. Delivery and scope

| Metric | Baseline in archive | Target / gate | Source |
|---|---:|---|---|
| Manifest entries | 1,378 | Baseline only; exact pin coverage against current approved manifest; audit and log changes | PKG-002, PKG-003, OD-003 |
| Core / Include / Include (test) / Library | 192 / 981 / 71 / 134 | Review conditional entries for compatibility, stability, unique value and measured cost; do not cut solely for numerical misses | PKG-002, PERF-007, OD-006 |
| Modrinth / CurseForge-only entries | 1,278 / 100 | All resolved to exact files; CF-only dependencies verified separately | PKG-003, PKG-006 |
| Both / Client only / Server only | 1,035 / 232 / 111 | Side flags validated in exports and runtime | PKG-004, PKG-008 |
| Formal requirements | 111 (56 P0, 44 P1, 11 P2) | 111 acceptance checks accounted for; applicable requirements pass | requirements.csv |
| Requirements recorded as passed | 0 / 111 originally | 1 / 111 now accepted (LOC-001 decision only); zero code implementation evidenced | requirements.csv, OD-009 |
| Planned steps | 27 | Exit checks completed in dependency order | plan.csv |
| Named tests | 18 | Applicable tests pass, including repeatable runtime checks | tests.csv |
| Unanswered questions | 16 originally | 2 explicitly resolved (Q-007, Q-010); 14 delegated defaults, nonblocking | open_questions.csv, step 0.3 |
| Excluded / Reserve entries | 619 / 219 | Zero excluded mods installed; reserve additions audited first | README; master §5 |
| Design items / specification table rows | 464 / 984 | Coverage tracked against relevant design sections | design_items.csv; spec_tables.csv |
| Defined custom content entries / config change rows | 42 / 27 | Applicable entries implemented and checked | custom_content.csv; config_changes.csv |

The original snapshot marked all 111 requirements “Not started”. The live ledger now records LOC-001 as Done because the language decision is recorded; 110 remain Not started. No modpack lockfile, source implementation, compiled mod, CI output or runtime evidence is supplied by this update.

## 2. Performance optimization targets (nonblocking numerical goals)

| Metric | Target | Measurement status | Source |
|---|---|---|---|
| Warm launch to main menu | <60 seconds | Unmeasured | LOAD-001, T-012 |
| Warm single-player load | <40 seconds | Unmeasured | LOAD-001, T-012 |
| Multiplayer join | <20 seconds | Unmeasured | LOAD-001, T-012 |
| Potato/Lite Java heap | 5 GB on an 8 GB system | Unmeasured; stability over 30 minutes | PERF-004, T-013 |
| Low / Medium heap | 8 / 10 GB | Preset targets, not measured RAM usage | PERF-001 |
| High / Ultra heap | 14 / 24–32 GB | Preset targets, not measured RAM usage | PERF-001 |
| Distant Horizons | Pause LOD generation below 18 TPS; no ore leaks | Unmeasured | DH-001, DH-002, T-014 |
| Conditional mods | 71 initially; review cost, stability, compatibility and unique content | Unmeasured; keep/replace/remove with evidence | PERF-007, OD-006 |
| Server hardware | Proposed 8+ CPU cores, 16–24 GB RAM, NVMe | Q-009 unresolved; not a proven minimum or performance guarantee | Q-009 |

**Proposed benchmark protocol (Q-003):** 8-core CPU from 2020 or later, NVMe SSD, 32 GB RAM, Medium preset, second/subsequent launch; measure launcher Play to title screen, Play Selected World on a pregenerated world to first control, and Join to first control on a LAN server. T-012 requires three runs and the median. Record the CPU, OS, JVM, heap, preset, world seed/state, lockfile hash, and individual run durations. Collect actual server heap/RSS, client RSS, TPS and MSPT as diagnostic measurements; the handoff does not specify additional acceptance thresholds for these diagnostics. Never present proposed hardware or targets as demonstrated results.

Record server startup, heap/RSS, TPS/MSPT and GameTest observations separately from external client measurements. Do not use server startup as a proxy for the client main-menu target. A numeric target miss requires a documented content-priority decision and realistic hardware guidance; actual stability at the recommended configuration remains mandatory.

## 3. Functional and release gates

| Metric | Gate | Source |
|---|---|---|
| Client + server boot | Dedicated headless server prints Done; actual client menu/join verified externally | T-001, PKG-008, step 1.2 |
| Exact pinned artifacts | Every mod entry has exact file identity and hash in the lockfile | PKG-003 |
| Dependencies/conflicts | Zero unresolved required dependencies or declared incompatibilities; accepted exceptions recorded | PKG-005, T-002 |
| Legal distribution | GitHub only; every included mod has a legal automatic-download delivery path; both ZIPs match the lockfile | PKG-007, OD-004, OD-007 |
| Progression coverage | Eight eras, three career lanes, each gate tested along its routes | master §2, T-015 |
| Realm scope | 16 Eye-bearing realms; 48 minerals and 16 structural alloys; 12 Eyes (3 per tier) for the End | master §2 |
| Quest scope | 42 chapters | QST-001 |
| Survival exploit prevention | No obtainable creative/infinite items | CAP-010, T-018 |
| Combat and travel | Relevant ceilings, damage examples, gadget, travel, arrival shield, enchanting and boss tests pass | T-003–T-011, T-016 |
| Full release playthrough | Fresh install plays from Era I to a Primordial victory | step 9.1 |

## 4. Evidence and progress reporting

Use `spec/csv/requirements.csv` as the requirement-status ledger (or a single synchronized successor), not this static snapshot. Recommended derived metrics:

- Verified completion = requirements whose acceptance checks have passed / total tracked requirements. Report numerator and denominator, separately for P0/P1/P2.
- Test pass rate = passed / executed; also report not-run, failed and blocked counts, so a high pass rate cannot hide skipped checks.
- Lockfile coverage = approved entries pinned with exact artifact identity and hash / approved manifest entries.
- Benchmark report: report individual run times, median, peak memory, crashes, and environment metadata; record performance regressions against the last comparable build.
- Keep evidence attached to a commit or immutable build identifier. Do not increment completion for prose, planned features, or untested code.

## 5. Audit caveats observed while inspecting the source

The supplied dependency script fetches the newest release-compatible Modrinth file (or another newest available file if no release exists), not the exact locked file. It checks the Modrinth subset and lists CurseForge-only mods for separate checking. It is useful for preliminary auditing but is not sufficient to prove PKG-003/005/006 for an actual build. Upgrade or supplement it with a pinned-file audit; execute authorized headless server checks and collect external client evidence where needed. No network dependency audit or Minecraft launch was performed when this scorecard was created.
