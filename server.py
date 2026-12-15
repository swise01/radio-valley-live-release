"""Run the connected starter with independent viewer and loopback admin listeners."""
import argparse
import base64
import binascii
import hmac
import json
import mimetypes
import http.client
import secrets
import re
from contextlib import ExitStack
from http.cookies import CookieError, SimpleCookie
import os
import sys
import ssl
import subprocess
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Lock, Thread
from time import monotonic, time
from urllib.parse import parse_qs, urlsplit

from lan_setup import Ownership, SETUP_HTML, SETUP_JS, private_address
from settings import CAMERAS, LABELS, METRICS, SCENES, Store, import_layout, layout_document, video_id
from geocode import lookup as lookup_address
from cards import render_card, validate_card
from val import captions as val_captions, evidence as val_evidence
from sources import CachedSources, entity_picker, entity_state, upstream
from relay_client import video_from_alias
from weather import PointWeather, choose_outside, current_weather
from ha_signin import SignIn, HOST as SIGN_IN_HOST, CALLBACK as SIGN_IN_CALLBACK, SESSION as SIGN_IN_SESSION, LIFETIME as SIGN_IN_LIFETIME

ROOT = Path(__file__).resolve().parent
STATIC = {
    'viewer': {'/':'index.html','/style.css':'style.css','/identity.css':'identity.css','/identity.js':'identity.js','/installed-warning.js':'installed-warning.js','/installed-alerts.css':'installed-alerts.css','/art/thunderstorm.svg':'art/thunderstorm.svg','/art/now.webp':'art/now.webp','/art/weather.webp':'art/weather.webp','/art/power.webp':'art/power.webp','/art/climate.webp':'art/climate.webp','/art/systems.webp':'art/systems.webp','/art/family.webp':'art/family.webp','/art/water.svg':'art/water.svg','/art/safety.svg':'art/safety.svg','/fixtures.js':'fixtures.js','/example-cards.js':'example-cards.js','/viewer.js':'viewer.js','/val-visit.js':'val-visit.js','/family-month.js':'family-month.js','/family-month.css':'family-month.css'},
    'admin': {'/':'index.html','/style.css':'style.css','/admin.js':'admin.js','/world.svg':'world.svg'},
}
SESSION_SECONDS = 8 * 60 * 60
INGRESS_GATEWAY = '172.30.32.2'
INGRESS_PATH = re.compile(r'/api/hassio_ingress/[A-Za-z0-9_-]{8,160}')

BASE_POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


