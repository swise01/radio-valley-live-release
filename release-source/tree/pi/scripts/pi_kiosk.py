"""Open the running owner's single TV. Never take a URL from the caller."""
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile
import time
from scripts.launch_native import local_interfaces,default_data


def desktop():
    wayland=os.getenv('WAYLAND_DISPLAY','')
    runtime=Path(os.getenv('XDG_RUNTIME_DIR',''))
    if re.fullmatch('wayland-[0-9]+',wayland) and runtime.is_absolute():
        try:
            if runtime.stat().st_uid==os.geteuid() and (runtime/wayland).is_socket():return 'wayland'
        except OSError:pass
    display=re.fullmatch(r':(\d+)(?:\.\d+)?',os.getenv('DISPLAY',''))
    if display and Path('/tmp/.X11-unix/X'+display[1]).is_socket():return 'x11'
    raise ValueError('Open a local desktop terminal on the Pi. The headless host runs separately.')


def browser():
    for path in ('/usr/bin/chromium','/usr/bin/chromium-browser'):
        if os.path.isfile(path) and os.access(path,os.X_OK):return path
    raise ValueError('No distro Chromium found. Use the TV address from another browser or run kiosk on a supported desktop with Chromium.')


def active_tv(data):
    folder=data.lstat()
    if folder.st_uid!=os.geteuid() or not stat.S_ISDIR(folder.st_mode) or folder.st_mode&0o077:return
    fd=os.open(data,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
            return
        except BlockingIOError:pass
        marker=data/'pi-viewer.json'
        info=marker.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid()
                or info.st_mode&0o077 or info.st_size>512):return
        scope,port=json.loads(marker.read_bytes())
        if type(port)!=int or port==8781 or not 1024<=port<=65535:return
        if scope is None:return '127.0.0.1',port
        if type(scope)==list and tuple(scope) in local_interfaces('Linux'):return scope[1],port
    finally:os.close(fd)


def ready(data):
    try:
        address=active_tv(data)
        if not address:return
        for path in ('/','/api/viewer'):
            conn=http.client.HTTPConnection(*address,timeout=2)
            try:
                conn.request('GET',path)
                r=conn.getresponse()
                if r.status!=200 or r.getheader('Location') or r.getheader('Set-Cookie'):return
                body=r.read(1048577)
                if len(body)>1048576:return
                if path=='/':
                    if b'src="/viewer.js"' not in body:return
                else:
                    if r.headers.get_content_type()!='application/json':return
                    state=json.loads(body)
                    if (not isinstance(state,dict) or state.get('singleWallboard') is not True
                            or state.get('signInAvailable') is not False or not isinstance(state.get('scenes'),list)):return
            finally:conn.close()
        if active_tv(data)==address:return 'http://%s:%d/'%address
    except (OSError,ValueError,TypeError,http.client.HTTPException):return


def run():
    session=desktop()
    binary=browser()
    data=default_data()
    print('Waiting up to two minutes for the local TV. Alt+F4 closes Chromium. Ctrl+C stops this launcher.',flush=True)
    deadline=time.monotonic()+120
    while True:
        url=ready(data)
        if url:break
        if time.monotonic()>=deadline:
            raise ValueError('TV is not ready. Run ./start as this user, check the Wallboard address and retry ./kiosk.')
        time.sleep(2)
    def stop(*_):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','USER','LOGNAME','LANG','LC_ALL','XDG_RUNTIME_DIR','XDG_SESSION_TYPE','XDG_CURRENT_DESKTOP','DBUS_SESSION_BUS_ADDRESS','XAUTHORITY')}
    key='WAYLAND_DISPLAY' if session=='wayland' else 'DISPLAY'
    env[key]=os.environ[key]
    with tempfile.TemporaryDirectory(prefix='rvl-pi-kiosk-',dir='/tmp') as profile:
        args=[binary,'--kiosk','--no-first-run','--no-default-browser-check','--disable-sync',
              '--disable-background-networking','--no-proxy-server','--start-maximized',
              '--ozone-platform='+session,'--user-data-dir='+profile,url]
        proc=subprocess.Popen(args,env=env)
        try:return proc.wait()
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=6)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
