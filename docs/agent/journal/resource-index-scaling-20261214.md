# Resource overlap index scaling checkpoint

Base: 33edb2f; isolated worktree task/resource-scaling-20261214. No mod code was executed.

The prior scanner counted every ZIP entry and retained 1,380,306 eligible resource paths in Python memory for 1,724 available artifacts (2,011,475 total ZIP entries). Five additional catalog artifacts were rights-held. Its 2,050,000-entry cap left only 38,525 entries of aggregate headroom.

The revised scanner stores candidate paths in a project-local temporary SQLite database, streams path groups in the existing deterministic data-first allocation order, and bounds the archive count at 4,000,000 entries and the database at 2 GiB. SQLite journal mode is OFF, temporary storage is MEMORY, the database cache is limited to 32 MiB and the selection query uses primary-key order without a temporary sort. A unique temporary subdirectory under .tmp avoids concurrent-run collisions; it is closed and removed on normal completion or exceptions. Abrupt process termination can leave an orphaned project-local temporary directory requiring later inspection and cleanup. A database/storage error prints INCOMPLETE, returns nonzero, and does not overwrite an older report; an old report must never be treated as the result of the failed run.

Using the base catalog and the cached JARs in C:\EoG, the baseline and revised scanners produced 32,962 report lines; all rows match byte-for-byte after accounting only for the intentionally modified summary limit fields. The original completed in 32.33 s with 674,680,832-byte peak working set; the revised scan completed in 32.97 s with 181,280,768-byte peak working set and a 116,637,696-byte temporary index. These are single-run Windows measurements, not performance guarantees. The original report SHA-256 was 701510477f3733025efa232c49251873dfa978619404e1157fc21dc908f93811; the revised report SHA-256 was 2367b2ccb19a7655410821e001a2084de84f4a5301079aa79f3bf469ec2ddfdd.

Validation from this worktree, all via tools/agent/run_bounded.py:

- --seconds 300 -- python -m unittest discover -s tests/jar_audit: 100 tests passed.
- --seconds 120 -- python -m unittest discover -s tests/agent -p test_artifact_rights.py: seven tests passed, including rights-held same-hash aliases.
- The full cached baseline passed an actual --check against a local reference with only the two documented limit fields updated; the check completed in 32.73 s.
- Project-local one-off comparison harnesses remain at .tmp/resource-benchmark.py and .tmp/resource-real-check.py. Measurements used the catalog at base 33edb2f and artifact cache rooted at C:\EoG; the normal CLI uses the current checkout and its own cache.

The committed overlap report must be regenerated after integration because its summary contains the old limits. The change increases ZIP-entry headroom; it does not establish complete coverage for future catalogs. Existing 704 MiB resource-byte and 100,000-read budgets are unchanged. New earlier-sorted data paths or participants can displace previously hashed resources; skipped reads are explicit and set scan_incomplete. Two JSON shapes remained unknown and five rights holds remained in the baseline; neither was resolved here. The separate Mixin target scanner also has independent ZIP, archive-byte and other limits. Memory used by the returned overlap records is still input-dependent and is not constrained by the 2 GiB database cap. No runtime compatibility conclusion follows.
