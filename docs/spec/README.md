# Civilization, Dimensions & Genesis: build handoff

> **Historical design snapshot — current project: Epochs of Genesis.** Read [owner decisions](../decisions/OWNER_DECISIONS.md) and the [development constitution](../DEVELOPMENT_CONSTITUTION.md) first. OD-001–009 override conflicting fixed-count, client-testing, performance-cut, publication, localization and approval provisions; OD-009 supersedes the second-language portion of OD-008 and requires English only in current scope. Current execution and acceptance criteria are in the updated `csv/plan.csv`, `csv/requirements.csv` and `csv/tests.csv`. Original design text below is retained for provenance.

A NeoForge 1.21.1 modpack of 1,378 mods. This bundle is everything needed to build it. The design was written in a long planning conversation that the builder will not see, so it is all here, in order of authority.

## Read in this order

1. `01 Master specification.md`: the single source of truth. Every decision, rule and number, the order of authority, and the open questions. **It overrides everything else.**
2. `02 Implementation plan.md`: architecture, repository layout, companion mod modules, phases and the rules for whoever builds it.
3. `Requirements and build plan.xlsx` (or the `csv/` copies):
   - **Requirements**: 111 testable requirements with IDs, priorities, the tool that builds each, and acceptance checks.
   - **Decisions**: the owner's own words for each decision; C-rows are Claude's reconciliations to confirm.
   - **Open questions**: 16 questions, each with a proposed default to use until the owner answers.
   - **Design items** (464) and **Spec tables** (984 rows): every labelled item and table row from the two design docs, so nothing in them is lost.
   - Also: Custom content, Config changes, Plan, Tests, Risks, Mod changes and Glossary.
4. `03 Structure doc.md`: the detailed design: eras, systems, realms, colonies, megaprojects and numbers.
5. `04 Pack design doc.md`: the design baseline: area matrix, realms, combat, gadgets, cores and PvP.
6. `Mod manifest.xlsx`: the mod list (Manifest tab; 1,378 rows with role, side and build), plus Excluded (never install) and Reserve (candidates only).
7. `Mod atlas.xlsx`: each mod's features, dependencies and links to other mods.
8. `05 Design review (historical).md`: history only. It is not a specification.

## Rules for the builder

- Do not invent rules, numbers, items or mods. When something is missing, use the open question's proposed default and record that you did.
- Never install a mod from the Excluded list. Run `tools/dependency_audit.py` after every mod-list change (requirement PKG-005).
- Every pack number is a config value, never hard-coded.
- Nothing in these documents was checked in game; everything came from online research. Verify each config key and behaviour on first launch, and fix the documents in the same change when reality differs.
- Work one Plan step at a time. Mark each requirement's Status when its test passes.

## Live versions

The same documents are kept as Claude artifacts; their links are on the README tab of the requirements workbook and in the master specification. This bundle is a snapshot from 13 December 2026.
