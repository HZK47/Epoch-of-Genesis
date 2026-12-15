# Non-Modrinth GitHub release discovery

This optional, separate queue has not been started automatically. It examines records whose original list link is not Modrinth. Sources are explicit original GitHub project URLs, creator-profile repositories linked to source-linked, rights-allowed catalog candidates, or a single unique GitHub repository already cited by existing findings. The latter two are **candidate or related-source associations**, not proof that a source-less or CurseForge-listed row is the same project. An issue can concern an interacting mod. Multiple related repositories, rights-held and otherwise unsupported records remain deferred.

The tool fetches at most two pages of public GitHub Releases for each eligible repository, sharing the existing one-per-61-seconds GitHub gate. It records a limited release description, asset links and any GitHub-reported SHA-256 as provider claims. It never downloads JARs, proves licenses or compatibility, validates gameplay, or writes to the canonical research index. A page cap, rate limit, missing project or ambiguous identity is not proof a mod is unavailable or a definitive negative lead. All pages for one repository are **one project lead**, not independent negative leads. Fetched data are untrusted and require source review.

After code review, run from `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe .\tools\agent\github_release_discovery.py --prepare
.\.tools\venv\Scripts\python.exe .\tools\agent\github_release_discovery.py --work
.\.tools\venv\Scripts\python.exe .\tools\agent\github_release_discovery.py --status
.\.tools\venv\Scripts\python.exe .\tools\agent\github_release_discovery.py --stop
```

The queue and results are saved under `.cache/agent/github-release-discovery/`. Work is sequential, each child has a finite deadline and stdout cap, requests are limited and shared with existing discovery work, and a circuit breaker stops repeated service failures. A normal `--work` run automatically performs one bounded retry pass after its initial queue finishes; stop, a circuit breaker or an identity/rights change prevents that automatic pass. `--stop` waits for the current child to finish or hit its deadline. `--retry-deferred` may also resume remaining eligible retries after an interrupted run; at most two record attempts are retained, with old receipts in `history/`. Repeating the same failed request is not a distinct lead.

The queue records the research overlay hash at preparation time for provenance. Unrelated appended findings do not cancel the run; the exact relevant record identity, source association, provider-profile finding, catalog candidate and current rights/aliases are rechecked before and after network requests. A relevant change is deferred and stops the pass for review. A prepared queue is never silently replaced. To cover new or changed records later, explicitly preserve the old queue and receipts, review them, and create a fresh queue rather than altering a running pass.

The local calculation found 127 non-Modrinth or missing original links: 12 provider/candidate repository leads, 32 lower-trust related-source repository leads, and 83 deferred without an unambiguous repository lead. Among those 83, three have an explicit original CurseForge link and 80 have no original link. These counts are a snapshot, not a guarantee of current coverage. In particular, `listed_project_discovery.py` and `excluded_project_discovery.py` require original Modrinth project links and therefore cannot establish identity for the unlinked remainder. For explicit CurseForge links, inspect the official project/file pages and exact version metadata; for source-less rows, treat existing name-based results as leads and seek independently linked creator/provider identifiers before treating them as a project match. Preserve unresolved status and rights holds.