class App:
    def __init__(self, data, password, viewer_password, relay_socket, secure_cookies, artwork_dir=None):
        override = Path(artwork_dir) if artwork_dir else None
        self.store = Store(data, override/'layout.json' if override else None)
        self.artwork_dirs = (override/'artwork',self.store.directory/'artwork') if override else (self.store.directory/'artwork',)
        self.csrf = secrets.token_urlsafe(32)
        self.admin_sources = BoundedSemaphore(2)
        self.geocoder = BoundedSemaphore(1)
        self.password = password.encode()
        self.viewer_password = viewer_password.encode()
        self.relay_socket = relay_socket
        self.secure_cookies = secure_cookies
        self.sessions = {}
        self.sources = CachedSources()
        self.weather = PointWeather()
        self.media = BoundedSemaphore(4)
        self.lock = Lock()
        self.rehearsal = None
        self.sign_in = None
        self.device_preview = None

    def session(self, key):
        with self.lock:
            return self.sessions.get(key,0) > monotonic()

    def open_session(self, key):
        with self.lock:
            now = monotonic()
            self.sessions = {token: expiry for token,expiry in self.sessions.items() if expiry>now}
            if key in self.sessions:
                return key
            if len(self.sessions)>=64:
                del self.sessions[next(iter(self.sessions))]
            key = secrets.token_urlsafe(32)
            self.sessions[key] = now+SESSION_SECONDS
            return key

    def close_session(self, key):
        with self.lock:
            self.sessions.pop(key,None)

    def stage(self, kind):
        with self.lock:
            now = int(time()*1000)
            self.rehearsal = None if kind == 'normal' else {'kind':kind, 'id':now, 'expires':now+20000}

    def artwork(self, name):
        if not name:
            return None
        for directory in self.artwork_dirs:
            if directory.is_symlink():
                continue
            file = directory/name
            try:
                if file.is_symlink() or not file.is_file() or file.stat().st_size>4_000_000:
                    continue
                with file.open('rb') as stream:
                    header=stream.read(12)
                if ((file.suffix=='.png' and header.startswith(b'\x89PNG\r\n\x1a\n')) or
                    (file.suffix=='.jpg' and header.startswith(b'\xff\xd8\xff')) or
                    (file.suffix=='.webp' and header.startswith(b'RIFF') and header[8:12]==b'WEBP')):
                    return file
            except OSError:
                continue
        return None

    def ha_source(self, document):
        if self.sign_in:
            token, generation = self.sign_in.token(document['settings'])
            if token:
                document['secrets']['ha_token'] = token
            document['revision'] = (document['revision'],generation,bool(token))
        return document

    def report(self, guest, *, preview=False, sample=False):
        document = self.store.snapshot()
        settings, secrets = document['settings'], document['secrets']
        guest = guest or not settings['flags']['allowPrivate']
        enabled = [row for row in settings['scenes'] if row['enabled']]
        if guest:
            enabled = [row for row in enabled if row['id'] not in ('work','cameras')]
        scenes = [dict(row, title=settings['pageCopy'][row['id']]['name'],
                       headline=settings['pageCopy'][row['id']]['headline']) for row in enabled]
        published_scenes = {row['id'] for row in scenes}
        data = {} if sample else self.sources.read(self.ha_source(document))
        weather = {'enabled':False} if sample else self.weather.poll(settings['weather'])
        outside = choose_outside(settings['weather'],weather,data)
        weather['current']=current_weather(weather,data,outside)
        weather.pop('observation',None)
        selected_cards={}
        for row in settings['customCards']:
            if not row['enabled'] or row['scene'] not in published_scenes or (guest and not preview and not row['guest']):
                continue
            result=(data.get('custom_cards') or {}).get(row['id'])
            card=result if result and not sample else render_card(row,
                         sample=sample or (not settings['useHomeAssistant'] and settings['flags']['sampleReadings']))
            selected_cards.setdefault(row['scene'],[]).append(card)
        calendar_data = {}
        for scene, key in (('calendar','family_ical'),('work','work_ical')):
            if not guest and scene in published_scenes and secrets[key]:
                rows = data.get(scene)
                calendar_data[scene] = {'status':'unavailable' if rows is None else 'connected',
                                        **(rows if isinstance(rows,dict) else {'events':rows or []})}
        cameras = []
        if 'cameras' in published_scenes:
            cameras = [
                {'id':key, 'label':settings['cameraLabels'][key],
                 'configured':bool(self.relay_socket if settings['cameraAliases'][key] else secrets[key])}
                for key in CAMERAS
            ]
        with self.lock:
            rehearsal = self.rehearsal
            if rehearsal and rehearsal['expires'] <= int(time()*1000):
                self.rehearsal = rehearsal = None
        val_ready = {} if rehearsal and settings['flags']['rehearsals'] and not sample else val_evidence(
            settings, data, weather, outside=outside, sample=sample)
        artwork = settings['artwork']
        return {
            'revision': document['revision'], 'privateAllowed':settings['flags']['allowPrivate'] and bool(self.viewer_password),
            'signInAvailable':bool(self.viewer_password), 'brand':settings['brand'],
            'welcomeText':settings['welcomeText'], 'linkedHA':settings['useHomeAssistant'] and not sample, 'theme':settings['theme'], 'timeFormat':settings['timeFormat'],
            'artwork': ('artwork' if preview else '/artwork') if self.artwork(artwork) else None,
            'scenes':scenes, 'sampleReadings':sample or settings['flags']['sampleReadings'], 'customCards':selected_cards,
            'val':val_captions(settings, published_scenes, val_ready),
            'video':settings['video'] if settings['flags']['weatherVideo'] and not guest else '',
            'warningVideo':settings['warningVideo'] if not sample else '',
            'cards':{key:value for key,value in data.items() if key in published_scenes and key not in ('work','calendar')},
            'calendars':calendar_data, 'familyLayout':settings['familyLayout'], 'familyToday':date.today().isoformat(), 'weather':weather, 'outside':outside,
            'workLayout':settings['workLayout'] if 'work' in published_scenes else None,
            'cameras':cameras, 'serverNow':int(time()*1000), 'rehearsal':rehearsal if settings['flags']['rehearsals'] and not sample else None,
        }


