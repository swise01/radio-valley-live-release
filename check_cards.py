"""One standalone and one Supervisor-style ingress browser pass, with fictional upstream."""
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import json
import os
import secrets
import struct
import subprocess
import sys
import tempfile
import zlib

from playwright.sync_api import expect, sync_playwright

PREFIX='/api/hassio_ingress/reviewgatewaytoken'
TOKEN='fixture-readonly'
HA='https://ha.example.invalid'
STATES={'sensor.preview_power':('0','W'),'binary_sensor.preview_pump':('on',''),
        'sensor.preview_energy':('4.6','kWh'),'sensor.preview_range':('unknown',''),
        'sensor.preview_mode':('unformatted example','')}


def bounded(url,limit,token):
    assert url.startswith(HA+'/api/states') and token==TOKEN
    state_url=HA+'/api/states'
    if url==state_url:
        return json.dumps([dict(entity_id=key,state='intentionally omitted by picker') for key in STATES]).encode()
    entity=url.removeprefix(state_url+'/')
    value,unit=STATES[entity]
    return json.dumps(dict(entity_id=entity,state=value,attributes={'unit_of_measurement':unit},
                           last_updated=datetime.now(timezone.utc).isoformat())).encode()


if '--review-service' in sys.argv:
    sys.argv.remove('--review-service')
    import sources
    import server
    sources.bounded=bounded
    server.serve(gateway='127.0.0.2')
    sys.exit()


def start(data,password,*,ingress=False,overrides=None):
    command=[sys.executable,__file__,'--review-service','--data',str(data),'--viewer-port','0','--admin-port','0']
    if ingress:
        command+=['--launch-mode','ingress','--artwork-config',str(overrides),'--lan-tv']
    child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                           env=os.environ|{'RVL_ADMIN_PASSWORD':password})
    line=child.stdout.readline()
    assert line.startswith('Viewer port '),child.stderr.read()
    parts=line.split()
    return child,int(parts[2].rstrip(';')),int(parts[4].split(':')[1])


def stop(child):
    child.terminate()
    child.wait(timeout=6)


def request(port,path,status,headers=None):
    try:
        with urlopen(Request(f'http://127.0.0.1:{port}'+path,headers=headers or {}),timeout=5) as response:
            assert response.status==status
            return response.read()
    except HTTPError as error:
        assert error.code==status,(path,error.code)
        return None


def gateway(admin):
    class Gateway(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def proxy(self):
            if self.path=='/panel':
                html=f'<!doctype html><title>Simulated authenticated Supervisor ingress</title><iframe title="Radio Valley app" style="position:fixed;inset:0;width:100%;height:100%;border:0" src="{PREFIX}/"></iframe>'
                self.send_response(200);self.end_headers();self.wfile.write(html.encode());return
            if not self.path.startswith(PREFIX+'/'):
                self.send_error(404);return
            connection=HTTPConnection('127.0.0.1',admin,source_address=('127.0.0.2',0),timeout=6)
            payload=self.rfile.read(int(self.headers.get('Content-Length','0')))
            headers={key:value for key,value in self.headers.items() if key.lower() not in ('host','connection')}
            headers['X-Ingress-Path']=PREFIX
            try:
                connection.request(self.command,self.path.removeprefix(PREFIX),body=payload or None,headers=headers)
                with connection.getresponse() as upstream:
                    body=upstream.read()
                    self.send_response(upstream.status)
                    for key,value in upstream.getheaders():
                        if key.lower() not in ('server','date','connection'):
                            self.send_header(key,value)
                    self.end_headers()
                    self.wfile.write(body)
            finally:
                connection.close()

        do_GET=proxy
        do_POST=proxy
    return ThreadingHTTPServer(('127.0.0.1',0),Gateway)


def sample_art(path):
    width,height=320,180
    data=b''.join(b'\x00'+b''.join(bytes((14+int(x/16),27+int(y/9),48+int(x/8)))
                           for x in range(width)) for y in range(height))
    def chunk(name,body):
        return struct.pack('>I',len(body))+name+body+struct.pack('>I',zlib.crc32(name+body)&0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))


def save(page):
    page.locator('#save').click()
    expect(page.locator('#status')).to_have_text('Settings saved.')


def add(page,title,entity,mode='number',wide=False):
    page.locator('#add-card').click()
    card=page.locator('.custom-card-form').last
    card.get_by_label('Card title').fill(title)
    card.get_by_label('Entity ID').fill(entity)
    card.get_by_label('Render as',exact=True).select_option(mode)
    if wide:
        card.get_by_label('Width',exact=True).select_option('wide')
    card.get_by_label('Show on Guest / LAN TV').check()
    return card


def screenshot(page,path,locator=None):
    if locator:
        target=page.locator(locator)
        target.scroll_into_view_if_needed()
        target.screenshot(path=str(path),animations='disabled')
    else:
        page.screenshot(path=str(path),animations='disabled')


