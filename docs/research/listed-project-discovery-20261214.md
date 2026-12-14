# Main and reserve entries: official provider discovery

This scope covers 50 main-manifest and reserve research records with original direct Modrinth links that had not already received a checksum-linked provider project profile: 46 manifest and 4 reserve. Every link resolved to a provider project ID, all 50 profiles and filtered NeoForge 1.21.1 version lists were obtained, and 133 distinct candidate version dependency-reference sets were matched by provider project and version ID. The pass recorded 233 successful source attempts and findings (50 project profiles, 50 release-list checks and 133 dependency-reference sets).

These are current provider project-level descriptions, side and license declarations, and unselected release/dependency leads. The original source link is the basis for the project association and does not prove historical project identity, ownership decisions, or that any existing candidate JAR has byte identity with any listed release. The provider-filtered versions and SHA-512 fields were not downloaded or verified locally in this pass. A matching filter does not prove loader compatibility or runtime behavior. No candidate is selected, installed or redistributed and no excluded mod status changes.

The workflow reuses the existing bounded provider discovery functions: direct slugs are validated and resolved to provider IDs first, then all six rights-held record IDs, their held project IDs, and known same-hash aliases are filtered before full profile, version or dependency requests. Slugs containing safe internal periods are supported (for example, the Steam n Rails 1.21.1 source link); leading/trailing dots, double dots, path separators and other unsafe characters are rejected before any cache path is formed. All returned provider text and links remain untrusted data. Ineligible, held, empty-source, CurseForge-only and previously profiled records are outside this pass. A zero filtered release count or unavailable endpoint is not a mod-level research failure.

From the repository root with the same project-local cache:

    python tools/agent/run_bounded.py --seconds 360 -- python tools/agent/listed_project_discovery.py --input-root C:/EoG --fetch
    python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/listed_project_discovery.py --input-root C:/EoG --check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_listed_project_discovery.py -v

Fetch requests are individually timeout-bounded, retried at most twice and throttled via the shared provider implementation. The local cache is .cache/mod-research/listed-discovery/. Use --write to regenerate report and batch from cached responses; the report is a timestamped snapshot, not a claim of complete research. Documentation: https://docs.modrinth.com/api/operations/checkprojectvalidity/ and https://docs.modrinth.com/api/operations/getprojects/.
