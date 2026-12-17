"""Radio Valley managed go2rtc: only an approved, hardened distribution can run."""
from base64 import b64encode
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection, HTTPException
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import RLock
from time import monotonic, sleep
from urllib.parse import unquote_to_bytes, urlencode, urlsplit

from private_permissions import owner_private

ROOT=Path(__file__).resolve().parent
# Release builds may add frozen, platform-specific digests ONLY after review of the
# hardened go2rtc source, private endpoint smoke tests, and native release binaries.
# Upstream stock v1.10.0 is deliberately NOT allowed: it follows RTSP redirects.
HARDENED_DIGESTS={('win32', 'amd64'): '6229966503bc9c1037ab6a3a52e13b2ceb295466a5ebc06aade03b1c7257635f'}
BUILD_VERSION='1.10.0-rvl.1'
OFF={'enabled':False,'streams':{}}
MAX_SLOTS=18
PRIVATE=tuple(ipaddress.IPv4Network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
PERCENT=re.compile(r'%(?![0-9a-fA-F]{2})')
ROLE='rvl-local'
MP4_PATH='/api/stream.mp4'


def camera_url(value):
    if not isinstance(value,str) or not 1<=len(value)<=1024 or not value.isascii():
        raise ValueError('Enter a camera RTSP URL with a private IPv4 address.')
    if any(ord(c)<=32 or ord(c)>=127 or c in '\\<>"`{}' for c in value) or PERCENT.search(value) or '#' in value:
        raise ValueError('The camera URL contains unsupported characters.')
    decoded=unquote_to_bytes(value)
    if any(c<=32 or c==127 for c in decoded) or b'${' in decoded or b'\\' in decoded:
        raise ValueError('The camera URL contains unsupported characters.')
    try:
        u=urlsplit(value)
        if u.scheme!='rtsp' or not value.startswith('rtsp://') or not u.hostname or not u.path.startswith('/'):
            raise ValueError()
        ip=ipaddress.IPv4Address(u.hostname)
        if not any(ip in net for net in PRIVATE) or u.hostname!=str(ip):
            raise ValueError()
        if u.port not in (None,554,8554):
            raise ValueError()
        if not re.fullmatch(r'[0-9.]+(?::(?:554|8554))?',u.netloc.rsplit('@',1)[-1]) or u.netloc.count('@')>1:
            raise ValueError()
    except (ValueError,TypeError):
        raise ValueError('Use a private IPv4 RTSP camera or NVR URL on port 554 or 8554.') from None
    return value


def saved_config(value, limit=MAX_SLOTS):
    if not isinstance(value,dict) or set(value)!={'enabled','streams'} or type(value['enabled']) is not bool or not isinstance(value['streams'],dict):
        raise ValueError('Invalid camera relay settings.')
    streams={}
    if len(value['streams'])>limit:
        raise ValueError('Too many camera streams.')
    for key,val in value['streams'].items():
        if not isinstance(key,str) or not re.fullmatch(r'[1-9]|1[0-8]',key) or int(key)>limit:
            raise ValueError('Invalid camera slot.')
        streams[key]=camera_url(val)
    if value['enabled'] and not streams:
        raise ValueError('Add at least one camera RTSP URL or choose No.')
    return {'enabled':value['enabled'],'streams':streams}


def draft_config(saved,draft,limit=MAX_SLOTS):
    old=saved_config(saved,limit)
    if not isinstance(draft,dict) or set(draft)!={'enabled','streams'} or type(draft['enabled']) is not bool or not isinstance(draft['streams'],list) or len(draft['streams'])>limit:
        raise ValueError('Invalid camera relay settings.')
    if not draft['enabled'] and draft['streams']:
        raise ValueError('A disabled relay must not submit new camera addresses.')
    streams=old['streams']
    seen=set()
    for row in draft['streams']:
        if not isinstance(row,dict) or set(row)!={'slot','url'} or type(row['slot']) is not int or not 1<=row['slot']<=limit:
            raise ValueError('Invalid camera slot.')
        key=str(row['slot'])
        if key in seen:
            raise ValueError('A camera slot may be submitted only once.')
        seen.add(key)
        if row['url']=='':
            streams.pop(key,None)
        else:
            streams[key]=camera_url(row['url'])
    return saved_config({'enabled':draft['enabled'],'streams':streams},limit)


def verified_executable():
    arch={'AMD64':'amd64','x86_64':'amd64','arm64':'arm64','aarch64':'arm64'}.get(platform.machine())
    expected=HARDENED_DIGESTS.get((sys.platform,arch))
    if not expected:
        return None
    root=ROOT/'runtime'/'go2rtc'
    binary=root/('go2rtc.exe' if sys.platform=='win32' else 'go2rtc')
    try:
        if any(p.is_symlink() for p in (root,root.parent,binary)) or not binary.is_file():
            return None
        if not 1<=binary.stat().st_size<=80_000_000:
            return None
        with binary.open('rb') as stream:
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if secrets.compare_digest(actual,expected):
            return binary
    except (OSError,ValueError):
        pass
    return None


def relay_document(port,password,streams):
    return {
        'app':{'modules':['api','streams','rtsp','mp4']},
        'log':{'level':'error'},
        'api':{'listen':f'127.0.0.1:{port}','username':ROLE,'password':password,'local_auth':True,
               'origin':'','unix_listen':'','tls_listen':'','allow_paths':['/api',MP4_PATH]},
        'rtsp':{'listen':'','default_query':'video&audio'},
        'webrtc':{'listen':'','ice_servers':[]},
        'streams':{f'rvl_camera_{key}':val for key,val in streams.items()},
    }


def auth_headers(password):
    return {'Authorization':'Basic '+b64encode(f'{ROLE}:{password}'.encode('ascii')).decode('ascii')}


def request(port,path,password=None):
    client=HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        client.request('GET',path,headers=auth_headers(password) if password else {})
        with client.getresponse() as reply:
            return reply.status, reply.read(4097) if path=='/api' and password and reply.status==200 else b''
    finally:
        client.close()


def windows_child_guard(process):
    """Own the child with a kill-on-close job; refuse to run if unavailable."""
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    size=ctypes.c_size_t
    class Limits(ctypes.Structure):
        _fields_=[('p',ctypes.c_int64),('j',ctypes.c_int64),('flags',wintypes.DWORD),
                  ('min',size),('max',size),('count',wintypes.DWORD),('aff',size),('priority',wintypes.DWORD),('sched',wintypes.DWORD)]
    class Io(ctypes.Structure):
        _fields_=[('metrics',ctypes.c_uint64*6)]
    class Extended(ctypes.Structure):
        _fields_=[('basic',Limits),('io',Io),('memory',size*4)]
    k.CreateJobObjectW.argtypes=(wintypes.LPVOID,wintypes.LPCWSTR)
    k.CreateJobObjectW.restype=wintypes.HANDLE
    k.SetInformationJobObject.argtypes=(wintypes.HANDLE,ctypes.c_int,wintypes.LPVOID,wintypes.DWORD)
    k.AssignProcessToJobObject.argtypes=(wintypes.HANDLE,wintypes.HANDLE)
    k.CloseHandle.argtypes=(wintypes.HANDLE,)
    job=k.CreateJobObjectW(None,None)
    if not job:
        raise OSError('Could not isolate the local camera relay process.')
    limits=Extended();limits.basic.flags=0x2000
    if (not k.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)) or
            not k.AssignProcessToJobObject(job,int(process._handle))):
        k.CloseHandle(job)
        raise OSError('Could not isolate the local camera relay process.')
    return lambda:k.CloseHandle(job)


