# Non-Modrinth pin licences, 2026-12-16 (PKG-007 second pass)

`tools/pack/rights_jar_license.py` reads only the `license` field of `META-INF/neoforge.mods.toml` in each installed JAR (client install folder) for the 92 CurseForge and direct-URL pins. Output: `docs/evidence/rights-matrix-nonmodrinth.csv`. The value is self-declared by the author, not verified upstream. Rights-held mods are never opened.

- 92 rows: 89 declared, 3 not yet installed (pins added after the client install), 0 held.
- 35 pins declare All Rights Reserved ({'curseforge': 27, 'direct': 8}). They are delivered only as an install-time download from the pinned upstream URL and no JAR is in the project ZIPs, which is the installer-only model of OD-010. This is NOT a licence grant: an owner or legal decision on redistributing and automating downloads of ARR mods is still open.
- The rest declare MIT, LGPL, GPL or similar, which the rights matrix treats as compatible with installer-only delivery.
- Not verified: any permission text beyond the metadata field, and mods that declare nothing.
