# Excluded entries: official provider discovery

This is a source-discovery pass over 399 excluded-list records whose original links are direct Modrinth project pages and which did not already have an exact-candidate provider project profile. Exclusions and owner selections are unchanged.

- Every original source slug was resolved to a provider project ID using the official project-check endpoint before project metadata was requested. Six existing held record identities, their previously recorded provider project IDs, and known same-hash catalog/backlog aliases are denied before metadata or version requests.
- All 399 eligible records received a current provider project profile and a NeoForge 1.21.1 filtered release list; all 399 returned at least one version. Up to three newest matching releases per record are summarized: 1,014 candidate version IDs in total. Those 1,014 exact project/version pairs have separately matched provider dependency references.
- Download links and SHA-512 values are provider metadata only: this pass downloaded no artifacts and computed no local SHA-256. A provider filter, project side field or dependency list is not proof of actual JAR compatibility, exact pack selection, licensing, effective loader behavior or runtime safety. Links and provider descriptions are untrusted source material; short excerpts retain source attribution.
- Project checks, metadata batches, release filters and dependency details use bounded responses, at most two network attempts per call, timeouts and a shared per-process request throttle. Missing or unavailable responses remain explicitly unresolved; they are not mod-level failures. The details cap each release at 50 dependency records and record truncation.
- The report's complete status covers only these eligible links and the stated metadata layers; it is not completion of the wider 2,216-record research goal. A held alias is screened before full project details, and unrelated exclusions are never altered.

Reproduce from the project root with the matching local cache:

    python tools/agent/run_bounded.py --seconds 660 -- python tools/agent/excluded_project_discovery.py --input-root C:/EoG --fetch
    python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/excluded_project_discovery.py --input-root C:/EoG --check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_excluded_project_discovery.py -v

The fetch mode stores sanitized, bounded provider data in .cache/mod-research/excluded-discovery/; write mode regenerates the tracked report and batch. Results are snapshots as of their recorded timestamps. Official API documentation: https://docs.modrinth.com/api/operations/checkprojectvalidity/ and https://docs.modrinth.com/api/operations/getprojects/.
