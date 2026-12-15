"""Offline-only prototype for an isolated, rights-guarded NVIDIA bridge opener.

The only command-line mode uses a synthetic in-memory transport, synthetic
credentials and temporary isolated limiter state. There is no live API or source
transmission entry point. Further prompt/source binding and review are required.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, socket, sys, threading
from pathlib import Path
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import github_readme_capture as readme
import nvidia_mcp as bridge

PINNED_BRIDGE_SHA256='257ceb7784a610f9779af638a914b134689c60258a1855263e04289d9851fd5f'
SHA=re.compile(r'^[0-9a-f]{64}$')

class GuardAbort(Exception):
    """Not caught by bridge.query's retry/failover exception clauses."""

def check_guard(guard):
    try:
        result=guard()
        if result is not None and result is not True:raise ValueError('guard_rejected')
    except Exception:
        raise GuardAbort('guard_rejected') from None

class GuardedResponse:
    def __init__(self,response,guard):self.response=response;self.guard=guard;self.entered=None
    def __enter__(self):
        try:self.entered=self.response.__enter__();return self
        except BaseException:
            check_guard(self.guard)
            raise
    def read(self,*args,**kwargs):return self.entered.read(*args,**kwargs)
    def __exit__(self,kind,value,traceback):
        try:return self.response.__exit__(kind,value,traceback)
        finally:check_guard(self.guard)

class GuardedOpener:
    def __init__(self,opener,guard):self.opener=opener;self.guard=guard
    def open(self,*args,**kwargs):
        # query() has already acquired request_slot and reserve_request here.
        check_guard(self.guard)
        try:response=self.opener.open(*args,**kwargs)
        except BaseException:
            check_guard(self.guard)
            raise
        return GuardedResponse(response,self.guard)

def bounded_bytes(path,limit):
    readme.require_project_path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:raise ValueError('invalid_source_object')
    with path.open('rb') as source:raw=source.read(limit+1)
    if len(raw)>limit:raise ValueError('invalid_source_object')
    return raw

def make_readme_guard(rid,receipt_sha):
    """Construct a local fail-closed guard; this function makes no network call.

    It allows only an explicit original GitHub project association, verifies the
    exact receipt/object bytes and current policy before and after object reads,
    and rejects provider-candidate or related-repository identity uncertainty.
    """
    if not isinstance(rid,str) or not readme.RID.fullmatch(rid) or not isinstance(receipt_sha,str) or not SHA.fullmatch(receipt_sha):raise GuardAbort('guard_rejected')
    try:
        item,source=readme.entry(rid)
        if (not isinstance(item,dict) or item.get('source')!=source or not isinstance(source,dict) or source.get('origin')!='original_explicit_github_project'
            or source.get('identity_scope')!='original_link_only'):raise ValueError('ambiguous_source')
        item=json.loads(json.dumps(item,sort_keys=True));source=item['source'];policy=readme.policy_digest()
        if not isinstance(policy,str) or not SHA.fullmatch(policy):raise ValueError('invalid_policy')
        item_sha=hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
        receipt_path=readme.CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')
        def guard():
            readme.guard(item,policy)
            raw=bounded_bytes(receipt_path,16384)
            if hashlib.sha256(raw).hexdigest()!=receipt_sha:raise ValueError('receipt_changed')
            receipt=readme.storage.parse(raw)
            if not isinstance(receipt,dict):raise ValueError('receipt_invalid')
            owner,repo=source['owner'],source['repo']
            expected={'schema':'eog-github-readme-capture/v1','record_id':rid,'name':item.get('name'),
              'original_source_link':item.get('original_source_link'),'source_origin':source['origin'],
              'identity_scope':source['identity_scope'],'repository':owner+'/'+repo,
              'source_url':'https://api.github.com/repos/'+owner+'/'+repo+'/readme',
              'discovery_item_sha256':item_sha,'rights_policy_sha256':policy}
            if any(receipt.get(k)!=v for k,v in expected.items()):raise ValueError('receipt_identity_changed')
            obj_sha=receipt.get('response_sha256')
            if not isinstance(obj_sha,str) or not SHA.fullmatch(obj_sha):raise ValueError('response_invalid')
            readme.guard(item,policy)  # Policy before opening the retained source object.
            obj=bounded_bytes(readme.CACHE/'objects'/obj_sha[:2]/(obj_sha+'.json'),readme.LIMIT)
            if hashlib.sha256(obj).hexdigest()!=obj_sha or type(receipt.get('size_bytes')) is not int or receipt['size_bytes']!=len(obj):raise ValueError('response_changed')
            if readme.validate_readme(obj)!=receipt.get('readme_name'):raise ValueError('readme_identity_changed')
            readme.guard(item,policy)
        check_guard(guard)
        return guard
    except GuardAbort:raise
    except Exception:raise GuardAbort('guard_rejected') from None

