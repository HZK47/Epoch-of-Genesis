"""Run project test modules separately with per-module limits and local evidence.

Process isolation does not isolate filesystem or network access used by tests.
"""
import hashlib, json, os, re, subprocess, sys, threading, time, uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_LOG_BYTES=8*1024*1024
NAME=re.compile(r'^test_[A-Za-z0-9_]+\.(?:py|ps1)$')

def atomic_json(path, value):
    temp=path.with_name(path.name+'.tmp')
    temp.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    for attempt in range(8):
        try:os.replace(temp,path);break
        except PermissionError as exc:
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32) or attempt==7:raise
            time.sleep(.15)

def end_job(job):
    # Terminate descendants, then wait for OS process handles to release logs.
    import ctypes
    from ctypes import wintypes
    class Accounting(ctypes.Structure):
        _fields_=[('TotalUserTime',ctypes.c_longlong),('TotalKernelTime',ctypes.c_longlong),
                  ('ThisPeriodTotalUserTime',ctypes.c_longlong),('ThisPeriodTotalKernelTime',ctypes.c_longlong),
                  ('TotalPageFaultCount',wintypes.DWORD),('TotalProcesses',wintypes.DWORD),
                  ('ActiveProcesses',wintypes.DWORD),('TotalTerminatedProcesses',wintypes.DWORD)]
    kernel=job.k
    kernel.TerminateJobObject.argtypes=[wintypes.HANDLE,wintypes.UINT];kernel.TerminateJobObject.restype=wintypes.BOOL
    kernel.QueryInformationJobObject.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.c_void_p];kernel.QueryInformationJobObject.restype=wintypes.BOOL
    if not kernel.TerminateJobObject(job.handle,1):raise OSError(ctypes.get_last_error(),'job_termination_failed')
    deadline=time.monotonic()+10
    while True:
        info=Accounting()
        if not kernel.QueryInformationJobObject(job.handle,1,ctypes.byref(info),ctypes.sizeof(info),None):raise OSError(ctypes.get_last_error(),'job_query_failed')
        if info.ActiveProcesses==0:return
        if time.monotonic()>=deadline:raise TimeoutError('job_termination_timeout')
        time.sleep(.05)

def poll_wait(seconds):
    time.sleep(seconds)

def checked_path(root, path):
    path=Path(path)
    if not path.resolve(strict=False).is_relative_to(root):raise ValueError('path_outside_project')
    for part in (path,*path.parents):
        if part==root:break
        try:info=part.lstat()
        except FileNotFoundError:continue
        if part.is_symlink() or bool(getattr(info,'st_file_attributes',0)&0x400):raise ValueError('unsafe_reparse_path')
    return path