class Handler(BaseHTTPRequestHandler):
    server_version = 'RadioValley'
    sys_version = ''

    def log_message(self, *args):
        pass

    def address(self):
        try:
            return urlsplit(self.path)
        except ValueError:
            return urlsplit('/invalid')

    def ingress_path(self):
        value=self.headers.get('X-Ingress-Path','').rstrip('/')
        return value if INGRESS_PATH.fullmatch(value) else ''

    def route_path(self):
        path=self.address().path
        prefix=self.ingress_path() if self.server.role=='ingress' else ''
        if prefix and path.startswith(prefix+'/'):
            return path[len(prefix):]
        return path

    def send(self, status, body=b'', content_type='application/json', extra=None):
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(body)))
        policy = BASE_POLICY
        if self.server.role == 'viewer' or (self.server.role=='ingress' and self.route_path().startswith('/preview/')):
            policy=policy.replace("script-src 'self'","script-src 'self' https://www.youtube.com https://s.ytimg.com")
            policy += "; img-src 'self'; media-src 'self'; frame-src https://www.youtube-nocookie.com"
        elif self.server.role in ('admin','ingress'):
            policy += "; img-src 'self'"
        if self.server.role=='ingress':
            policy=policy.replace("frame-ancestors 'none'","frame-ancestors 'self'")
        self.send_header('Content-Security-Policy',policy)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','SAMEORIGIN' if self.server.role=='ingress' else 'DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Cache-Control','no-store')
        for key,value in (extra or {}).items():
            self.send_header(key,value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def json_response(self, status, value):
        self.send(status,json.dumps(value).encode())

    def credentials(self, login, expected, verify=None):
        header = self.headers.get('Authorization','')
        try:
            username, _, password = base64.b64decode(header.removeprefix('Basic '),validate=True).partition(b':')
            return header.startswith('Basic ') and username == login and (verify(password) if verify else bool(expected) and hmac.compare_digest(password,expected))
        except (ValueError, binascii.Error):
            return False

    def cookie(self, name='rvl_household'):
        try:
            value = SimpleCookie(self.headers.get('Cookie','')).get(name)
            return value.value if value else ''
        except CookieError:
            return ''

    def session_cookie(self, token, lifetime):
        cookie = f'rvl_household={token}; Path=/household/; Max-Age={lifetime}; HttpOnly; SameSite=Strict'
        if self.server.app.secure_cookies:
            cookie += '; Secure'
        return cookie

    def authorized(self):
        if self.server.role=='ingress':
            if self.client_address[0]==self.server.gateway and self.ingress_path():
                return True
            self.json_response(403, {'error':'Open the app through Home Assistant Ingress.'})
            return False
        if getattr(self.server,'owner',None):
            try:
                private_address(self.client_address[0])
            except ValueError:
                self.json_response(403, {'error':'LAN admin is available only to private network clients.'})
                return False
        if self.headers.get('Host') != self.server.admin_host:
            self.json_response(403, {'error':'Use the local admin address.'})
            return False
        owner=getattr(self.server,'owner',None)
        address=self.client_address[0]
        if owner and owner.limited(address):
            self.send(429,b'Too many attempts. Try again in a minute.','text/plain; charset=utf-8',{'Retry-After':'60'})
            return False
        allowed = self.credentials(b'admin',self.server.app.password,(lambda password: owner.verify(password,address)) if owner else None)
        if not allowed:
            self.send(401,b'',extra={'WWW-Authenticate':'Basic realm="Radio Valley Live - username: admin", charset="UTF-8"'})
        return allowed

    def image(self):
        name=self.server.app.store.snapshot()['settings']['artwork']
        file=self.server.app.artwork(name)
        if file:
            return self.send(200,file.read_bytes(),mimetypes.guess_type(name)[0])
        self.json_response(404,{'error':'Artwork not found.'})

    def do_GET(self):
        path = self.route_path()
        role = self.server.role
        app = self.server.app
        admin = role in ('admin','ingress')
        owner=getattr(self.server,'owner',None)
        if owner and not owner.record and self.headers.get('Host')==self.server.admin_host:
            try:
                private_address(self.client_address[0])
            except ValueError:
                return self.json_response(403,{'error':'Setup is only available on your trusted LAN.'})
            if path=='/':
                return self.send(200, SETUP_HTML, 'text/html; charset=utf-8')
            if path=='/setup.js':
                return self.send(200, SETUP_JS, 'text/javascript; charset=utf-8')
            if path=='/style.css':
                return self.send(200,(ROOT/'admin/style.css').read_bytes(),'text/css; charset=utf-8')
            if path=='/setup-art.webp':
                return self.send(200,(ROOT/'viewer/art/now.webp').read_bytes(),'image/webp')
        if role=='viewer' and path=='/admin' and getattr(self.server,'admin_url',None):
            return self.send(303,extra={'Location':self.server.admin_url})
        if admin and not self.authorized():
            return
        if admin and path=='/setup-art.webp':
            return self.send(200,(ROOT/'viewer/art/now.webp').read_bytes(),'image/webp')
        static_role='admin' if admin else 'viewer'
        if path in STATIC[static_role]:
            local = ROOT/static_role/STATIC[static_role][path]
            content=local.read_bytes()
            if role=='ingress' and path=='/':
                prefix=(self.ingress_path()+'/').encode()
                content=content.replace(b'<body>',b'<body data-admin-base="'+prefix+b'">')
                for name in (b'admin.js',b'style.css',b'world.svg'):
                    content=content.replace(b'="'+name+b'"',b'="'+prefix+name+b'"')
            return self.send(200,content,mimetypes.guess_type(local)[0] or 'text/plain')
        if role=='admin' and app.sign_in and path==SIGN_IN_CALLBACK:
            try:
                query = parse_qs(self.address().query, max_num_fields=8) if len(self.address().query)<=8192 else {}
            except ValueError:
                query = {}
            state, code = query.get('state',[]), query.get('code',[])
            signed_in = len(state)==len(code)==1 and app.sign_in.finish(self.cookie(SIGN_IN_SESSION),state[0],code[0])
            return self.send(303,extra={
                'Location':'/?ha_sign_in='+('connected' if signed_in else 'failed'),
                'Set-Cookie':f'{SIGN_IN_SESSION}=; Path={SIGN_IN_CALLBACK}; Max-Age=0; HttpOnly; SameSite=Lax',
            })
        if admin and path == '/api/settings':
            document = app.store.snapshot()
            return self.json_response(200, {
                'revision':document['revision'], 'settings':document['settings'],
                'configured':{key:bool(value) for key,value in document['secrets'].items()},
                'haSignIn':app.sign_in.status(document['settings']['ha_url']) if app.sign_in and role=='admin' else None,
                'devicePreview':app.device_preview is not None,
                'csrf':app.csrf, 'viewer':self.ingress_path()+'/preview/' if role=='ingress' else self.server.viewer_url, 'labels':LABELS, 'metrics':{key:value[1] for key,value in METRICS.items()},
            })
        if admin and path=='/api/entities':
            query=parse_qs(self.address().query).get('q',[''])[0].lower()
            if not re.fullmatch(r'[a-z0-9_.]{2,60}',query):
                return self.json_response(200,{'entities':[]})
            if not app.admin_sources.acquire(blocking=False):
                return self.json_response(503,{'error':'The entity picker is busy.'})
            try:
                document=app.ha_source(app.store.snapshot())
                return self.json_response(200,{'entities':entity_picker(document['settings'],document['secrets']['ha_token'],query)})
            finally:
                app.admin_sources.release()
        if admin and path=='/api/artwork':
            choices=set()
            for directory in app.artwork_dirs:
                if directory.is_dir() and not directory.is_symlink():
                    choices.update(file.name for file in directory.iterdir() if app.artwork(file.name)
                                   and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\.(?:png|jpg|webp)',file.name))
            return self.json_response(200,{'files':sorted(choices)[:80]})
        if admin and path=='/api/layout':
            return self.json_response(200,layout_document(app.store.snapshot()['settings']))
        if role=='ingress' and path.startswith('/preview/'):
            relative=path.removeprefix('/preview')
            if relative=='/api/viewer':
                sample=parse_qs(self.address().query).get('sample')==['1']
                return self.json_response(200,app.report(True,preview=True,sample=sample))
            if relative=='/artwork':
                return self.image()
            if relative in STATIC['viewer']:
                file=ROOT/'viewer'/STATIC['viewer'][relative]
                body=file.read_bytes()
                if relative=='/':
                    body=body.replace(b'<body>',b'<body data-mode="ingress">')
                    body=body.replace(b'src="/',b'src="./').replace(b'href="/',b'href="./')
                return self.send(200,body,mimetypes.guess_type(file)[0] or 'text/plain')
        if role == 'viewer':
            if path == '/household/guest':
                app.close_session(self.cookie())
                return self.send(303,extra={'Location':'/','Set-Cookie':self.session_cookie('',0)})
            if path == '/household/':
                if not app.viewer_password:
                    return self.json_response(403, {'error':'Household viewing is unavailable.'})
                token = self.cookie()
                if not app.session(token) and not self.credentials(b'household',app.viewer_password):
                    return self.send(401,extra={'WWW-Authenticate':'Basic realm="Radio Valley Household", charset="UTF-8"'})
                active = app.open_session(token)
                return self.send(200,(ROOT/'viewer/index.html').read_bytes(),'text/html',
                                 {'Set-Cookie':self.session_cookie(active,SESSION_SECONDS)})
            if path == '/api/viewer':
                return self.json_response(200,app.report(True))
            if path == '/household/api/viewer':
                if not app.session(self.cookie()):
                    return self.json_response(403, {'error':'Household viewing requires sign-in.'})
                return self.json_response(200,app.report(False))
            if path == '/artwork':
                return self.image()
            if path.startswith('/household/camera/'):
                token = self.cookie()
                if not app.session(token):
                    return self.json_response(403, {'error':'Household viewing requires sign-in.'})
                key = path.removeprefix('/household/camera/')
                if key in CAMERAS:
                    return self.camera(key,token)
        self.json_response(404, {'error':'Not found.'})

    def camera(self,key,token):
        app = self.server.app
        document = app.store.snapshot()
        enabled = any(row['id']=='cameras' and row['enabled'] for row in document['settings']['scenes'])
        url = document['secrets'][key]
        alias = document['settings']['cameraAliases'][key]
        available = app.relay_socket if alias else url
        if not enabled or not available or not document['settings']['flags']['allowPrivate']:
            return self.json_response(404, {'error':'Camera unavailable.'})
        if not app.media.acquire(blocking=False):
            return self.json_response(503, {'error':'Camera capacity reached.'})
        started = False
        try:
            source = video_from_alias(app.relay_socket,alias) if alias else upstream(url)
            with source as response:
                if response.status != 200 or response.headers.get_content_type() != 'video/mp4':
                    return self.json_response(502, {'error':'An MP4 stream is required.'})
                self.send_response(200)
                self.send_header('Content-Type','video/mp4')
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Cross-Origin-Resource-Policy','same-origin')
                self.end_headers()
                self.close_connection = True
                self.connection.settimeout(4)
                started = True
                deadline = monotonic()+185
                while (monotonic() < deadline and app.session(token) and
                       app.store.snapshot()['revision'] == document['revision']):
                    chunk = response.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (OSError, ValueError, http.client.HTTPException):
            if not started:
                self.json_response(502, {'error':'Camera unavailable.'})
        finally:
            app.media.release()

    def do_POST(self):
        if self.server.role not in ('admin','ingress'):
            return self.json_response(405, {'error':'Viewer is read only.'})
        owner=getattr(self.server,'owner',None)
        if owner and self.route_path()=='/api/claim':
            if owner.record or self.headers.get('Host')!=self.server.admin_host or self.headers.get('Origin')!=owner.endpoint:
                return self.json_response(403,{'error':'Setup is not available.'})
            try:
                private_address(self.client_address[0])
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096 or self.headers.get_content_type()!='application/json':
                    raise ValueError
                request=json.loads(self.rfile.read(size))
                if owner.claim(request['password']):
                    return self.json_response(200,{'saved':True})
            except (ValueError,TypeError,KeyError,UnicodeError):
                pass
            except OSError:
                return self.json_response(500,{'error':'Could not save admin password.'})
            return self.json_response(403,{'error':'Setup could not be claimed.'})
        if not self.authorized():
            return
        if self.server.role=='admin':
            origin=owner.endpoint if owner else 'http://'+self.server.admin_host
            if self.headers.get('Origin') != origin:
                return self.json_response(403, {'error':'Open the local admin page before saving.'})
        app = self.server.app
        if not hmac.compare_digest(self.headers.get('X-RVL-CSRF','').encode(),app.csrf.encode()):
            return self.json_response(403, {'error':'Reload the admin page to continue.'})
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length <= 65536 or self.headers.get_content_type() != 'application/json':
                raise ValueError
            data = json.loads(self.rfile.read(length))
            path = self.route_path()
            if path=='/api/home-assistant/sign-in' and self.server.role=='admin' and app.sign_in:
                try:
                    cookie, target = app.sign_in.begin(data['origin'])
                except ValueError as error:
                    return self.json_response(400,{'error':str(error)})
                return self.send(200,json.dumps({'authorize':target}).encode(),extra={
                    'Set-Cookie':f'{SIGN_IN_SESSION}={cookie}; Path={SIGN_IN_CALLBACK}; Max-Age={SIGN_IN_LIFETIME}; HttpOnly; SameSite=Lax',
                })
            if path=='/api/home-assistant/disconnect' and self.server.role=='admin' and app.sign_in:
                return self.json_response(200,{'revoked':app.sign_in.disconnect()})
            if path=='/api/device-preview' and app.device_preview:
                from device_fixtures import handle_preview
                try:
                    result=handle_preview(app.device_preview,data,app.store.snapshot()['settings']['mapping'])
                    return self.json_response(200,result)
                except PermissionError:
                    return self.json_response(403,{'error':'Fictional connection unavailable or registry permission denied. No discovery data returned.'})
                except ValueError as error:
                    return self.json_response(400,{'error':str(error)})
            if path=='/api/card-preview':
                row=validate_card(data['card'],SCENES)
                if data.get('sample') is True:
                    return self.json_response(200,render_card(row,sample=True))
                if not app.admin_sources.acquire(blocking=False):
                    return self.json_response(503,{'error':'The preview is busy.'})
                try:
                    document=app.ha_source(app.store.snapshot())
                    current=entity_state(document['settings'],document['secrets']['ha_token'],row['entity'])
                    return self.json_response(200,render_card(row,current))
                finally:
                    app.admin_sources.release()
            if path=='/api/geocode-address':
                if app.device_preview:
                    return self.json_response(403,{'error':'Address lookup is disabled in the fictional device preview.'})
                if not app.geocoder.acquire(blocking=False):
                    return self.json_response(429,{'error':'An address lookup is already running.'})
                try:
                    return self.json_response(200,{'matches':lookup_address(data['address'])})
                except ValueError:
                    return self.json_response(400,{'error':'Enter a U.S. street address and city, state or ZIP.'})
                except (OSError,http.client.HTTPException):
                    return self.json_response(502,{'error':'Address lookup unavailable. Use the map or enter coordinates.'})
                finally:
                    app.geocoder.release()
            if path=='/api/import-layout':
                document=app.store.snapshot()
                candidate=import_layout(data,document['settings'],document['secrets'])
                return self.json_response(200,{'settings':candidate})
            if path == '/api/settings':
                if app.device_preview:
                    from device_fixtures import local_only
                    document=app.store.snapshot()
                    if not local_only(data['settings'],document['secrets'] | data['secrets']):
                        return self.json_response(403,{'error':'Use a separate normal installation for live connections, video or weather. This preview is fictional only.'})
                try:
                    data['settings']['video']=video_id(data['settings'].get('video',''))
                    data['settings']['warningVideo']=video_id(data['settings'].get('warningVideo',''))
                except (ValueError,TypeError,AttributeError):
                    return self.json_response(400,{'error':'Paste a direct YouTube video URL, or enter its 11-character ID.'})
                if not app.store.update(data['revision'],data['settings'],data['secrets']):
                    return self.json_response(409, {'error':'Settings changed. Reload before saving.'})
                if not data['settings']['flags']['rehearsals']:
                    app.stage('normal')
                return self.json_response(200, {'saved':True})
            if path == '/api/rehearsal':
                kind = data.get('kind')
                if kind not in ('normal','advisory','watch','warning','civil','test','offline'):
                    raise ValueError
                if kind != 'normal' and not app.store.snapshot()['settings']['flags']['rehearsals']:
                    return self.json_response(409, {'error':'Enable synthetic rehearsals first.'})
                app.stage(kind)
                return self.json_response(200, {'saved':True})
        except (ValueError, TypeError, KeyError, AttributeError):
            return self.json_response(400, {'error':'Check the setting format, allowed values, and required fields.'})
        except OSError:
            return self.json_response(500, {'error':'The settings could not be written.'})
        self.json_response(404, {'error':'Not found.'})


def serve(*, gateway=INGRESS_GATEWAY):
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', default='./private-data')
    parser.add_argument('--launch-mode', choices=('standalone','ingress'), default='standalone')
    parser.add_argument('--artwork-config', help='Read-only artwork and initial layout folder')
    parser.add_argument('--lan-tv', action='store_true', help='Enable the read-only LAN TV listener in ingress mode')
    parser.add_argument('--lan-address', help='Serve standalone on a specified trusted private IPv4 address with browser-based first-run admin setup')
    parser.add_argument('--lan-https', action='store_true', help='Optional HTTPS for both LAN endpoints; uses an installation-local certificate')
    parser.add_argument('--viewer-host', default='127.0.0.1')
    parser.add_argument('--viewer-port', type=int, default=8780)
    parser.add_argument('--admin-port', type=int, default=8781)
    parser.add_argument('--disable-ha-sign-in',action='store_true',help='Use only manual Home Assistant tokens in standalone admin')
    parser.add_argument('--relay-socket', help='Private go2rtc Unix socket')
    parser.add_argument('--secure-viewer-cookies', action='store_true', help='Required when household viewing is served over HTTPS')
    parser.add_argument('--device-preview',action='store_true',help='Fictional-only device wizard on loopback standalone admin')
    args = parser.parse_args()
    password = os.environ.pop('RVL_ADMIN_PASSWORD','')
    ingress=args.launch_mode=='ingress'
    lan=args.lan_address
    if args.device_preview and (ingress or lan or args.viewer_host!='127.0.0.1' or args.relay_socket):
        parser.error('Use the dedicated local ingress preview for the fictional wizard.')
    if args.lan_https and not lan:
        parser.error('--lan-https requires --lan-address')
    if lan:
        if ingress:
            parser.error('--lan-address is standalone only')
        try:
            lan=private_address(lan)
        except ValueError as error:
            parser.error(str(error))
        if password or os.environ.get('RVL_HOUSEHOLD_PASSWORD'):
            parser.error('LAN quick start creates its own admin password; unset admin and household password variables')
    if not ingress and not lan and (len(password)<14 or any(ord(char)<32 for char in password)):
        parser.error('Set RVL_ADMIN_PASSWORD to a unique password of at least 14 characters')
    viewer_password = os.environ.pop('RVL_HOUSEHOLD_PASSWORD','')
    if viewer_password and (len(viewer_password)<14 or viewer_password==password or any(ord(ch)<32 for ch in viewer_password)):
        parser.error('Set a separate household password of at least 14 characters')
    if viewer_password and args.viewer_host not in ('127.0.0.1','localhost') and not args.secure_viewer_cookies:
        parser.error('Use protected HTTPS and secure viewer cookies for off-host household viewing')
    app = App(args.data,password,viewer_password if not ingress else '',args.relay_socket,args.secure_viewer_cookies,args.artwork_config)
    if args.device_preview:
        from device_profiles import PreviewStore
        from device_fixtures import local_only
        document=app.store.snapshot()
        if not local_only(document['settings'],document['secrets']):
            parser.error('Device preview requires a separate fixture data directory with no live sources.')
        app.device_preview=PreviewStore(app.store.directory/'device-preview.json')
    if not args.device_preview and not ingress and not lan and not args.disable_ha_sign_in and f'127.0.0.1:{args.admin_port}'==SIGN_IN_HOST:
        try:
            app.sign_in = SignIn(app.store)
        except (ValueError, OSError, TypeError, KeyError):
            print('The saved Home Assistant sign-in could not load. Manual tokens are still available.',file=sys.stderr,flush=True)
    scheme='https' if args.lan_https else 'http'
    with ExitStack() as contexts:
        admin=contexts.enter_context(ThreadingHTTPServer(('0.0.0.0' if ingress else lan or '127.0.0.1',args.admin_port),Handler))
        owner=None
        if lan:
            endpoint=f'{scheme}://{lan}:{admin.server_port}'
            try:
                owner=Ownership(app.store.directory,endpoint)
                owner.prepare(lan,args.lan_https)
                if owner.tls:
                    admin.socket=owner.tls.wrap_socket(admin.socket,server_side=True,do_handshake_on_connect=False)
            except (ValueError,OSError,ssl.SSLError,subprocess.SubprocessError) as error:
                parser.error('Could not initialize LAN admin: '+str(error))
        admin.owner=owner
        viewer=None
        if not ingress or args.lan_tv:
            host='0.0.0.0' if ingress else lan or args.viewer_host
            viewer=contexts.enter_context(ThreadingHTTPServer((host,args.viewer_port),Handler))
            if owner and owner.tls:
                viewer.socket=owner.tls.wrap_socket(viewer.socket,server_side=True,do_handshake_on_connect=False)
            viewer.app=app
            viewer.role='viewer'
            viewer.admin_url=owner.endpoint+'/' if owner else None
            Thread(target=viewer.serve_forever,daemon=True).start()
        admin.app=app
        admin.gateway=gateway
        admin.role='ingress' if ingress else 'admin'
        admin.admin_host=(lan or '127.0.0.1')+':'+str(admin.server_port)
        admin.viewer_url=scheme+'://'+(lan or '127.0.0.1')+':'+str(viewer.server_port)+'/' if viewer else ''
        if owner:
            owner.open_setup()
            print('TV: '+admin.viewer_url+' | Setup: '+owner.endpoint+'/',flush=True)
            if not owner.record:
                print('Create your admin password in the browser within 30 minutes. Use a trusted LAN only.',flush=True)
        print('Viewer port '+(str(viewer.server_port) if viewer else 'disabled')+'; admin '+admin.admin_host,flush=True)
        try:
            admin.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if viewer:
                viewer.shutdown()
            app.sources.executor.shutdown(wait=False,cancel_futures=True)
            app.weather.work.shutdown(wait=False,cancel_futures=True)


if __name__ == '__main__':
    try:
        serve()
    except (ValueError, OSError, TypeError, KeyError):
        sys.exit('Could not start connected starter. Check the local ports, settings and directory permissions.')
