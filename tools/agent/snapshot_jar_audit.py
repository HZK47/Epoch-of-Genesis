"""Strict static JAR audit of one hash-pinned immutable in-memory snapshot.

Never extracts, executes or loads archive contents. Provider identity and runtime
compatibility are not established. Archives above 128 MiB are deferred.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, io, json, os, re, stat, sys, tomllib, zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights
import jar_audit as strict

CACHE=ROOT/'.cache/mod-research/artifacts'
MAX_SNAPSHOT=128*1024*1024
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
SHA=re.compile(r'^[0-9a-f]{64}$')

def checked_path(value):
    path=Path(value)
    if not path.is_absolute():path=ROOT/path
    try: relative=path.relative_to(ROOT)
    except ValueError:raise ValueError('JAR must be project-local') from None
    if any(x in ('.','..') for x in relative.parts):raise ValueError('Unsafe path component')
    current=ROOT
    for part in relative.parts:
        current=current/part
        if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):
            raise ValueError('Symlink or junction in artifact path')
    cache=CACHE.resolve(strict=True);resolved=path.resolve(strict=True)
    if not resolved.is_relative_to(cache) or not resolved.is_file() or resolved.suffix.lower()!='.jar':
        raise ValueError('JAR must be inside the artifact cache')
    return path,cache

def open_checked(path,cache):
    """Open without following a final reparse point and verify the opened handle path."""
    if os.name=='nt':
        import msvcrt
        from ctypes import wintypes
        dll=ctypes.WinDLL('kernel32',use_last_error=True)
        create=dll.CreateFileW;create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE];create.restype=wintypes.HANDLE
        close=dll.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
        getpath=dll.GetFinalPathNameByHandleW;getpath.argtypes=[wintypes.HANDLE,wintypes.LPWSTR,wintypes.DWORD,wintypes.DWORD];getpath.restype=wintypes.DWORD
        class TagInfo(ctypes.Structure):_fields_=[('attributes',wintypes.DWORD),('tag',wintypes.DWORD)]
        getinfo=dll.GetFileInformationByHandleEx;getinfo.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD];getinfo.restype=wintypes.BOOL
        handle=create(str(path),0x80000000,0x00000001|0x00000002|0x00000004,None,3,0x00200000|0x80,None)
        if handle==ctypes.c_void_p(-1).value:raise OSError(ctypes.get_last_error(),'Cannot open artifact')
        try:
            tag=TagInfo()
            if not getinfo(handle,9,ctypes.byref(tag),ctypes.sizeof(tag)):raise OSError(ctypes.get_last_error(),'Cannot inspect artifact handle')
            if tag.attributes & 0x400:raise ValueError('Artifact is a reparse point')
            buf=ctypes.create_unicode_buffer(32768);size=getpath(handle,buf,len(buf),0)
            if not size or size>=len(buf):raise OSError(ctypes.get_last_error(),'Cannot resolve artifact handle')
            name=buf.value
            if name.startswith('\\\\?\\UNC\\'):name='\\\\'+name[8:]
            elif name.startswith('\\\\?\\'):name=name[4:]
            if not Path(name).resolve(strict=True).is_relative_to(cache):raise ValueError('Opened artifact escaped cache')
            fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY);handle=None
            return os.fdopen(fd,'rb')
        finally:
            if handle is not None:close(handle)
    if not hasattr(os,'O_NOFOLLOW') or not Path('/proc/self/fd').is_dir():
        raise RuntimeError('Secure no-follow handle verification unavailable on this platform')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        actual=Path(os.readlink('/proc/self/fd/'+str(fd))).resolve(strict=True)
        if not actual.is_relative_to(cache):raise ValueError('Opened artifact escaped cache')
        handle=os.fdopen(fd,'rb');fd=None;return handle
    finally:
        if fd is not None:os.close(fd)

def snapshot(value,record_id,expected_sha256):
    # No public opt-out: classify before bounded bytes are copied; all
    # archive parsing happens after the state/metadata locks are released.
    if not isinstance(record_id,str) or not RID.fullmatch(record_id) or not isinstance(expected_sha256,str) or not SHA.fullmatch(expected_sha256):
        raise ValueError('Valid record ID and expected lowercase SHA-256 are required')
    import nemotron_rights_state_gate as state
    import nemotron_rights_prefilter as rights
    with state.hold(wait=30), rights.guarded_metadata(root=ROOT) as gate:
        if gate['statuses'].get(record_id)!='allowed': raise ValueError('Artifact identity is held or unverified')
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=record_id)
        candidate={'record_id':record_id,'sha256':expected_sha256}
        policy=artifact_rights.load_current_policy()
        artifact_rights.assert_allowed(candidate,policy)
        # The path may itself name a held record or same-byte alias. Check its
        # identity before opening, independently of caller-provided identity.
        artifact_rights.assert_named_path_allowed(value,policy)
        expected_name=record_id.replace(':','-')+'--'+expected_sha256+'.jar'
        if Path(value).name != expected_name:
            raise ValueError('Artifact filename must match record ID and expected SHA-256')
        path,cache=checked_path(value)
        with open_checked(path,cache) as f:
            size=os.fstat(f.fileno()).st_size
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode) or size>MAX_SNAPSHOT:raise ValueError('Artifact is not a regular file or exceeds snapshot limit')
            data=f.read(MAX_SNAPSHOT)
            if len(data)!=size or f.read(1):raise ValueError('Artifact changed or exceeds snapshot limit')
        if hashlib.sha256(data).hexdigest()!=expected_sha256:raise ValueError('Snapshot hash mismatch')
        artifact_rights.assert_allowed(candidate,artifact_rights.load_current_policy())
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=record_id)
    return data,path

def inspect(value,record_id,expected_sha256,source_url=None,max_classes=None):
    limit=strict.MAX_CLASSES if max_classes is None else max_classes
    if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=strict.HARD_MAX_CLASSES:raise ValueError('Invalid class scan limit')
    strict.validate_url(source_url)
    data,path=snapshot(value,record_id,expected_sha256)
    findings,errors,counters,indicators={},[],Counter(),defaultdict(list)
    scanned=attempted=skipped=class_bytes=mixin_bytes=mixin_attempted=0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos=archive.infolist();unpacked=strict.validate_entries(infos)
        for info in sorted(infos,key=lambda item:item.filename):
            name=info.filename
            if info.is_dir():continue
            if name in strict.METADATA:
                try:
                    content=strict.read_limited(archive,info,strict.MAX_METADATA)
                    if name.endswith('.toml'):findings[name]=tomllib.loads(content.decode('utf-8-sig'))
                    elif name.endswith('.json'):findings[name]=json.loads(content.decode('utf-8-sig'))
                    else:findings[name]=content.decode('utf-8',errors='replace')
                except (ValueError,UnicodeError,zipfile.BadZipFile,RecursionError) as exc:errors.append({'entry':name,'error':str(exc)})
            if name.endswith('.mixins.json') or name.endswith('.mixin.json'):
                counters['mixin_config_files']+=1
                if mixin_attempted>=strict.MAX_MIXIN_CONFIGS or mixin_bytes+info.file_size>strict.MAX_MIXIN_BYTES:
                    counters['mixin_configs_skipped_due_to_limits']+=1;continue
                mixin_bytes+=info.file_size;mixin_attempted+=1
                try:indicators['mixin_configs'].append({'path':name,'config':json.loads(strict.read_limited(archive,info,strict.MAX_METADATA).decode('utf-8-sig'))})
                except (ValueError,UnicodeError,zipfile.BadZipFile,RecursionError) as exc:errors.append({'entry':name,'error':str(exc)})
            if name.startswith('META-INF/services/'):indicators['services'].append(name)
            if 'accesstransformer' in name.casefold() or name.endswith('.accesswidener'):indicators['access_transformers_or_wideners'].append(name)
            if name.endswith('.jar'):indicators['nested_archives'].append(name)
            if strict.is_native_bundle(name):indicators['uninspected_native_bundles'].append(name)
            if strict.is_uninspected_bulk_data(name):indicators['uninspected_bulk_data'].append(name)
            if name.startswith('assets/'):counters['asset_files']+=1
            if name.startswith('data/'):
                counters['data_files']+=1;parts=name.split('/')
                if len(parts)>3:counters['data_category:'+parts[2]]+=1
            if name.endswith('.class'):
                counters['class_files']+=1
                if attempted>=limit or info.file_size>strict.MAX_CLASS or class_bytes+info.file_size>strict.MAX_CLASS_BYTES:
                    skipped+=1;continue
                attempted+=1;class_bytes+=info.file_size
                try:
                    values=strict.class_utf8(strict.read_limited(archive,info,strict.MAX_CLASS));scanned+=1
                    for category,prefixes in strict.SIGNALS.items():
                        matches=sorted({v[:240] for v in values if any(p in v for p in prefixes)})
                        if matches:
                            counters['bytecode_classes:'+category]+=1
                            if len(indicators['bytecode:'+category])<strict.MAX_EVIDENCE_PER_CATEGORY:
                                indicators['bytecode:'+category].append({'class':name,'references':matches[:5]})
                except (ValueError,zipfile.BadZipFile) as exc:errors.append({'entry':name,'error':str(exc)})
    artifact_rights.assert_allowed({'record_id':record_id,'sha256':expected_sha256},artifact_rights.load_current_policy())
    return {'schema':'eog-static-jar-audit/v1','artifact':{'path':path.relative_to(ROOT).as_posix(),'size_bytes':len(data),'sha256':expected_sha256,'source_url_supplied':source_url,'record_id_supplied':record_id},
      'archive':{'entries':len(infos),'declared_uncompressed_bytes':unpacked,'duplicate_documentation_entries':strict.duplicate_documentation(infos)},
      'loader_metadata':findings,'counts':dict(sorted(counters.items())),'indicators':dict(sorted(indicators.items())),'errors':errors,
      'class_scan':{'attempted':attempted,'scanned':scanned,'skipped_due_to_limits':skipped,'order':'lexicographic archive path','max_classes':limit,'class_bytes_attempted':class_bytes,'max_class_bytes':strict.MAX_CLASS_BYTES},
      'limitations':['Static immutable-snapshot inspection only; no archive contents were extracted or executed.',
       'Supplied source URL and record ID are not independently authenticated or matched to this artifact.',
       'Dependencies are declarations, not resolved compatibility; nested archives and runtime are not inspected.',
       'Lexical constant-pool references do not establish reachable behavior or incompatibility.',
       'Listed native bundles and bulk assets are not read; exact duplicate documentation entries are not read.']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('jar');p.add_argument('--record-id',required=True);p.add_argument('--sha256',required=True);p.add_argument('--source-url');p.add_argument('--max-classes',type=int)
    a=p.parse_args()
    try:result=inspect(a.jar,a.record_id,a.sha256,a.source_url,a.max_classes)
    except TimeoutError as exc:
        if type(exc) is TimeoutError:
            print('ERROR: temporary resource timeout',file=sys.stderr);return 75
        print('ERROR: '+str(exc),file=sys.stderr);return 1
    except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,NotImplementedError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1
    print(json.dumps(result,ensure_ascii=True,sort_keys=True,separators=(',',':'),default=lambda x:x.isoformat() if isinstance(x,(date,datetime,time)) else str(x)));return 0
if __name__=='__main__':raise SystemExit(main())
