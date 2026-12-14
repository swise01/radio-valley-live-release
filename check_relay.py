"""Use generated color bars, two temporary upstream processes and the real starter viewer."""
import base64
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright

from relay_client import RelayConnection
from settings import Store

ROOT = Path(__file__).resolve().parent
AUTH = secrets.token_urlsafe(24)
ADMIN = secrets.token_urlsafe(24)


def wait_for(condition, timeout=12):
    deadline = monotonic()+timeout
    while monotonic()<deadline:
        if condition():
            return
        sleep(0.1)
    raise AssertionError('Fixture setup did not complete in time')


def free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0))
        return listener.getsockname()[1]


def responds(port):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=0.15):
            return True
    except OSError:
        return False


def read(url, status):
    try:
        with urlopen(url,timeout=5) as response:
            assert response.status==status
            return response.read().decode()
    except HTTPError as error:
        assert error.code==status
        return ''


def basic(user,password):
    return 'Basic '+base64.b64encode(f'{user}:{password}'.encode()).decode()


with tempfile.TemporaryDirectory(prefix='rvl-rtsp-fixture-') as temp, sync_playwright() as playwright:
    tmp=Path(temp)
    port=free_port()
    control=tmp/'producer.yml'
    control.write_text(f'app:\n  modules: [streams, rtsp]\nrtsp:\n  listen: "127.0.0.1:{port}"\nstreams:\n  generated: []\n')
    companion=tmp/'relay.yml'
    relay_socket=tmp/'stream.sock'
    example=(ROOT/'relay/go2rtc.example.yaml').read_text()
    companion.write_text(example.replace('/run/rvl-relay/go2rtc.sock',str(relay_socket))
                         .replace('streams: {}',f'streams:\n  sample_entry: rtsp://127.0.0.1:{port}/generated'))
    store=Store(tmp/'settings')
    document=store.snapshot()
    settings=document['settings']
    settings['flags']['allowPrivate']=True
    settings['cameraAliases']['camera_1']='sample_entry'
    settings['cameraLabels']['camera_1']='Synthetic bars'
    for row in settings['scenes']:
        if row['id']=='cameras':
            row['enabled']=True
    assert store.update(0,settings,{})
    logs=(tmp/'fixture.log').open('w+')
    processes=[]
    def launch(*args,**kwargs):
        options={'stdout':logs,'stderr':logs,'cwd':tmp}|kwargs
        process=subprocess.Popen(args,**options)
        processes.append(process)
        return process
    try:
        producer=launch(os.environ['RVL_TEST_GO2RTC'],'-config',str(control))
        wait_for(lambda:responds(port))
        publishing=launch(os.environ['RVL_TEST_FFMPEG'],'-hide_banner','-loglevel','error','-re',
                          '-f','lavfi','-i','testsrc2=size=320x180:rate=15','-an','-c:v','libx264',
                          '-preset','ultrafast','-tune','zerolatency','-g','15',
                          '-f','rtsp','-rtsp_transport','tcp',f'rtsp://127.0.0.1:{port}/generated')
        relay=launch(os.environ['RVL_TEST_GO2RTC'],'-config',str(companion))
        wait_for(relay_socket.is_socket)
        internal=RelayConnection(str(relay_socket))
        internal.request('GET','/api/streams')
        assert internal.getresponse().status==404
        internal.close()
        child=launch(sys.executable,str(ROOT/'server.py'),'--data',str(tmp/'settings'),
                     '--viewer-port','0','--admin-port','0','--relay-socket',str(relay_socket),
                     stdout=subprocess.PIPE,text=True,
                     env=os.environ|{'RVL_ADMIN_PASSWORD':ADMIN,'RVL_HOUSEHOLD_PASSWORD':AUTH})
        startup=child.stdout.readline().split()
        assert startup
        viewer='http://127.0.0.1:'+startup[2].rstrip(';')
        guest=json.loads(read(viewer+'/api/viewer?mode=household',200))
        assert not guest['cameras'] and 'cameras' not in [x['id'] for x in guest['scenes']]
        read(viewer+'/household/',401)
        read(viewer+'/household/camera/camera_1',403)
        denied=Request(viewer+'/household/camera/camera_1',headers={'Authorization':basic('household',AUTH)})
        try:
            urlopen(denied,timeout=4)
        except HTTPError as error:
            assert error.code==403
        else:
            raise AssertionError('A direct Basic header must not grant media access outside a session')
        cached=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-linux64/chrome-headless-shell'
        browser=playwright.chromium.launch(executable_path=os.environ.get('RVL_TEST_CHROMIUM') or
                                         (str(cached) if cached.is_file() else None),args=['--no-sandbox'])
        context=browser.new_context(http_credentials={'username':'household','password':AUTH})
        page=context.new_page()
        page.on('response',lambda r: print('media response',r.status,r.headers.get('content-type'),flush=True)
                if '/household/camera/' in r.url else None)
        page.goto(viewer+'/household/')
        page.locator('#scene').select_option('cameras')
        expect(page.get_by_text('Synthetic bars')).to_be_visible()
        video=page.locator('video')
        try:
            wait_for(lambda: video.evaluate('element => element.currentTime')>0.5)
        except AssertionError:
            print(video.evaluate('el => ({error:el.error?.message, width:el.videoWidth, ready:el.readyState, network:el.networkState, paused:el.paused, muted:el.muted, elapsed:el.currentTime, buffered:el.buffered.length?el.buffered.end(0):null})'))
            raise
        start=video.evaluate('element => element.currentTime')
        wait_for(lambda: video.evaluate('element => element.currentTime')>start+0.4)
        assert video.evaluate('video => video.muted && video.videoWidth === 320 && !video.paused')
        payload=page.evaluate('fetch("/household/api/viewer").then(r=>r.text())')
        assert all(marker not in payload for marker in ('sample_entry','rtsp://','stream.sock'))
        page.get_by_label('Guest view').check()
        page.wait_for_url(viewer+'/')
        expect(page.locator('video')).to_have_count(0)
        assert page.evaluate('fetch("/household/camera/camera_1").then(r=>r.status)')==403
        context.close()
        browser.close()
    except Exception:
        logs.flush()
        logs.seek(0)
        print(logs.read()[-3500:],file=sys.stderr)
        raise
    finally:
        for process in reversed(processes):
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        logs.close()
print('Generated RTSP advanced in the authenticated browser through go2rtc fMP4. Guest and management access were denied.')