def bridge_contract():
    path=Path(bridge.__file__).resolve();readme.require_project_path(path)
    raw=bounded_bytes(path,1024*1024)
    if (hashlib.sha256(raw).hexdigest()!=PINNED_BRIDGE_SHA256 or bridge.MAX_TASKS!=8 or bridge.MAX_RPM!=40 or
        bridge.URL!='https://integrate.api.nvidia.com/v1/chat/completions' or
        bridge.MODEL!='nvidia/nemotron-3-ultra-550b-a55b'):
        raise ValueError('bridge_contract_changed')

def offline_fixture(state_dir,scenario):
    """Exercise the actual bridge query and gates with a socket-disabled fake opener."""
    allowed={'success','failover','change_after_slot_wait','change_after_rate_wait','change_on_http_error','change_during_body','guard_exception'}
    if scenario not in allowed:raise ValueError('invalid_fixture')
    state_dir=Path(state_dir).resolve();readme.require_project_path(state_dir)
    if __name__!='__main__' or not state_dir.is_relative_to((ROOT/'.tmp').resolve()) or threading.active_count()!=1:raise ValueError('fixture_not_isolated')
    bridge_contract();state_dir.mkdir(parents=True,exist_ok=True);original_state=bridge.STATE;bridge.STATE=state_dir
    # This worker is explicitly offline even if the bridge implementation regresses.
    def deny_network(*args,**kwargs):raise RuntimeError('offline_fixture_network_forbidden')
    original_socket=socket.socket;original_connection=socket.create_connection
    socket.socket=deny_network;socket.create_connection=deny_network
    state={'policy':'allowed','identity':'original','opens':0,'guards':0,'guard_reservations':[],'open_reservations':[]}
    def reservations():
        path=state_dir/'requests.json'
        return len(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else 0
    def guard():
        state['guards']+=1
        state['guard_reservations'].append(reservations())
        if scenario=='guard_exception':raise OSError('synthetic guard error')
        return state['policy']=='allowed' and state['identity']=='original'
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def read(self,n):
            if scenario=='change_during_body':state['identity']='changed'
            return json.dumps({'choices':[{'message':{'content':'fixture'},'finish_reason':'stop'}]}).encode()
    class FakeTransport:
        def open(self,request,timeout):
            state['opens']+=1
            state['open_reservations'].append(reservations())
            if scenario=='change_on_http_error':state['policy']='held'
            if scenario in ('failover','change_on_http_error') and state['opens']==1:raise HTTPError(bridge.URL,503,'fixture',{},None)
            return Response()
    original_factory=bridge.urllib.request.build_opener;original_reserve=bridge.reserve_request;original_slot=bridge.request_slot
    def factory(*handlers):
        if len(handlers)!=2 or not isinstance(handlers[0],bridge.urllib.request.ProxyHandler) or not isinstance(handlers[1],bridge.NoRedirect):raise RuntimeError('unexpected_bridge_contract')
        return GuardedOpener(FakeTransport(),guard)
    def reserve_then_change():original_reserve();state['policy']='held'
    @contextlib.contextmanager
    def slot_then_change():
        with original_slot():
            state['identity']='changed'
            yield
    try:
        bridge.urllib.request.build_opener=factory
        if scenario=='change_after_rate_wait':bridge.reserve_request=reserve_then_change
        if scenario=='change_after_slot_wait':bridge.request_slot=slot_then_change
        try:
            result=bridge.query({'id':'offline-fixture','prompt':'synthetic fixture only','max_tokens':128},['fixture-key-one','fixture-key-two'])
            outcome='ok' if result.get('ok') else 'all_keys_failed'
        except GuardAbort:outcome='guard_rejected'
    finally:
        bridge.urllib.request.build_opener=original_factory;bridge.reserve_request=original_reserve;bridge.request_slot=original_slot
        socket.socket=original_socket;socket.create_connection=original_connection;bridge.STATE=original_state
    rate_path=state_dir/'requests.json'
    total_reservations=len(json.loads(rate_path.read_text(encoding='utf-8'))) if rate_path.exists() else 0
    return {'status':outcome,'opens':state['opens'],'guard_checks':state['guards'],'rate_reservations':total_reservations,
            'guard_reservations':state['guard_reservations'],'open_reservations':state['open_reservations'],
            'synthetic_only':True,'live_network_disabled':True}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline-fixture',required=True);parser.add_argument('--state-dir',required=True)
    args=parser.parse_args()
    try:print(json.dumps(offline_fixture(args.state_dir,args.offline_fixture),sort_keys=True));return 0
    except (OSError,ValueError,TypeError,RuntimeError) as exc:
        print(json.dumps({'status':'fixture_error','category':type(exc).__name__}));return 1
if __name__=='__main__':raise SystemExit(main())
