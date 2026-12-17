from pathlib import Path
from private_permissions import owner_private
from scripts.windows_scope_plan import guarded, read_object, install_scope_flags
from server import scoped_network
import ipaddress, os, sys, subprocess

def choices(rows, port, *, admin=False):
    from scripts.launch_windows import select_lan, valid_tv_port
    result=[]
    for row in rows:
        try:
            ip,cidr,alias=select_lan(rows,row['Address'])
            _,network=scoped_network(ip,cidr)
            if network.prefixlen>30 or ipaddress.ip_address(ip) in (network.network_address,network.broadcast_address):
                continue
            if not alias or row.get('Interface')!=alias or len(alias)>128 or any(c in '*?[]' or not c.isprintable() for c in alias):
                continue
            item=dict(ip=ip,cidr=cidr,interface=alias,port=8781 if admin else valid_tv_port(port))
            if item not in result:result.append(item)
        except (ValueError,KeyError,TypeError):
            continue
    return result[:16]

def files(data):
    if not owner_private(guarded(data)):raise ValueError('Private storage required')
    prefs=data/'tray-settings.json'
    settings=read_object(prefs) if os.path.lexists(prefs) else {}
    flags=install_scope_flags(data)
    if flags is None:
        settings.update(shareTvRequested=False,adminLanRequested=False,wallboardLanRequested=False)
    directory=data/'network-tls'
    if os.path.lexists(directory) and not owner_private(guarded(directory)):raise ValueError('Private network folder required')
    path=directory/'scopes.json'
    config=read_object(path) if os.path.lexists(path) else {}
    if not set(config)<={'admin','wallboard'}:raise ValueError('Unexpected scopes')
    return prefs,settings,path,config

import json
import threading
import datetime

EVENTS={40:'verified',41:'missing',42:'approval-needed',43:'policy-denied',44:'unqueryable',45:'mismatch',46:'adapter-changed',47:'cancelled',48:'settings-unavailable',49:'uac-requested'}

def log(data,code):
    try:
        from scripts.launch_windows import write_state
        if not owner_private(guarded(data)):return
        path=data/'tv-verification.json'
        history=read_object(path).get('events',[]) if os.path.lexists(path) else []
        if not isinstance(history,list):history=[]
        events=[row for row in history if isinstance(row,dict) and set(row)=={'utc','event'} and
                row.get('event') in EVENTS.values() and type(row.get('utc')) is int][-31:]
        events.append(dict(utc=int(datetime.datetime.now(datetime.timezone.utc).timestamp()),event=EVENTS[code]))
        write_state(path,{'events':events})
    except (OSError,ValueError,TypeError,KeyError):pass

class VerificationError(ValueError):
    def __init__(self,code):
        self.code=code
        super().__init__(EVENTS[code])

