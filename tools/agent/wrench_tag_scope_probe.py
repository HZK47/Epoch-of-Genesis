"""Inspect exact cached candidate contributions to Create's wrench-pickup tag.

This snapshot checks pinned candidate archives only. It cannot resolve other
packs, nested tag expansion, registry presence, conditions or runtime order.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/research/wrench-tag-snapshot-evidence.json'
TAG = 'data/create/tags/block/wrench_pickup.json'
STORAGE_TAGS = ('data/fxntstorage/tags/block/storage_box.json', 'data/fxntstorage/tags/block/simple_storage_box.json')
PINNED = (
 ('manifest:000148','192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7'),
 ('manifest:000236','af0264e8ba44b77744d9a6173b79fcc39758c5b975fbb377d4000e85bfcd2c8f'),
 ('manifest:000327','fc824a91cfe22e137c9014ed608ee9bf35f16490d2162b687666332c6eb3a555'),
 ('manifest:000594','38f4fa53e8da9e3d67aa5f54f98fd7c83cb342f0463ce5c63a6864229c88efa8'),
 ('manifest:000954','9dcdc53c9276dafb560a0127fb233105c7f529d1bc272f1fb95708da6f872318'),
 ('manifest:001006','d3f7f2384e8327c81671f2d48df15a0bba98ef04b727a430079cfc9145a7a379'),
 ('manifest:001009','37cfe32ca602a37bd21307e6f456a35788c30315722f14e07326ff555d188fc0'),
 ('manifest:001043','51e82887cf9b09654e3e34b230e8ff5532db624a9dd1f5c7dfa01c4841b7ffef'),
 ('manifest:001052','87a303f6d47b6f9e3bec2f6acb3cc23fd7ee78963cf439255c5aad6665a08e1a'),
 ('manifest:001057','36a1cf8eaef08254085f9190b6a3130dd787747ee30fb8eeb606d6a6e0f9bf4f'),
 ('manifest:001172','b62397bb7d8cadf5bf34b4b57b45ac1fab055f5cf4e3f13559746508fc856606'),
 ('reserve:000064','1caf18aa7b8385ac83d4d700f7d48cc1c3aeed321550a7204cb80a1493c1809a'),
 ('reserve:000102','8c0c86a75aa082fd603eb61dfdc72d028b01b1a7bdad377ed2de64ace95b5622'),
)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect(input_root):
    root = input_root.resolve(strict=True)
    if not (root == ROOT or (ROOT.is_relative_to(root) and (root / '.git').is_dir())):
        raise ValueError('Input root must be project root or containing worktree root')
    sys.path.insert(0, str(ROOT / 'tools/agent'))
    import artifact_rights
    import jar_audit
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    catalog_path = root / 'docs/research/artifact-catalog.jsonl'
    if catalog_path.stat().st_size > artifact_rights.MAX_CATALOG_BYTES:
        raise ValueError('Catalog too large')
    rows = [json.loads(line, object_pairs_hook=artifact_rights.unique_pairs) for line in catalog_path.read_text(encoding='utf-8').splitlines() if line]
    if len(rows) > artifact_rights.MAX_CATALOG_ROWS:
        raise ValueError('Catalog row limit exceeded')
    policy = artifact_rights.load_policy_with_backlog(rows)
    by_key = {(r['record_id'],r['sha256']):r for r in rows}
    if len(by_key) != len(rows):
        raise ValueError('Duplicate catalog identity')
    cache = (root / '.cache/mod-research/artifacts').resolve(strict=True)
    result = []
    for rid, sha in PINNED:
        r = by_key[(rid,sha)];artifact_rights.assert_allowed(r,policy)
        archive = (root / r['path']).resolve(strict=True)
        if not archive.is_relative_to(cache):
            raise ValueError('Candidate outside artifact cache')
        before = archive.stat()
        if before.st_size > jar_audit.MAX_ARCHIVE or digest(archive) != sha:
            raise ValueError('Artifact hash or size invalid')
        observed = []
        with zipfile.ZipFile(archive) as z:
            jar_audit.validate_entries(z.infolist())
            for name in ((TAG,) + STORAGE_TAGS if rid == 'manifest:000954' else (TAG,)):
                raw = jar_audit.read_limited(z, z.getinfo(name), 1_000_000)
                value = json.loads(raw.decode('utf-8'), object_pairs_hook=artifact_rights.unique_pairs,
                                   parse_constant=lambda x: (_ for _ in ()).throw(ValueError('non-finite JSON')))
                if not isinstance(value,dict):
                    raise ValueError('Unexpected tag JSON')
                values = value.get('values')
                if not isinstance(values,list) or len(values) > 256 or not isinstance(value.get('replace',False),bool):
                    raise ValueError('Unexpected tag JSON')
                for item in values:
                    if not (isinstance(item,str) or (isinstance(item,dict) and isinstance(item.get('id'),str))):
                        raise ValueError('Unsupported tag value')
                observed.append({'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'replace':value.get('replace',False),'values':values,
                                 'other_root_keys':sorted(set(value) - {'values','replace'})})
        after = archive.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or digest(archive)!=sha:
            raise ValueError('Archive changed during inspection')
        result.append({'record_id':rid,'sha256':sha,'source_url':r['source_url'],'tags':observed})
    def ids(tag):
        return [x if isinstance(x,str) else x['id'] for x in tag['values']]
    direct = [[r['record_id'],v] for r in result for v in ids(r['tags'][0]) if v.startswith('sophisticatedstorage:') or v.startswith('#sophisticatedstorage:')]
    nested = [[r['record_id'],v] for r in result for v in ids(r['tags'][0]) if v.startswith('#')]
    storage = next(r for r in result if r['record_id']=='manifest:000954')
    if direct or not {'#fxntstorage:storage_box','#fxntstorage:simple_storage_box'}.issubset(set(ids(storage['tags'][0]))):
        raise ValueError('Expected pinned direct tag anchors changed')
    return {'schema':'eog-wrench-tag-snapshot/v1','source_checkpoint':'cebdf6ef6b23ae657d850fc5091c243986ffdb9ed2716b9fd1291e5487099116',
            'pinned_candidate_count':len(result),'direct_sophisticatedstorage_entries':direct,'nested_tag_references':nested,'candidates':result,
            'probe_sha256_lf':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),
            'scope':'Only the 13 pinned candidate files indexed at the source checkpoint. No selected pack, other providers, dynamic data, namespace expansion, conditions, tag merge order or runtime membership is established; reserve candidates remain reserve.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
    try:
        result=inspect(a.input_root)
        if a.write:
            OUT.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n');print('Wrote pinned wrench tag snapshot.')
        elif json.loads(OUT.read_text(encoding='utf-8'))==result:
            print('Pinned wrench tag snapshot reproduced.')
        else:raise ValueError('Snapshot differs')
        return 0
    except (ValueError,KeyError,TypeError,OSError,UnicodeError,zipfile.BadZipFile) as exc:
        print('ERROR:',str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
