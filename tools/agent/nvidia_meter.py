"""Project-wide cooperating NVIDIA agent leases and conservative send metering.

All cooperating clients must use this module. A cutover must first drain older
unmetered clients, then wait 60 seconds. It cannot police outside applications.
"""
import contextlib, datetime, email.utils, hashlib, hmac, json, math, os, secrets, tempfile, threading, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/'.cache/agent/nvidia-private/limits'
AGENTS=16; GLOBAL_STARTS=80; KEY_STARTS=40; WINDOW=60.0; WAIT=120.0
_local=threading.local()
class KeyUnavailable(Exception):pass
class LimitUnavailable(Exception):pass

def safe(path):
    path=Path(path);root=ROOT.resolve(strict=True)
    if not path.resolve(strict=False).is_relative_to(root):raise ValueError('limit_path_outside_project')
    for part in (path,*path.parents):
        if part==ROOT:break
        try:st=part.lstat()
        except FileNotFoundError:continue
        if part.is_symlink() or getattr(st,'st_file_attributes',0)&0x400:raise ValueError('limit_reparse_refused')
    return path

def atomic(path,data):
    safe(path);path.parent.mkdir(parents=True,exist_ok=True);safe(path)
    fd,name=tempfile.mkstemp(prefix='.limit-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        # Windows background scanners can briefly deny atomic replacement.
        # Retry only transient access/sharing failures while the same caller
        # still owns the rate gate; persistent failures remain fail-closed.
        for delay in (0,.05,.1,.2,.4,.8):
            if delay:time.sleep(delay)
            try:os.replace(name,path);break
            except PermissionError as exc:
                if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32):raise
                last=exc
        else:raise last
    finally:
        if os.path.exists(name):os.unlink(name)

def acquire(path,wait):
    import msvcrt
    safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(path)
    f=open(path,'a+b');f.seek(0,2)
    if f.tell()==0:f.write(b'0');f.flush()
    deadline=time.monotonic()+wait
    while True:
        try:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);return f
        except OSError:
            if time.monotonic()>=deadline:f.close();raise TimeoutError('limit_lock_timeout')
            time.sleep(.05)

def release(handle):
    import msvcrt
    try:handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
    finally:handle.close()

class AgentLease:
    """One role slot retained while any already-admitted handler is active."""
    def __init__(self,handle):self.handle=handle;self.mutex=threading.Lock();self.references=1;self.closed=False
    @contextlib.contextmanager
    def borrow(self):
        with self.mutex:
            if self.closed:raise RuntimeError('agent_lease_closed')
            self.references+=1
        try:yield
        finally:self._release_reference()
    def _release_reference(self):
        with self.mutex:
            self.references-=1
            if self.references==0:
                handle=self.handle;self.handle=None;release(handle)
    def finish(self):
        with self.mutex:
            if self.closed:raise RuntimeError('agent_lease_closed')
            self.closed=True
        self._release_reference()

@contextlib.contextmanager
def agent_lease(wait=WAIT):
    """Reserve one cooperating agent slot for the caller role's lifetime."""
    if not isinstance(wait,(int,float)) or not 0<=wait<=WAIT:raise ValueError('invalid_agent_wait')
    if getattr(_local,'agent_depth',0):
        _local.agent_depth+=1
        try:yield _local.agent_token
        finally:_local.agent_depth-=1
        return
    deadline=time.monotonic()+wait;handle=None
    while handle is None:
        for i in range(AGENTS):
            try:handle=acquire(STATE/('agent-%02d.lock'%i),0);break
            except TimeoutError:continue
        if handle is not None:break
        if time.monotonic()>=deadline:raise TimeoutError('agent_slots_busy')
        time.sleep(.05)
    token=AgentLease(handle);_local.agent_depth=1;_local.agent_token=token
    try:yield token
    finally:
        _local.agent_depth=0;_local.agent_token=None;token.finish()

