# GitHub discovery asset and identity assessment — 2026-12-15

This is a read-only screen of the completed local `.cache/agent/github-release-discovery/results/` receipts. It does not select mods, download or inspect JARs, merge research, change statuses, or conclude compatibility or rights. Provider-reported digests and filename labels are leads, not proof of byte identity, asset rights, loader support, or the original list's intended identity.

## Scope and counts

The 127 recorded results comprise 43 `source_leads_only`, 83 `deferred`, and one `source_unavailable`. The queue uses 12 `provider_profile_for_catalog_candidate` and 32 `unconfirmed_related_finding_link` repositories; the other 83 have no selected repository. A provider profile can link a cached provider candidate to a repository, but the original blank-link list identity remains unconfirmed. A related issue or repository is weaker still: it may belong to a different interacting mod. None of these categories establishes redistribution rights.

Across the saved, limited releases there are 2,594 JAR asset entries with syntactically valid GitHub-reported SHA-256 values (including source, API, duplicate and otherwise ineligible artifacts). A deliberately narrow filename screen requiring a `.jar` name containing both `1.21.1` and `neoforge`, excluding source, javadoc, API, development and other named auxiliary variants, found **14 assets in four list rows**. All four rows have only unconfirmed related-repository links; two assets in one row are demonstrably an interacting mod, not that row's mod. This is a lead count, not a compatibility, identity, legal or download-ready count. The screen misses assets whose filenames omit the game version or use other conventions.

## Identity trap: XyCraft and EMI

`manifest:001042` is named XyCraft and has no original source link. The discovery queue derived its sole related repository `emilyploszaj/emi` from [EMI issue 674](https://github.com/emilyploszaj/emi/issues/674), an interaction report involving XyCraft and EMI. That repository is EMI's, not proof of an XyCraft source. Its two matching assets are `emi-1.1.24+1.21.1+neoforge.jar` and `emi-1.1.23+1.21.1+neoforge.jar`, from [EMI release 1.1.24](https://github.com/emilyploszaj/emi/releases/tag/1.1.24%2B1.21.1) and [EMI release 1.1.23](https://github.com/emilyploszaj/emi/releases/tag/1.1.23%2B1.21.1). **Do not attribute them to XyCraft or fetch them as XyCraft artifacts.** This demonstrates why issue URLs cannot automatically authenticate a record's project.

## Candidate review leads

These original records also lack source links. Their related repositories, target labels and exact-release terms need independent confirmation before any acquisition. The SHA-256 values below are GitHub-reported observations stored in the local discovery receipts, not independently reverified publisher attestations. One representative asset is shown per row; these examples do not select a version.

| Record | Related release lead | Filename and GitHub-reported SHA-256 |
| --- | --- | --- |
| `manifest:000100` Catalogue | [Catalogue v1.21.1-1.11.2](https://github.com/MrCrayfish/Catalogue/releases/tag/v1.21.1-1.11.2) | `catalogue-neoforge-1.21.1-1.11.2-signed.jar` — `b3c958772c61354fccf04b52264f2e398c8bf9a28d192d675bf82359b647ef43` |
| `manifest:000101` Configured | [Configured v1.21.1-2.6.3](https://github.com/MrCrayfish/Configured/releases/tag/v1.21.1-2.6.3) | `configured-neoforge-1.21.1-2.6.3-signed.jar` — `421ffd2604b5487cbdb284d1eb5d1cb8a7d28f3ff84d5b4bda25e0a579282a15` |
| `manifest:000284` MrCrayfish's Furniture Mod: Refurbished | [Refurbished Furniture v1.21.1-1.0.22](https://github.com/MrCrayfish/MrCrayfishFurnitureMod-Refurbished/releases/tag/v1.21.1-1.0.22) | `refurbished_furniture-neoforge-1.21.1-1.0.22-signed.jar` — `953a7840261eb79959769a97caa60cba2ee141700a4cbe208825268327136bdf` |

The saved Refurbished Furniture release excerpt links a CurseForge page for **Framework**, an interacting dependency, so that link alone must not be used as proof of the furniture project's provider identity. Verify a genuine official cross-link separately.

`excluded:000426` Refined Storage 2 has a stronger **provider-linked candidate** lead: the local receipt reports an [attested Modrinth candidate profile](https://api.modrinth.com/v2/project/KDvYkUg3) linking `refinedmods/refinedstorage2`; original list identity is still unconfirmed. The [v2.0.9 release](https://github.com/refinedmods/refinedstorage2/releases/tag/v2.0.9) reports `refinedstorage-neoforge-2.0.9.jar` with SHA-256 `8fa01b25773c1134d47e851b1e4431359f336a0ed07cd249351e719eac393c10`. Its filename does not establish Minecraft 1.21.1: verify an exact provider release/loader label and applicable rights before considering it. Exclusion is unchanged.

## Limits and next review

Only up to two pages of releases and a bounded subset of assets per release were recorded. Reaching the cap, a 301, 403, rate limit, absent digest, empty release page, or unavailable source does not establish that an appropriate artifact does not exist and does not count as multiple negative leads. The local results retain response hashes but not raw GitHub response bytes; re-fetch exact metadata under rate limits if independently reviewable source-byte provenance is required. Confirm the original record-to-project association, exact game/loader metadata, current rights policy and aliases, release/asset terms and provider digest before any separately authorized download. Keep all uncertain records unresolved and preserve list membership.