class Running:
    def __init__(self,directory,binary,streams):
        self.slots=tuple(sorted(map(int,streams)))
        self.password=secrets.token_urlsafe(32)
        self.scratch=None;self.process=None;self.guard=None
        try:
            if not owner_private(directory):
                raise OSError('Private storage unavailable.')
            self.scratch=TemporaryDirectory(prefix='rvl-camera-',dir=directory)
            folder=Path(self.scratch.name)
            if not owner_private(folder):
                raise OSError('Private storage unavailable.')
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as reserve:
                reserve.bind(('127.0.0.1',0))
                self.port=reserve.getsockname()[1]
            cfg=folder/'relay.yaml'
            fd=os.open(cfg,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w',encoding='ascii') as stream:
                json.dump(relay_document(self.port,self.password,streams),stream,ensure_ascii=True)
            if not owner_private(cfg):
                raise OSError('Private storage unavailable.')
            env={name:os.environ[name] for name in ('SystemRoot','WINDIR','TEMP','TMP','LANG') if name in os.environ}
            self.process=subprocess.Popen([str(binary),'-config',str(cfg)],cwd=folder,env=env,
                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                 creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if sys.platform=='win32':
                self.guard=windows_child_guard(self.process)
            deadline=monotonic()+7
            while True:
                if not self.alive() or monotonic()>=deadline:
                    raise OSError('Local camera relay did not start.')
                try:
                    code,_=request(self.port,'/api')
                    if code!=401:
                        raise ValueError('Relay authentication was not enforced.')
                    code,body=request(self.port,'/api',self.password)
                    if code!=200 or len(body)>4096 or str(json.loads(body).get('version','')).lstrip('v')!=BUILD_VERSION:
                        raise ValueError('Relay identity could not be verified.')
                    if request(self.port,'/api/config',self.password)[0]!=404:
                        raise ValueError('The relay management API was present.')
                    break
                except (OSError,HTTPException):
                    sleep(.12)
        except (OSError,ValueError,TypeError,AttributeError,HTTPException):
            self.close()
            raise ValueError('The private camera relay did not pass its startup checks.') from None

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def close(self):
        try:
            if self.guard:
                self.guard();self.guard=None
            if self.alive():
                self.process.terminate()
                try:self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=2)
        except (OSError,subprocess.TimeoutExpired):
            pass
        finally:
            if self.scratch:
                self.scratch.cleanup();self.scratch=None

    @contextmanager
    def video(self,slot):
        if type(slot) is not int or slot not in self.slots or not self.alive():
            raise OSError('Camera unavailable.')
        connection=HTTPConnection('127.0.0.1',self.port,timeout=4)
        try:
            path=MP4_PATH+'?'+urlencode({'src':f'rvl_camera_{slot}'})
            connection.request('GET',path,headers=auth_headers(self.password))
            with connection.getresponse() as response:
                yield response
        finally:
            connection.close()


class OwnedCameraRelay:
    def __init__(self,directory,allowed=True):
        self.directory=directory;self.allowed=allowed;self.lock=RLock()
        self.current=None;self.config={'enabled':False,'streams':{}}

    def is_allowed(self):
        return bool(self.allowed() if callable(self.allowed) else self.allowed)

    def available(self):
        return self.is_allowed() and verified_executable() is not None

    def prepare(self,config):
        if not config['enabled']:
            return None
        binary=verified_executable() if self.is_allowed() else None
        if binary is None:
            raise ValueError('A verified private camera relay is not included in this build.')
        return Running(self.directory,binary,config['streams'])

    def adopt(self,config,candidate):
        with self.lock:
            old=self.current;self.current=candidate;self.config=config
            if old is not None and old is not candidate:
                old.close()

    def restore(self,config):
        try:
            new=self.prepare(config)
        except (OSError,ValueError):
            new=None
        self.adopt(config,new)

    def close(self):
        self.adopt({'enabled':False,'streams':{}},None)

    def managed_slots(self):
        with self.lock:
            return self.current.slots if self.current and self.current.alive() else ()

    def desired(self,slot):
        with self.lock:
            return self.config['enabled'] and str(slot) in self.config['streams']

    def status(self):
        with self.lock:
            ready=bool(self.managed_slots())
            available=self.available()
            return {'enabled':self.config['enabled'],'available':available,'ready':ready,
                    'slots':sorted(map(int,self.config['streams'])),
                    'status':'relay_ready' if ready else 'relay_unavailable' if self.config['enabled'] or not available else 'off'}

    @contextmanager
    def video_from_managed(self,slot):
        with self.lock:
            process=self.current
        if process is None:
            raise OSError('Camera unavailable.')
        with process.video(slot) as response:
            yield response