def ledger_paths():return safe(STATE/'actual-starts-v2.json'),safe(STATE/'actual-starts-v2-salt.bin')
def read_state():
    path,saltpath=ledger_paths()
    if not path.exists():
        if saltpath.exists():raise LimitUnavailable('limit_state_missing')
        salt=secrets.token_bytes(32);atomic(saltpath,salt)
        state={'schema':'eog-nvidia-actual-starts/v2','events':[],'cooldowns':{},'pending':None,'recovery_until':None,'last_clock':time.monotonic()}
        atomic(path,json.dumps(state,separators=(',',':')).encode());return state,salt
    if not saltpath.exists():raise LimitUnavailable('limit_salt_missing')
    if path.stat().st_size>256*1024 or saltpath.stat().st_size!=32:raise LimitUnavailable('invalid_limit_state')
    try:
        salt=saltpath.read_bytes();state=json.loads(path.read_text(encoding='utf8'))
        if (not isinstance(state,dict) or set(state)!={'schema','events','cooldowns','pending','recovery_until','last_clock'} or state['schema']!='eog-nvidia-actual-starts/v2' or
            not isinstance(state['events'],list) or len(state['events'])>10000 or not isinstance(state['cooldowns'],dict) or len(state['cooldowns'])>10000 or
            not isinstance(state['last_clock'],(int,float)) or isinstance(state['last_clock'],bool) or not math.isfinite(state['last_clock'])):raise ValueError()
        for row in state['events']:
            if not isinstance(row,list) or len(row)!=2 or not isinstance(row[0],(int,float)) or isinstance(row[0],bool) or not math.isfinite(row[0]) or not isinstance(row[1],str) or len(row[1])!=64 or any(c not in '0123456789abcdef' for c in row[1]):raise ValueError()
        for key,value in state['cooldowns'].items():
            if not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key) or (value is not None and (not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value))):raise ValueError()
        pending=state['pending'];recovery=state['recovery_until']
        if pending is not None and (not isinstance(pending,str) or len(pending)!=64 or any(c not in '0123456789abcdef' for c in pending)):raise ValueError()
        if recovery is not None and (not isinstance(recovery,(int,float)) or isinstance(recovery,bool) or not math.isfinite(recovery)):raise ValueError()
    except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:raise LimitUnavailable('invalid_limit_state') from exc
    return state,salt

def save(state):
    path,_=ledger_paths();atomic(path,json.dumps(state,sort_keys=True,separators=(',',':'),allow_nan=False).encode())

def key_id(salt,key):
    if not isinstance(key,str) or not key:raise ValueError('invalid_key')
    return hmac.new(salt,key.encode('utf8'),hashlib.sha256).hexdigest()

def begin_state(state,now):
    # On process death during an uncommitted send, or clock epoch regression,
    # wait a fresh full window before allowing any more starts.
    if now<state['last_clock'] or (state['pending'] is not None and state['recovery_until'] is None):
        state['recovery_until']=now+WINDOW;state['last_clock']=now;save(state)
    if state['recovery_until'] is not None:
        if now<state['recovery_until']:raise LimitUnavailable('limit_recovery_wait')
        state['pending']=None;state['recovery_until']=None;state['events']=[]
    state['events']=[row for row in state['events'] if now-WINDOW<row[0]<=now]
    state['cooldowns']={key:value for key,value in state['cooldowns'].items() if value is None or value>now}
    state['last_clock']=now

def send(key,before_send,operation,wait=WAIT):
    """Serialize actual first HTTPS send; record its completion conservatively.

    A pending marker is durable before bytes may leave. If killed, subsequent
    senders fail closed for a fresh 60 seconds. Operation is bounded by the
    transport socket timeout and the lock is never held over response reading.
    """
    if not 0<=wait<=WAIT:raise ValueError('invalid_limit_wait')
    deadline=time.monotonic()+wait
    while True:
        handle=acquire(STATE/'actual-starts-v2.lock',min(WAIT,max(0,deadline-time.monotonic())))
        try:
            state,salt=read_state();now=time.monotonic()
            try:begin_state(state,now)
            except LimitUnavailable:
                if time.monotonic()>=deadline:raise
                delay=.2
            else:
                identifier=key_id(salt,key)
                if identifier in state['cooldowns'] or sum(row[1]==identifier for row in state['events'])>=KEY_STARTS:raise KeyUnavailable('key_rate_limited')
                if len(state['events'])>=GLOBAL_STARTS:
                    if time.monotonic()>=deadline:raise LimitUnavailable('global_rate_limited')
                    delay=.2
                else:
                    before_send()
                    state['pending']=identifier;state['recovery_until']=None;state['last_clock']=time.monotonic();save(state)
                    try:return operation()
                    finally:
                        ended=time.monotonic();state['events'].append([ended,identifier]);state['pending']=None;state['last_clock']=ended;save(state)
        finally:release(handle)
        time.sleep(delay)

def defer_key(key,retry_after):
    """Respect Retry-After; without a usable header defer this key 60s."""
    try:
        if retry_after is None:seconds=60.0
        else:
            try:seconds=float(retry_after)
            except (ValueError,TypeError):
                date=email.utils.parsedate_to_datetime(retry_after)
                if date.tzinfo is None:date=date.replace(tzinfo=datetime.timezone.utc)
                seconds=(date-datetime.datetime.now(datetime.timezone.utc)).total_seconds()
            if not math.isfinite(seconds):seconds=None
        if seconds is not None:seconds=max(1.0,seconds)
        if seconds is not None and seconds>86400:seconds=None
    except (ValueError,TypeError,OverflowError):seconds=60.0
    # Retry-After over one day disables that key until explicit recovery; it is never shortened.
    handle=acquire(STATE/'actual-starts-v2.lock',WAIT)
    try:
        state,salt=read_state();now=time.monotonic();identifier=key_id(salt,key)
        if now<state['last_clock']:state['pending']=identifier;state['recovery_until']=now+WINDOW
        previous=state['cooldowns'].get(identifier,0)
        state['cooldowns'][identifier]=None if previous is None or seconds is None else max(previous,now+seconds)
        state['last_clock']=now;save(state)
    finally:release(handle)


