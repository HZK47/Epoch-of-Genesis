# Mob Grinding Utils beheading data paths

The unselected official file 6804869 candidate has SHA-256 `9781e7a5cffc53a9b2879160aef0d39a7e416d7f4b5805240ca03eaff5f4ed06`, locally calculated and matched across two official transfers. SHA-1 corroboration is a third-party listing, not an authenticated publisher digest. The project lists All Rights Reserved; redistribution rights and pack selection remain unresolved.

Static inspection found nine JSON files under `data/mob_grinding_utils/recipes/beheading/` and five under `data/mob_grinding_utils/recipe/beheading/`. The nine plural-path files declare `mob_grinding_utils:beheading` and a `neoforge:mod_loaded` condition for `tconstruct`. The [NeoForged 21.0 migration notes](https://github.com/neoforged/websites/blob/main/content/news/21.0release.md) document the vanilla `recipes` to `recipe` rename. Built-in migration, custom loaders, conditions, actual registrations and runtime remain unverified; these paths do not prove missing recipes.

From an activated PowerShell in the project root, reproduce the bounded, rights-aware inspection without executing or extracting the mod:

    $code = @"
    import hashlib,json,sys,zipfile
    from pathlib import Path
    sys.path.insert(0,'tools/agent')
    import artifact_rights,jar_audit
    rid='manifest:001032'
    sha='9781e7a5cffc53a9b2879160aef0d39a7e416d7f4b5805240ca03eaff5f4ed06'
    rows=[]
    for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        rows.extend(json.loads(x) for x in Path('docs/research',name).read_text(encoding='utf-8').splitlines() if x)
    artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},artifact_rights.load_policy(rows))
    p=Path('.cache/mod-research/artifacts/manifest-001032--'+sha+'.jar')
    with p.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('SHA-256 mismatch')
    with zipfile.ZipFile(p) as z:
        infos=z.infolist(); jar_audit.validate_entries(infos)
        old=[i for i in infos if i.filename.startswith('data/mob_grinding_utils/recipes/beheading/') and i.filename.endswith('.json')]
        new=[i for i in infos if i.filename.startswith('data/mob_grinding_utils/recipe/beheading/') and i.filename.endswith('.json')]
        print('plural',len(old),'singular',len(new))
        for i in old:
            d=json.loads(jar_audit.read_limited(z,i,8192))
            print(i.filename,d.get('type'),d.get('neoforge:conditions'))
    "@
    python tools/agent/run_bounded.py --seconds 30 -- python -c $code

Before integration, test the exact selected loader and candidate with and without Tinkers Construct; inspect datapack reload logs and beheading outcomes. This is a future test plan; no game was launched.