def run_agent_shards(root, python_exec, stop_tree, *, timeout=120, poll_seconds=.1, scope='agent', python_tag=None):
    root=Path(root).resolve(strict=True)
    tests_root=checked_path(root,root/'tests')
    suite=checked_path(root,tests_root/'agent')
    if not suite.is_dir():raise ValueError('invalid_agent_suite')
    if not isinstance(timeout,(float,int)) or isinstance(timeout,bool) or not .1<=timeout<=3600:raise ValueError('invalid_shard_timeout')
    if scope not in ('agent','project'):raise ValueError('invalid_suite_scope')
    if python_tag is not None and (not isinstance(python_tag,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',python_tag)):raise ValueError('invalid_python_tag')
    candidates=[]
    if scope=='agent':
        candidates=[p for p in suite.iterdir() if p.name.startswith('test_') and p.suffix=='.py']
    else:
        def walk_error(error):raise error
        for parent,dirs,files in os.walk(tests_root,followlinks=False,onerror=walk_error):
            for directory in dirs:checked_path(root,Path(parent)/directory)
            for name in files:
                path=Path(parent)/name
                if name.startswith('test_') and path.suffix in ('.py','.ps1'):candidates.append(path)
        plugin=checked_path(root,root/'tools/claude-jdtls-plugin/test_install_jdtls.py')
        if not plugin.is_file():raise ValueError('missing_jdtls_test')
        candidates.append(plugin)
        if not any(path.parent==suite and path.suffix=='.py' for path in candidates):raise ValueError('empty_agent_suite')
    for path in candidates:
        checked_path(root,path)
        if not NAME.fullmatch(path.name) or not path.is_file():raise ValueError('invalid_test_module')
    if not candidates:raise ValueError('empty_agent_suite')
    entries=sorted((path.name if scope=='agent' else path.relative_to(root).as_posix(),path) for path in candidates)
    run_dir=checked_path(root,root/'.cache/toolchain/preflight-test-runs'/uuid.uuid4().hex)
    run_dir.mkdir(parents=True,exist_ok=False)
    checked_path(root,run_dir)
    report_path=run_dir/'summary.json'
    report={'schema':'eog-project-test-shards/v1','state':'running','started_utc':datetime.now(timezone.utc).isoformat(),
            'scope':('tests/agent Python modules' if scope=='agent' else 'test_*.py and test_*.ps1 under tests plus JDT installer test')+'; no filesystem or network isolation',
            'timeout_seconds_per_module':timeout,'module_count':len(entries),'records':[]}
    atomic_json(report_path,report)
    for name,path in entries:
        log=run_dir/(hashlib.sha256(name.encode('utf-8')).hexdigest()[:16]+'-'+path.name+'.log');started=time.monotonic();reason=None;code=None
        report['current_module']=name;atomic_json(report_path,report)
        overflow=threading.Event();pipe_error=threading.Event()
        try:
            checked_path(root,log)
            with log.open('xb') as out:
                kind='powershell' if path.suffix=='.ps1' else 'python'
                if kind=='python':
                    # Isolated interpreter: add only the two checked project
                    # module roots; ignore inherited PYTHONPATH and user site.
                    agent=checked_path(root,root/'tools/agent');toolchain=checked_path(root,root/'tools/toolchain')
                    bootstrap=("import sys,unittest;sys.path[:0]=sys.argv[1:3];"
                               "del sys.argv[1:3];unittest.main(module=None)")
                    command=[str(python_exec),'-I','-B','-c',bootstrap,str(agent),str(toolchain),
                             'discover','-s',str(path.parent),'-p',path.name,'-v']
                else:
                    if os.name!='nt':raise RuntimeError('powershell_tests_require_windows')
                    powershell=Path(os.environ.get('SYSTEMROOT',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
                    command=[str(powershell),'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(path)]
                env={k:v for k,v in os.environ.items() if not k.startswith('EOG_TEST_') and k not in ('PYTHONHOME','PYTHONPATH','PYTHONUSERBASE','PYTHONPYCACHEPREFIX')}
                env.update(EOG_TEST_ROOT=str(root),EOG_TEST_TAG=python_tag or 'eog-py31317',EOG_TEST_ACTIVATOR=str(root/'tools/toolchain/activate-python-local.ps1'),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
                job=None;proc=None;reader=None
                def drain(pipe):
                    saved=0
                    try:
                        while True:
                            data=pipe.read1(65536)
                            if not data:break
                            available=max(0,MAX_LOG_BYTES-saved)
                            if available:
                                part=data[:available];out.write(part);saved+=len(part)
                            if len(data)>available:overflow.set()
                    except (OSError,ValueError):pipe_error.set()
                try:
                    if os.name=='nt':
                        from nvidia_bridge_process import Job
                        bootstrap=("import subprocess,sys; token=sys.stdin.buffer.read(1); "
                                   "token==b'X' or sys.exit(125); "
                                   "sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL))")
                        job=Job()
                        proc=subprocess.Popen([sys._base_executable,'-I','-S','-u','-c',bootstrap,*command],
                            cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW)
                        job.assign(proc)
                        reader=threading.Thread(target=drain,args=(proc.stdout,),daemon=True);reader.start()
                        proc.stdin.write(b'X');proc.stdin.flush();proc.stdin.close()
                    else:
                        proc=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,start_new_session=True)
                        reader=threading.Thread(target=drain,args=(proc.stdout,),daemon=True);reader.start()
                    deadline=started+timeout
                    while proc.poll() is None:
                        if overflow.is_set():reason='output_limit';break
                        if pipe_error.is_set():reason='output_read_error';break
                        if time.monotonic()>=deadline:reason='timeout';break
                        poll_wait(min(poll_seconds,max(0.01,deadline-time.monotonic())))
                    if reason:
                        if job:end_job(job)
                        else:stop_tree(proc)
                        proc.wait(timeout=10)
                    code=proc.returncode
                finally:
                    cleanup_error=None
                    if job:
                        try:end_job(job)
                        except (OSError,TimeoutError) as exc:cleanup_error=exc
                        finally:job.close()
                    if proc is not None and proc.poll() is None:stop_tree(proc)
                    if reader is not None:
                        reader.join(timeout=5)
                        if reader.is_alive():raise RuntimeError('output_reader_did_not_finish')
                    if proc is not None and proc.stdout is not None:proc.stdout.close()
                    if cleanup_error is not None:raise cleanup_error
                if reason is None and overflow.is_set():reason='output_limit'
                if reason is None and pipe_error.is_set():reason='output_read_error'
        except OSError:
            reason='launch_or_log_error'
        raw=log.read_bytes() if log.exists() else b''
        match=list(re.finditer(rb'^Ran (\d+) tests? in [^\r\n]+',raw,re.MULTILINE))
        tests=int(match[-1].group(1)) if path.suffix=='.py' and match else None
        outcomes=list(re.finditer(rb'^(?:OK|FAILED) \(([^)]+)\)',raw,re.MULTILINE))
        details=outcomes[-1].group(1) if outcomes else b''
        skipped_match=re.search(rb'(?:^|, )skipped=(\d+)',details)
        expected_match=re.search(rb'(?:^|, )expected failures=(\d+)',details)
        skipped=int(skipped_match.group(1)) if skipped_match else 0
        expected=int(expected_match.group(1)) if expected_match else 0
        if reason is None:
            if code!=0:reason='no_tests_observed' if tests==0 else 'test_failure'
            elif path.suffix=='.py' and (tests is None or tests==0):reason='no_tests_observed'
            elif skipped or expected:reason='tests_incomplete'
        report['records'].append({'module':name,'kind':'powershell_script' if path.suffix=='.ps1' else 'python_unittest','status':'FAIL' if reason else 'PASS','reason':reason,
             'exit_code':code,'tests_observed':tests,'skipped':skipped,'expected_failures':expected,'duration_seconds':round(time.monotonic()-started,2),
             'log':str(log.relative_to(root)).replace(os.sep,'/')})
        atomic_json(report_path,report)
    report.pop('current_module',None)
    report['state']='completed';report['finished_utc']=datetime.now(timezone.utc).isoformat()
    report['passed']=sum(r['status']=='PASS' for r in report['records'])
    report['failed']=len(report['records'])-report['passed']
    atomic_json(report_path,report)
    return report, report_path