out=Path(os.environ['RVL_REVIEW_OUTPUT']);out.mkdir(mode=0o700,exist_ok=True)
admin_password=secrets.token_urlsafe(24)
cached=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-linux64/chrome-headless-shell'
with tempfile.TemporaryDirectory(prefix='rvl-cards-') as temp, sync_playwright() as playwright:
    root=Path(temp)
    browser=playwright.chromium.launch(executable_path=os.environ.get('RVL_TEST_CHROMIUM') or
                                       (str(cached) if cached.is_file() else None),args=['--no-sandbox'])
    child,viewer,admin=start(root/'standalone',admin_password)
    shared_layout=None
    try:
        context=browser.new_context(viewport={'width':1280,'height':820},http_credentials={'username':'admin','password':admin_password})
        editor=context.new_page();tv=context.new_page()
        editor.goto(f'http://127.0.0.1:{admin}/')
        tv.goto(f'http://127.0.0.1:{viewer}/')
        expect(tv.locator('#scene-title')).to_have_text('Live from Radio Valley')
        expect(tv.locator('#custom-reading')).to_be_hidden()
        screenshot(tv,out/'01-standalone-grid-before.png')
        editor.locator('#integration').select_option('ha')
        editor.locator('#ha_url').fill(HA);editor.locator('#secret-ha_token').fill(TOKEN)
        save(editor)
        zero=add(editor,'Solar export','sensor.preview_power',wide=True)
        zero.get_by_role('button',name='Sample preview').click()
        expect(zero.get_by_text('Sample data · Fictional example')).to_be_visible()
        zero.get_by_role('button',name='Live preview').click()
        expect(zero.get_by_text('Solar export · 0 W')).to_be_visible()
        zero.get_by_role('button',name='Find HA entities').click()
        expect(zero.locator('datalist option')).to_have_count(1)
        pump=add(editor,'Pump mode','binary_sensor.preview_pump','status')
        pump.get_by_role('button',name='Live preview').click()
        expect(pump.get_by_text('Pump mode · On')).to_be_visible()
        extra=add(editor,'Energy today','sensor.preview_energy')
        extra.get_by_role('button',name='Move up').click()
        editor.locator('.custom-card-form').nth(1).get_by_role('button',name='Move down').click()
        add(editor,'Range','sensor.preview_range')
        add(editor,'Display mode','sensor.preview_mode','status')
        obsolete=add(editor,'Temporary','sensor.preview_power')
        obsolete.get_by_role('button',name='Remove card').click()
        add(editor,'Hidden in preview','sensor.preview_power').get_by_label('Enabled',exact=True).uncheck()
        save(editor)
        expect(tv.locator('#custom-grid').get_by_text('Solar export',exact=True)).to_be_visible()
        expect(tv.locator('#custom-grid').get_by_text('Pump mode',exact=True)).to_be_visible()
        expect(tv.locator('#custom-grid').get_by_text('On',exact=True)).to_be_visible()
        expect(tv.locator('#custom-grid').get_by_text('W',exact=True)).to_be_visible()
        expect(tv.get_by_role('button',name='More cards')).to_be_enabled()
        screenshot(tv,out/'03-standalone-grid-after.png')
        tv.get_by_role('button',name='More cards').click()
        expect(tv.locator('#custom-grid').get_by_text('Unavailable',exact=True)).to_be_visible()
        expect(tv.locator('#custom-grid').get_by_text('Unsupported',exact=True)).to_be_visible()
        expect(tv.locator('#custom-grid').get_by_text('Hidden in preview')).to_have_count(0)
        expect(tv.locator('#custom-grid').get_by_text('Temporary')).to_have_count(0)
        editor.locator('.custom-card-form').first.get_by_role('button',name='Live preview').click()
        expect(editor.get_by_text('Solar export · 0 W')).to_be_visible()
        screenshot(editor,out/'02-standalone-card-editor.png','#cards-config')
        public=json.loads(request(viewer,'/api/viewer',200))
        assert 'sensor.preview_power' not in json.dumps(public)
        assert TOKEN not in json.dumps(public)
        shared_layout=editor.evaluate("fetch('/api/layout').then(r=>r.json())")
        assert TOKEN not in json.dumps(shared_layout) and HA not in json.dumps(shared_layout)
        context.close()
    finally:
        stop(child)
    overrides=root/'app-config'
    (overrides/'artwork').mkdir(parents=True)
    sample_art(overrides/'artwork'/'fixture.png')
    shared_layout['layout']['artwork']='fixture.png'
    (overrides/'layout.json').write_text(json.dumps(shared_layout))
    for restart in (False,True):
        child,viewer,admin=start(root/'ingress',admin_password,ingress=True,overrides=overrides)
        try:
            request(admin,'/',403,{'X-Ingress-Path':PREFIX,'X-Forwarded-For':'172.30.32.2'})
            request(viewer,'/api/settings',404)
            proxy=gateway(admin)
            Thread(target=proxy.serve_forever,daemon=True).start()
            try:
                entry=f'http://127.0.0.1:{proxy.server_port}'
                page=browser.new_page(viewport={'width':1280,'height':820})
                page.goto(entry+'/panel')
                panel=page.frame_locator('iframe')
                expect(panel.locator('h1')).to_have_text('Radio Valley Live Admin')
                expect(panel.get_by_label('Card title').first).to_have_value('Persisted solar' if restart else 'Solar export')
                expect(panel.get_by_label('Artwork filename')).to_have_value('fixture.png')
                if not restart:
                    panel.get_by_label('Card title').first.fill('Persisted solar')
                    save(panel)
                    screenshot(page,out/'04-haos-ingress-editor.png')
                    (overrides/'layout.json').unlink()
                else:
                    admin_frame=page.frames[1]
                    blocked=admin_frame.evaluate("fetch('api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(x=>x.status)")
                    assert blocked==403
                    sample=browser.new_page(viewport={'width':1280,'height':820})
                    sample.goto(entry+PREFIX+'/preview/?sample=1')
                    expect(sample.locator('#custom-grid').get_by_text('Persisted solar')).to_be_visible()
                    expect(sample.locator('#artwork')).to_be_visible()
                    assert sample.locator('#artwork').evaluate('el=>el.complete&&el.naturalWidth===320')
                    screenshot(sample,out/'05-haos-ingress-grid.png')
                    sample.close()
                page.close()
            finally:
                proxy.shutdown();proxy.server_close()
        finally:
            stop(child)
    browser.close()
print('Standalone browser and faithful ingress restart checks passed. Saved entity IDs and credentials stayed out of viewer responses.')
