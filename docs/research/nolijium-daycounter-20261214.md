# Nolijium and Typewriter Day Counter: bounded evidence

## Typewriter Day Counter

The exact unselected provider 1.2 candidate is cached at `.cache/mod-research/artifacts/manifest-000920--a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e.jar`, SHA-256 `a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e`. Earlier acquisition verified the provider SHA-512. Its [creator page](https://modrinth.com/mod/typewriter-daycounter) describes an initial one-day adjustment, a day and first-join actionbar, milestone animation and optional offline time stop.

The rights-checked static probe found that its `1.21-above` overlay contains a load function reference, a guarded one-day world-time advance and a setter for a different scoreboard pair. The guard checks `(daycounter_offset, refresh_storage)`, while the setter writes `(refresh_storage, refresh_daycounter)`; no other candidate function mentions the guard. If this load function executes again and the guard remains absent, the commands support another one-day advance. This is conditional static analysis, not a claimed runtime observation. Minecraft 1.21.1 [uses data pack format 48](https://minecraft.wiki/w/Java_Edition_1.21.1), which is within the declared overlay range. That does not establish the pack is discovered or loaded.

When explicitly enabled, the same candidate's offline timestopper tick function sets `doDaylightCycle` according to player presence, which could interact with other time controls and seasons. The animation writes the actionbar and uses two `1_splatus_actionbar_disabled` tags, which merit testing against other actionbar producers. The default score is zero. Test on a disposable backup with exact selected artifacts: initial world creation, repeated reloads and server restarts, save/restart and season/day-dependent jobs, player join and leave, offline toggle on/off, `doDaylightCycle` before and after, actionbar ordering, and coexistence with Vanilla Refresh or other similarly named resources. These tests were not run.

The JAR declares `META-INF/mods.toml` (`lowcodefml`, `mr_typewriter_daycounter`, version `1.0`), no `META-INF/neoforge.mods.toml`, while Modrinth labels the candidate 1.2. [NeoForge 1.21.1 documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/) describes `neoforge.mods.toml`; actual loader acceptance, version and side resolution remain open. Do not infer failure or automatically replace metadata.

Reproduce read-only from the project root with the exact cached candidate and current rights policy:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 60 -- python -B tools/agent/daycounter_probe.py --input-root C:\EoG --check
```

The probe hashes the archive before and after inspection, checks current rights holds, bounds ZIP entries and reads, rejects duplicate exact paths, and executes no archive content. Results and limitations are in `docs/research/daycounter-static-evidence.json`.

## Nolijium

The [0.5.6 release page](https://modrinth.com/mod/nolijium/version/0.5.6) lists client-side NeoForge support for 1.21 and 1.21.1. Previously recorded exact candidate metadata declares CLIENT-side required NeoForge `[21.0.112-beta,)`, Minecraft `[1.21,)`, and optional Embeddium `[1.0.5-beta.314+1.21,)` ordered after Embeddium; the provider also lists Zume optional. The [creator project page](https://modrinth.com/mod/nolijium) describes a configuration under the default `.minecraft/global/nolijium.json5`, optional Embeddium integration and bundled MixinExtras. Determine exact path behavior and containment before any launch; 26 case-colliding class pairs in the earlier exact 0.5.6 audit remain a separate extraction risk. Preserve the JAR intact; no case-collision extraction was attempted in this batch.

The creator page lists OSL-3.0 and includes a notice asserting that use constitutes express assent. Review exact release terms and whether any owner decision is required before use or distribution; this report does not give assent, decide legal applicability, or change the project's selection or prior audit. Nolijium artifact inspection was not repeated in this batch. Actual config containment, loader behavior and runtime remain unverified.