class TvVerification:
    def __init__(self,data,*,admin=False):
        self.admin=admin
        self.data=data
        self.process=None
        self.item=None
        self.failure=None
    def failure_code(self,code):
        self.failure=code
        log(self.data,code)
        raise VerificationError(code)
    def close(self):
        p=self.process
        self.process=None
        if p is None:return
        try:
            p.stdin.close()
            p.wait(timeout=2)
        except (OSError,subprocess.SubprocessError):
            try:p.kill()
            except OSError:pass
        finally:p.stdout.close()
    def once(self,item,mode):
        from scripts import launch_windows as w
        helper=w.ROOT/'RadioValleyTvPolicy.exe'
        program=Path(sys.executable).resolve()
        if program!=w.ROOT/'runtime'/'python.exe' or not program.is_file() or not guarded(helper).is_file():
            self.failure_code(44)
        try:
            p=subprocess.run([str(helper),mode],input=json.dumps(item,ensure_ascii=True).encode('ascii')+b'\n',
                cwd=w.ROOT,capture_output=True,timeout=180 if mode in ('--approve','--remove-tv') else 45,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.SubprocessError):
            self.failure_code(44)
        lines=p.stdout.splitlines()
        if mode in ('--approve','--remove-tv') and lines[:1]==[b'49']:
            log(self.data,49)
            lines=lines[1:]
        if p.returncode not in range(40,49) or lines!=[str(p.returncode).encode('ascii')]:
            self.failure_code(44)
        return p.returncode

    def check_tv(self,item,consent):
        if self.item is not None and (self.item!=item or consent):self.failure_code(45)
        if self.item is None:
            result=self.once(item,'--approve' if consent else '--check')
            if result==42 and not consent:
                # Resume only the exact saved owner scope, never bootstrap from a display name.
                prefs,_,_,config=files(self.data)
                saved=config.get('wallboard')
                if saved!={k:item[k] for k in ('ip','cidr','interface')}:self.failure_code(42)
                result=self.once(item,'--monitor')
                if result==44:result=42
            if result!=40:self.failure_code(result)
            self.item=dict(item)
            log(self.data,40)
        else:
            result=self.once(item,'--monitor')
            if result!=40:self.failure_code(result)

    def check(self,item,*,consent=False):
        from scripts import launch_windows as w
        if self.failure:raise VerificationError(self.failure)
        if not self.admin:return self.check_tv(item,consent)
        first=self.process is None
        if first:
            program=Path(sys.executable).resolve()
            helper=w.ROOT/'RadioValleyTvPolicy.exe'
            if program!=w.ROOT/'runtime'/'python.exe' or not program.is_file() or not guarded(helper).is_file():
                self.failure_code(44)
            self.item=dict(item)
            try:
                self.process=subprocess.Popen([str(helper),('--admin-' if self.admin else '--')+('approve' if consent else 'check')],
                    cwd=w.ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except OSError:self.failure_code(44)
        elif item!=self.item or consent:self.failure_code(45)
        p=self.process
        def expire():
            try:p.kill()
            except OSError:pass
        timeout=threading.Timer(180 if consent else 65,expire)
        timeout.daemon=True
        timeout.start()
        try:
            p.stdin.write((json.dumps(item,ensure_ascii=True).encode('ascii') if first else b'check')+b'\n')
            p.stdin.flush()
            raw=p.stdout.readline(8)
            if consent and raw in (b'49\r\n',b'49\n'):
                log(self.data,49)
                raw=p.stdout.readline(8)
            if raw not in tuple((str(code)+end).encode('ascii') for code in range(40,49) for end in ('\n','\r\n')):
                self.failure_code(44)
            code=int(raw)
            if code!=40:self.failure_code(code)
            if p.poll() is not None:self.failure_code(44)
            if first:log(self.data,40)
        except OSError:self.failure_code(44)
        finally:timeout.cancel()

def approve(data,verification,raw):
    from scripts import launch_windows as w
    if len(raw)>4096 or not w.valid_owner(data):raise VerificationError(48)
    record=json.loads(raw.decode('utf-8'))
    if not isinstance(record,dict) or set(record)!={'choice','approved'} or record['approved'] is not True:
        raise VerificationError(47)
    item=record['choice']
    prefs,settings,path,config=files(data)
    role='admin' if verification.admin else 'wallboard'
    prior=config.get(role,{})
    if 'host' in prior and not (verification.admin and 'fingerprint' in prior):raise VerificationError(45)
    def matches():
        return item in choices(w.load_networks(),w.tv_preference(w.read_preference(data)),admin=verification.admin)
    if not matches():raise VerificationError(46)
    if not verification.admin and prior and prior!={k:item[k] for k in ('ip','cidr','interface')}:
        raise VerificationError(46)
    if not path.parent.exists():
        path.parent.mkdir(mode=0o777 if os.name=="nt" else 0o700)
    if not owner_private(guarded(path.parent)):raise VerificationError(48)
    if verification.admin:
        from scripts.admin_https import prepare_pair
        pin=prepare_pair(path.parent,item['ip'],prior)
    pending=path.with_name('pending-tv.json')
    if not verification.admin:
        # Cleanup only. The launcher never treats a pending choice as a verified scope.
        if os.path.lexists(pending) and read_object(pending)!=item:raise VerificationError(46)
        w.write_state(pending,item)
        if read_object(pending)!=item:raise VerificationError(48)
    try:verification.check(item,consent=True)
    except VerificationError as error:
        if not verification.admin and error.code in (42,43,45,47):pending.unlink(missing_ok=True)
        raise
    if not matches():raise VerificationError(46)
    if files(data)!=(prefs,settings,path,config):raise VerificationError(48)
    path.parent.mkdir(mode=0o700,exist_ok=True)
    if not owner_private(guarded(path.parent)):raise VerificationError(48)
    config[role]={key:item[key] for key in ('ip','cidr','interface')}
    if verification.admin:config[role].update(host=item['ip'],fingerprint=pin)
    settings[role+'LanRequested']=True
    w.write_state(path,config)
    if read_object(path)!=config:raise VerificationError(48)
    w.write_state(prefs,settings)
    if read_object(prefs)!=settings:raise VerificationError(48)
    if not verification.admin:pending.unlink(missing_ok=True)

def retire_tv(data,port=None):
    from scripts import launch_windows as w
    prefs,settings,path,config=files(data)
    saved=config.get('wallboard')
    old=w.tv_preference(w.read_preference(data))
    pending=path.with_name('pending-tv.json')
    if os.path.lexists(pending):
        choice=read_object(pending)
        if set(choice)!={'ip','cidr','interface','port'} or choice.pop('port')!=old:return 48
        if saved is not None and choice!=saved:return 48
        saved=choice
    if port is not None:
        if port==old or not w.valid_owner(data):return 48
        import socket
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            sock.bind((w.LOOPBACK,w.valid_tv_port(port)))
    if saved is not None:
        if not isinstance(saved,dict) or set(saved)!={'ip','cidr','interface'}:return 5
        verifier=TvVerification(data)
        result=verifier.once(dict(saved,port=old),'--remove-tv')
        if result!=40:return result
        if files(data)!=(prefs,settings,path,config) or w.tv_preference(w.read_preference(data))!=old:return 48
        config.pop('wallboard',None)
        w.write_state(path,config)
        if read_object(path)!=config:return 48
        pending.unlink(missing_ok=True)
    settings['wallboardLanRequested']=False
    w.write_state(prefs,settings)
    if read_object(prefs)!=settings:return 48
    if port is not None:
        w.write_state(data/'launcher-state.json',w.loopback_preference(port))
        if w.tv_preference(w.read_preference(data))!=port:return 48
    return 0

def run(action,data):
    import json
    from scripts import launch_windows as w
    if not w.valid_owner(data):return 3
    prefs,settings,path,config=files(data)
    admin=action.startswith('admin-')
    role='admin' if admin else 'wallboard'
    action=action.removeprefix('admin-')
    if action=='local':
        settings[role+'LanRequested']=False
        w.write_state(prefs,settings)
        return 0 if read_object(prefs)==settings else 3
    if action=='list':
        if 'host' in config.get(role,{}) and not (admin and 'fingerprint' in config[role]):return 5
        print(json.dumps({'choices':choices(w.load_networks(),w.tv_preference(w.read_preference(data)),admin=admin)},ensure_ascii=True))
        return 0
    return 3
