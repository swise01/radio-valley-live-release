"""Run the connected starter with independent viewer and loopback admin listeners."""
import argparse
import base64
import binascii
import hmac
import hashlib
import json
import mimetypes
import http.client
import ipaddress
import errno
import secrets
import re
from contextlib import ExitStack
from http.cookies import CookieError, SimpleCookie
import os
import sys
import signal
import ssl
import socket
import subprocess
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Lock, Thread, current_thread, main_thread
from time import monotonic, time, sleep
from racing_receiver import RacingReceiver
from fast_events import FastFeed, configured_fields, overlay as overlay_fast_power
from urllib.parse import parse_qs, urlsplit, urljoin

from lan_setup import Ownership, SETUP_HTML, SETUP_JS, atomic_private, private_address
from private_permissions import owner_private
from settings import CAMERAS, LABELS, METRICS, SCENES, Store, cleaned, import_layout, layout_document, ha_origin, url as settings_url, video_id
from geocode import lookup as lookup_address
from cards import render_card, validate_card
from local_card_addons import LocalCards
from val import captions as val_captions, evidence as val_evidence
from sources import SUPERVISOR_CORE, SupervisorReadSource, AddonSources, CachedSources, PowerHistory, LaundrySources, HomeWatchSources, RoborockSources, entity_picker, entity_state, roborock_templates, ha_connection_ready, device_templates, device_draft_templates, DEVICE_TEMPLATES, upstream, check_ha_access
from relay_client import video_from_alias
from owned_camera_relay import OwnedCameraRelay, draft_config as camera_draft
from robot_map import RobotMapCache, selected as robot_map_selected
from weather import PointWeather, choose_outside, current_weather
from ha_signin import SignIn, MESSAGES as SIGN_IN_MESSAGES, HOST as SIGN_IN_HOST, CALLBACK as SIGN_IN_CALLBACK, SESSION as SIGN_IN_SESSION, LIFETIME as SIGN_IN_LIFETIME

def house_clock(now=None):
    """Use the host's OS rules, including DST, without inferring a zone from an address."""
    local = now.astimezone() if now is not None else datetime.now().astimezone()
    offset = local.utcoffset()
    zone = os.environ.get('TZ', '').removeprefix(':')
    if not zone or zone.startswith('/'):
        path = str(Path(zone or '/etc/localtime').resolve())
        zone = path.split('/zoneinfo/', 1)[1] if '/zoneinfo/' in path else ''
    if not zone:
        try:
            zone = Path('/etc/timezone').read_text(encoding='utf-8').strip()
        except (OSError, UnicodeError):
            pass
    # A platform may not expose an IANA name (e.g. Windows). The client
    # can still render the current house time from the sampled UTC offset.
    if not re.fullmatch(r'(?:[A-Za-z0-9_+-]+/)*[A-Za-z0-9_+-]+', zone):
        zone = ''
    return {'zone':zone, 'offsetMinutes':int(offset.total_seconds()/60) if offset else 0,
            'today':local.date().isoformat()}


ROOT = Path(__file__).resolve().parent
STATIC = {
    'viewer': {'/':'index.html','/art/offline-full-preview.png':'art/offline-full-preview.png','/art/roborock.svg':'art/roborock.svg','/style.css':'style.css','/identity.css':'identity.css','/identity.js':'identity.js','/installed-warning.js':'installed-warning.js','/installed-alerts.css':'installed-alerts.css','/art/thunderstorm.svg':'art/thunderstorm.svg','/art/now.webp':'art/now.webp','/art/weather.webp':'art/weather.webp','/art/power.webp':'art/power.webp','/art/climate.webp':'art/climate.webp','/art/systems.webp':'art/systems.webp','/art/family.webp':'art/family.webp','/art/water.svg':'art/water.svg','/art/safety.svg':'art/safety.svg','/scene-data.js':'scene-data.js','/viewer.js':'viewer.js','/val-visit.js':'val-visit.js','/family-month.js':'family-month.js','/family-month.css':'family-month.css'},
    'admin': {'/':'index.html','/style.css':'style.css','/admin.js':'admin.js','/alert-preview-watch.png':'alert-preview-watch.png','/alert-preview-advisory.png':'alert-preview-advisory.png','/alert-preview-warning.png':'alert-preview-warning.png','/world.svg':'world.svg','/work-calendar-help.html':'work-calendar-help.html'},
}
for _racing_file in ('racing-frame.html','racing-frame.css','racing-frame.js','racing-view.js','racing-view.css'):
    STATIC['viewer']['/'+_racing_file]=_racing_file
del _racing_file
# Public current-condition art is served only for these bundled files.
for _name in ('cloudy','fog','hail','heavyRain','mix','night','partly','rain','snow','sunny','thunder','wind'):
    _art = f'art/weather-current/{_name}.webp'
    STATIC['viewer']['/'+_art] = _art
del _name, _art

SESSION_SECONDS = 8 * 60 * 60
DISPLAY_SECONDS = 365 * 24 * 60 * 60
DISPLAY_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
INGRESS_GATEWAY = '172.30.32.2'
INGRESS_PATH = re.compile(r'/api/hassio_ingress/[A-Za-z0-9_-]{8,160}')

BASE_POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


class App:
    def __init__(self, data, password, viewer_password, relay_socket, secure_cookies, artwork_dir=None, *, owned_relay_allowed=True):
        override = Path(artwork_dir) if artwork_dir else None
        self.store = Store(data, override/'layout.json' if override else None)
        self.artwork_dirs = (override/'artwork',self.store.directory/'artwork') if override else (self.store.directory/'artwork',)
        self.csrf = secrets.token_urlsafe(32)
        self.admin_sources = BoundedSemaphore(2)
        self.geocoder = BoundedSemaphore(1)
        self.password = password.encode()
        self.viewer_password = viewer_password.encode()
        self.household_owner = Ownership(self.store.directory,'')
        self.household_owner.file=self.store.directory/'household-password.json'
        try:
            if self.household_owner.file.exists():
                if self.household_owner.file.is_symlink() or not owner_private(self.household_owner.file):
                    raise ValueError('Unsafe household credential file')
                self.household_owner.prepare('127.0.0.1',False)
        except (OSError, ValueError, KeyError, TypeError):
            self.household_owner.record=None
        self.relay_socket = relay_socket
        self.local_camera_preview_ready=False
        self.owned_relay=OwnedCameraRelay(self.store.directory,allowed=lambda:owned_relay_allowed and self.camera_view_available())
        self.camera_change=Lock()
        self.secure_cookies = secure_cookies
        self.sessions = {}
        self.tempest=None
        self.windows_tempest=None
        self.sources = CachedSources()
        self.fast_feed = FastFeed()
        self.fast_clients = BoundedSemaphore(4)
        self.power_history = PowerHistory()
        self.laundry_sources = LaundrySources()
        self.homewatch_sources = HomeWatchSources()
        self.roborock_sources = RoborockSources()
        self.robot_maps = RobotMapCache()
        self.local_addons = LocalCards(self.store.directory,SCENES)
        self.addon_sources = AddonSources()
        self.weather = PointWeather()
        self.media = BoundedSemaphore(12)
        self.camera_clients_lock = Lock()
        self.camera_clients = set()
        self.lock = Lock()
        self.rehearsal = None
        self.racing=RacingReceiver()
        self.racing_change=Lock()
        self.racing_config=None
        self.racing_error=False
        self.racing_clients=BoundedSemaphore(2)
        self.sync_racing()
        self.sign_in = None
        self.supervisor_read_source = None
        self.display_digest = ''
        self.display_path = self.store.directory/'display-key.sha256'
        try:
            if not self.display_path.is_symlink() and owner_private(self.display_path) and self.display_path.stat().st_size==64:
                saved=self.display_path.read_text('ascii')
                if re.fullmatch(r'[0-9a-f]{64}',saved):
                    self.display_digest=saved
        except (OSError,UnicodeError):
            pass

    def issue_display(self, revoke=False):
        key='' if revoke else secrets.token_urlsafe(32)
        digest='' if revoke else hashlib.sha256(key.encode()).hexdigest()
        with self.lock:
            if revoke:
                self.display_path.unlink(missing_ok=True)
            else:
                atomic_private(self.display_path, digest.encode('ascii'))
            self.display_digest=digest
        return key

    def display_session(self, key):
        if not isinstance(key,str) or not DISPLAY_TOKEN.fullmatch(key):
            return False
        with self.lock:
            valid=hmac.compare_digest(hashlib.sha256(key.encode()).hexdigest(),self.display_digest)
        return valid and self.store.snapshot()['settings']['flags']['allowPrivate']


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

    def ha_source(self, document, *, ingress_discovery=False, allow_supervisor=True):
        settings=document['settings']
        if (allow_supervisor and self.supervisor_read_source and
                (settings['useHomeAssistant'] or ingress_discovery) and not settings['ha_url'] and not document['secrets']['ha_token']):
            return {**document, 'revision':(document['revision'],'haos'),
                    'settings':{**settings,'ha_url':SUPERVISOR_CORE,'useHomeAssistant':True},
                    'secrets':{**document['secrets'],'ha_token':self.supervisor_read_source}}
        if self.sign_in:
            token, generation = self.sign_in.token(document['settings'])
            # Keep the settings revision intact for private-snapshot authorization.
            return {**document, 'revision':(document['revision'],generation,bool(token)),
                    'secrets':{**document['secrets'], **({'ha_token':token} if token else {})}}
        return document

    def camera_view_available(self):
        return bool(self.viewer_password or self.local_camera_preview_ready or getattr(self,"scoped_wallboard_ready",False))

    def sync_racing(self):
        with self.racing_change:
            settings=self.store.snapshot()['settings']
            config=settings['racing']
            desired=(config['source'],config['port'],config['game'],config['grace']) if config['enabled'] and not settings['flags']['guestMode'] else None
            if desired==self.racing_config and not self.racing_error:return
            self.racing.stop();self.racing_config=None;self.racing_error=False
            if desired:
                try:self.racing.start(*desired)
                except (OSError,ValueError):
                    self.racing_error=True
                    return
            self.racing_config=desired

    def racing_status(self):
        snapshot=self.racing.snapshot()
        return {'listening':snapshot['enabled'],'error':self.racing_error,
                'validPackets':snapshot['valid_packets'],'rejectedPackets':snapshot['rejected_packets']}

    def close_camera_relay(self):
        with self.camera_change:
            self.owned_relay.close()

    def camera_available(self,key,document):
        slot=CAMERAS.index(key)+1
        if self.owned_relay.desired(slot):
            return slot in self.owned_relay.managed_slots()
        alias=document['settings']['cameraAliases'][key]
        return bool(self.relay_socket if alias else document['secrets'][key])

    def guest_mode(self):
        return self.store.snapshot()['settings']['flags']['guestMode']

    def camera_client_active(self, revision, token, open_tv=False):
        current=self.store.snapshot()
        flags=current['settings']['flags']
        return (current['revision']==revision and (open_tv or flags['allowPrivate']) and not flags['guestMode']
                and (token is None or self.session(token)))

    def add_camera_client(self, connection, revision, token, open_tv=False):
        with self.camera_clients_lock:
            if not self.camera_client_active(revision,token,open_tv):
                return False
            self.camera_clients.add(connection)
            return True

    def forget_camera_client(self, connection):
        with self.camera_clients_lock:
            self.camera_clients.discard(connection)

    def cut_private_camera_clients(self):
        # Break even a stream waiting for upstream bytes; queued bytes can't be retracted.
        with self.camera_clients_lock:
            for connection in tuple(self.camera_clients):
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def tempest_status(self):
        current=self.store.snapshot()
        status=(self.tempest.status(candidates=True) if self.tempest else
                {'status':'unavailable' if self.windows_tempest and self.windows_tempest.invalid else 'off',
                 'station':None,'candidates':[],'active':False})
        return {**status,'revision':current['revision'],'source':current['settings']['weather']['temperatureSource'],
                'needsWindowsAdapter':bool(self.windows_tempest),
                'networkMessage':self.windows_tempest.message if self.windows_tempest else '',
                'networkPending':bool(self.windows_tempest and self.windows_tempest.pending),
                'windowsAdapters':self.windows_tempest.options if self.windows_tempest else [],
                'windowsAdapter':self.windows_tempest.choice if self.windows_tempest else None}

    def close_tempest(self):
        with self.camera_change:
            if self.windows_tempest:self.windows_tempest.cancel_check()
            if self.tempest:self.tempest.close()

    def _start_windows_tempest_check(self, requested=None):
        # Caller owns camera_change. Only the read-only inventory runs outside
        # that lock, and a generation + revision check prevents a cancelled or
        # stale operation opening UDP after a later request or settings change.
        from windows_tempest_admin import adapter_choices
        from tempest_windows import InventoryError
        admin=self.windows_tempest
        if admin.worker_running:
            if not admin.pending:
                admin.message='The previous Windows network check is finishing. Retry Listen shortly.'
            return
        snapshot=self.store.snapshot()
        revision=snapshot['revision']
        resuming=snapshot['settings']['weather']['temperatureSource']=='tempest'
        if self.tempest:self.tempest.close()
        self.tempest=None
        admin.generation+=1
        generation=admin.generation
        admin.invalid=True
        admin.pending=True
        admin.worker_running=True
        admin.choice=None
        admin.options=[]
        admin.message='Checking Windows Private adapter and default route. The first check may take up to 45 seconds.'

        def verify():
            options=[]
            failure=None
            try:
                options=adapter_choices()
            except InventoryError as e:
                failure=str(e)
            except Exception:
                failure='Windows could not verify a physical Private default route. Check network permissions and retry Listen.'
            with self.camera_change:
                try:
                    if admin.generation!=generation or not admin.pending:
                        return
                    if self.store.snapshot()['revision']!=revision:
                        admin.message='Settings changed during network verification. Retry Listen.'
                        return
                    if failure:
                        admin.message=failure
                        return
                    if not options:
                        admin.message='No eligible home route. Connect to Private Wi-Fi or Ethernet on the Hub network, then retry Listen.'
                        return
                    try:
                        if resuming:
                            self.tempest=admin.resume(options)
                        elif len(options)>1 and requested is None:
                            admin.options=[choice for choice,_ in options]
                            admin.message='More than one home route has equal priority. Choose the Hub network, then listen again.'
                            return
                        else:
                            pair=next((pair for pair in options if pair[0]==(requested if requested is not None else options[0][0])),None)
                            if pair is None:
                                admin.message='The network changed. Retry Listen on your home network.'
                                return
                            self.tempest=admin.controller(*pair)
                            self.tempest.listen()
                        if self.tempest.status()['status']=='unavailable':
                            admin.message='Windows could not open or maintain the private Tempest UDP listener on port 50222. Check whether another listener is using that port.'
                    except (OSError,ValueError,TypeError):
                        if self.tempest:self.tempest.close()
                        self.tempest=None
                        admin.invalid=True
                        admin.choice=None
                        admin.message=('Saved station network unavailable. Reconnect or disconnect Tempest before choosing a new station.'
                                       if resuming else 'Could not open the approved Private Tempest adapter or private settings. Retry Listen.')
                finally:
                    admin.worker_running=False
                    if admin.generation==generation:
                        admin.pending=False
        try:
            Thread(target=verify,name='rvl-tempest-windows-inventory',daemon=True).start()
        except RuntimeError:
            admin.pending=False
            admin.worker_running=False
            admin.message='Windows network verification could not start. Retry Listen.'

    def tempest_source_action(self, data):
        if not isinstance(data,dict):
            raise ValueError
        action=data.get('action')
        with self.camera_change:
            if self.windows_tempest and action=='cancel' and set(data)=={'action'}:
                self.windows_tempest.cancel_check()
                if self.tempest and not self.tempest.status()['active']:
                    self.tempest.close()
                    self.tempest=None
                    self.windows_tempest.choice=None
                self.windows_tempest.message=''
                self.windows_tempest.invalid=False
                return self.tempest_status()
            if self.windows_tempest and action=='listen' and set(data) in ({'action'},{'action','adapter'}):
                if 'adapter' in data and not isinstance(data['adapter'],dict):raise ValueError
                if self.tempest and self.tempest.status()['status'] in ('selected','listening'):return self.tempest_status()
                self._start_windows_tempest_check(data.get('adapter'))
                return self.tempest_status()
            if action=='listen' and set(data)=={'action'}:
                if self.tempest is None:raise ValueError
                self.tempest.listen()
            elif action in ('choose','disconnect') and set(data)==(
                    {'action','station','revision'} if action=='choose' else {'action','revision'}):
                current=self.store.snapshot()
                if type(data['revision']) is not int or current['revision']!=data['revision']:
                    return None
                settings=current['settings']
                if action=='choose':
                    if self.tempest is None:raise ValueError('Start bounded Tempest discovery first.')
                    if self.windows_tempest:
                        from windows_tempest_admin import adapter_choices
                        if (self.windows_tempest.choice,self.tempest.scope) not in adapter_choices():
                            self.tempest.close()
                            raise ValueError
                    self.tempest.choose(data['station'])
                    settings['weather']['temperatureSource']='tempest'
                elif settings['weather']['temperatureSource']=='tempest':
                    settings['weather']['temperatureSource']='nws'
                chosen=False
                try:
                    chosen=self.store.update(current['revision'],settings,{})
                    if not chosen:
                        return None
                finally:
                    if self.tempest and ((action=='choose' and not chosen) or (action=='disconnect' and chosen)):
                        self.tempest.deactivate()
            else:
                raise ValueError
            if action=='disconnect' and self.windows_tempest:
                self.windows_tempest.cancel_check()
                self.windows_tempest.message=''
                self.windows_tempest.choice=None
                self.windows_tempest.invalid=False
                self.tempest=None
            return self.tempest_status()

    def save_with_camera_relay(self,data):
        with self.camera_change:
            before=self.store.snapshot()
            if type(data['revision']) is not int or before['revision']!=data['revision']:
                return False
            old_source=before['settings']['weather']['temperatureSource']
            new_source=data['settings']['weather']['temperatureSource']
            if new_source=='tempest' and old_source!='tempest':
                raise ValueError('Choose a direct Tempest station first.')
            close_tempest=bool(self.tempest and new_source!='tempest' and
                               (self.windows_tempest or old_source=='tempest' or old_source!=new_source))
            entering_guest=(not before['settings']['flags']['guestMode']
                            and data['settings']['flags'].get('guestMode') is True)
            if 'cameraRelay' not in data:
                committed=self.store.update(data['revision'],data['settings'],data['secrets'])
                if committed:self.robot_maps.clear()
                if committed and entering_guest:
                    self.cut_private_camera_clients()
                if committed and close_tempest:
                    self.tempest.deactivate()
                return committed
            cleaned(data['settings'],before['secrets'] | data['secrets'])
            chosen=camera_draft(before['cameraRelay'],data['cameraRelay'],len(CAMERAS))
            # Prepare and verify the replacement before changing saved or running state.
            candidate=self.owned_relay.prepare(chosen)
            committed=False
            try:
                committed=self.store.update(data['revision'],data['settings'],data['secrets'],camera_relay=chosen)
                if committed:
                    self.robot_maps.clear()
                    if close_tempest:
                        self.tempest.deactivate()
                    if entering_guest:
                        self.cut_private_camera_clients()
                    self.owned_relay.adopt(chosen,candidate)
                return committed
            finally:
                if not committed and candidate:
                    candidate.close()

    def wallboard_document(self, open_tv=False):
        document=self.store.snapshot()
        if not open_tv:return document
        settings=document['settings']
        return {**document,'settings':{**settings,'flags':{**settings['flags'],'allowPrivate':True}}}

    def report(self, guest, *, preview=False, sample=False, display=False, local_board=False, single=False, scoped=False, ingress_preview=False, addon_tv=False, history_allowed=True, private_view=False, racing_scope=False, open_tv=False):
        document = self.wallboard_document(open_tv and single and scoped and not addon_tv)
        settings, secrets = document['settings'], document['secrets']
        guest_mode=settings['flags']['guestMode']
        self.fast_feed.invalidate(document['revision'],settings['flags']['allowPrivate'] and not guest_mode)
        guest=guest or guest_mode or not settings['flags']['allowPrivate']
        # Same-machine board adds only authorized calendars. All other private
        # fields still require their prior authenticated routes.
        local_calendars={'calendar','work'} if (local_board and not guest_mode and
                          settings['flags']['allowPrivate'] and not sample and not preview) else set()
        if single:
            guest=not (scoped and private_view and settings['flags']['allowPrivate'] and not guest_mode)
        elif local_board:guest=True
        private_weather=not (guest or preview or sample)
        selected_tempest=private_weather and settings['weather']['temperatureSource']=='tempest'
        local_station=self.tempest if selected_tempest else None
        addons=self.local_addons.select(settings['customCards'])[0] if not (guest or preview or sample or display) else []
        all_cards=settings['customCards']+addons
        calendar_masked=bool(guest_mode and not sample and any(
            row['enabled'] and row['id']=='calendar' for row in settings['scenes']) and secrets['family_ical'])
        camera_keys = CAMERAS[:settings['cameraCount']]
        def camera_available(key):
            return (not single or self.owned_relay.desired(CAMERAS.index(key)+1)) and self.camera_available(key,document)
        enabled = [row for row in settings['scenes']
                   if row['enabled'] or (sample and row['id'] not in ('work','cameras'))]
        if guest or display:
            hidden = (('work','cameras') if sample else ('calendar','work','cameras')) if guest else ('cameras',)
            enabled = [row for row in enabled if row['id'] not in hidden or
                       (row['id']=='calendar' and calendar_masked) or row['id'] in local_calendars]
        source_document = self.ha_source(document,allow_supervisor=(ingress_preview or (addon_tv and single and scoped and not guest)) and not guest_mode) if not sample and not (single and guest) else document
        has_ha = bool((not single or not guest) and source_document['settings']['useHomeAssistant'] and source_document['settings']['ha_url'] and source_document['secrets']['ha_token'])
        location_set = bool(settings['weather']['enabled'] and settings['weather']['latitude'] is not None
                            and settings['weather']['longitude'] is not None)
        def configured(scene):
            if sample or (calendar_masked and scene=='calendar'):
                return True
            keys = {k for k,(page,_) in METRICS.items() if page == scene}
            if scene == 'now':
                keys.update(('outside','indoor','demand'))
            if scene in ('now','weather') and (location_set or (local_station and local_station.station)):
                return True
            if not private_weather:
                keys={key for key in keys if key!='outside' and not key.startswith('weather_')}
            if (not guest or scene in local_calendars) and ((scene=='calendar' and secrets['family_ical']) or
                    (scene=='work' and secrets['work_ical'])):
                return True
            if scene == 'cameras':
                return any(camera_available(k) for k in camera_keys)
            if has_ha and any(settings['mapping'][key] for key in keys):
                return True
            return has_ha and any(row['enabled'] and row['scene']==scene and (not guest or (preview and not guest_mode) or row['guest'])
                                  for row in all_cards)
        scenes = [dict(row, title='Family Calendar' if calendar_masked and row['id']=='calendar'
                       else LABELS[row['id']] if single and guest else settings['pageCopy'][row['id']]['name'],
                       headline='' if (single and guest) or (calendar_masked and row['id']=='calendar')
                       else settings['pageCopy'][row['id']]['headline'],
                       configuration='configured' if configured(row['id']) else 'unconfigured') for row in enabled]
        laundry_allowed=(not sample and not display and not guest_mode and settings['flags']['allowPrivate']
                         and (not guest or ingress_preview) and has_ha and any(
                             settings['mapping'][key] for key in ('washer_status','washer_power','dryer_status','dryer_power')))
        watch_allowed=(not sample and not display and not guest_mode and settings['flags']['allowPrivate']
                       and (not guest or ingress_preview) and has_ha and bool(settings['mapping']['alarm_state']))
        robot_allowed=(not sample and not display and not guest_mode and settings['flags']['allowPrivate']
                       and (not guest or ingress_preview) and has_ha and single and scoped and robot_map_selected(source_document,ha_origin) is not None)
        if not robot_allowed:
            scenes=[row for row in scenes if row['id']!='roborock']
        if not watch_allowed:
            scenes=[row for row in scenes if row['id']!='homewatch']
        if not laundry_allowed:
            scenes=[row for row in scenes if row['id']!='laundry']
        module_ids={'domestic','printer','infrastructure'}
        modules_allowed=not (sample or display or guest or guest_mode) and has_ha and bool(settings['flags']['allowPrivate'])
        if not modules_allowed:
            scenes=[row for row in scenes if row['id'] not in module_ids]
        else:
            scenes=[row for row in scenes if row['id'] not in module_ids or row['configuration']=='configured']
        published_scenes = {row['id'] for row in scenes}
        configured_scenes = {row['id'] for row in scenes if row['configuration']=='configured'}
        data = {} if sample or (single and guest) else self.sources.read(source_document)
        fast_cursor=None
        fast_allowed=(not sample and not display and not guest_mode and settings['flags']['allowPrivate']
                      and has_ha and (not guest and not preview or ingress_preview)
                      and 'power' in configured_scenes and configured_fields(settings)
                      and self.sources.ready(source_document))
        if fast_allowed:
            credential=source_document['secrets']['ha_token']
            builtin=isinstance(credential,SupervisorReadSource)
            self.fast_feed.configure(document['revision'],source_document['revision'],source_document['settings'],
                                     credential.event_credential() if builtin else credential,supervisor=builtin)
            fast_snapshot=self.fast_feed.current(document['revision'],source_document['revision'])
            if fast_snapshot is not None:data,fast_cursor=overlay_fast_power(source_document,data,fast_snapshot)
        history=None
        demand_live=('power' in configured_scenes and has_ha and settings['mapping']['demand']
                     and 0<=time()-data.get('_demand_time',0)<=900)
        if not sample and not demand_live:
            for key in ('power','now'):
                if key in data:
                    data={**data,key:[r for r in data[key] if not isinstance(r,(tuple,list)) or not r or r[0]!='Demand']}
        if (single and scoped and not guest and not sample and not display and not preview
                and history_allowed and demand_live and isinstance(source_document['secrets']['ha_token'],str)):
            history=self.power_history.read(source_document)
        if 'laundry' in published_scenes:
            data={**data,**self.laundry_sources.read(source_document)}
        if 'homewatch' in published_scenes:
            data={**data,**self.homewatch_sources.read(source_document)}
        if 'roborock' in published_scenes:
            data={**data,**self.roborock_sources.read(source_document)}
        addon_cards={}
        if addons and has_ha:
            addon_document={**source_document,'settings':{**source_document['settings'],'customCards':addons}}
            addon_cards=self.addon_sources.read(addon_document).get('custom_cards',{})
        weather = {'enabled':False} if sample else self.weather.poll(settings['weather'])
        # Keep station names, weather entity readings and failover notices on private displays.
        weather_data=data if private_weather else {}
        prefs=settings['weather'] if private_weather else {**settings['weather'],'temperatureSource':'nws','fallback':False}
        if selected_tempest:
            prefs={**prefs,'temperatureSource':'nws','fallback':False}
        outside = choose_outside(prefs,weather,weather_data if not selected_tempest else {})
        if selected_tempest and outside:
            outside={**outside,'notice':'Local station unavailable · showing NWS readings'}
        weather['current']=current_weather(
            weather,weather_data if not selected_tempest else {},outside,source_prefs=settings['weather'] if private_weather else None,
            mapped_weather=(key for key,value in settings['mapping'].items()
                            if private_weather and has_ha and value and key.startswith('weather_')))
        current=local_station.view(weather) if local_station else None
        if current is not None:
            outside=current['temperature']
            if current['notice'] and outside:
                outside={**outside,'notice':current['notice']}
            weather['current'].update(temperature=outside,metrics=current['metrics'],
                                      temperatureNotice=current['notice'],metricNotice='')
        elif selected_tempest and not outside:
            weather['current']['temperatureNotice']='Current weather readings unavailable'
        if not private_weather:
            data={k:v for k,v in data.items() if k not in ('outside_reading','weather_readings')}
        weather.pop('observation',None)
        selected_cards={}
        for row in all_cards:
            if (not row['enabled'] or row['scene'] not in published_scenes
                    or (calendar_masked and row['scene']=='calendar')
                    or (guest and (guest_mode or not preview) and not row['guest'])):
                continue
            result=addon_cards.get(row['id']) if row in addons else (data.get('custom_cards') or {}).get(row['id'])
            if not sample and not has_ha:
                continue
            card=result if result and not sample else render_card(row,sample=sample)
            if not sample and (row['scene'] in ('now','power','backup') or row.get('hideUnavailable')) and card.get('status')!='Live reading':
                continue
            if row in addons:card={**card,'addon':'local','source':'Local add-on · Home Assistant'}
            selected_cards.setdefault(row['scene'],[]).append(card)
        # A printer page in active-only mode is shown only on an explicit,
        # fresh, configured status card; a missing or unsupported reading fails closed.
        if 'printer' in published_scenes and settings['printerVisibility']=='active':
            activity_id=settings['printerActivityCard']
            activity_exists=any(row['id']==activity_id and row['scene']=='printer' and row['enabled'] and row['mode']=='status'
                                for row in settings['customCards'])
            activity=next((card for card in selected_cards.get('printer',[]) if card['id']==activity_id),None) if activity_exists else None
            if not activity or activity.get('status')!='Live reading' or str(activity.get('value','')).lower() not in (
                    'printing','running','active','preparing','preheating','heating','warming','paused','error'):
                scenes=[row for row in scenes if row['id']!='printer']
                published_scenes.discard('printer')
                configured_scenes.discard('printer')
                selected_cards.pop('printer',None)
        calendar_data = {'calendar':{'status':'guest'}} if calendar_masked else {}
        for scene, key in (('calendar','family_ical'),('work','work_ical')):
            if (not guest or scene in local_calendars) and scene in published_scenes and secrets[key]:
                rows = data.get(scene)
                calendar_data[scene] = {'status':'unavailable' if rows is None else 'connected',
                                        **(rows if isinstance(rows,dict) else {'events':rows or []})}
        cameras = []
        if 'cameras' in published_scenes:
            cameras = [
                {'id':key, 'label':settings['cameraLabels'][key],
                 'configured':True}
                for key in camera_keys if camera_available(key)
            ]
        with self.lock:
            rehearsal = self.rehearsal
            if rehearsal and rehearsal['expires'] <= int(time()*1000):
                self.rehearsal = rehearsal = None
        # Cursor only tells an authenticated viewer that the ordinary projection
        # may have changed. It contains no entity data, and cannot bypass a warning.
        fast_safe=(not rehearsal and (weather.get('enabled') is False or
                    (weather.get('coverage')=='verified' and weather.get('alerts',{}).get('status')=='live'
                     and not any(a.get('tier')=='warning' for a in weather.get('alerts',{}).get('value',[]) if isinstance(a,dict)))))
        if not fast_safe:fast_cursor=None
        home_clock=house_clock()
        val_ready = {} if rehearsal and settings['flags']['rehearsals'] and not sample else val_evidence(
            {**settings, 'flags':{**settings['flags'], 'sampleReadings':sample}}, data, weather, outside=outside, sample=sample,
            reviewed_context=not (guest_mode or guest or sample or preview or display or rehearsal))
        artwork = settings['artwork'] if not guest_mode and (not single or not guest) else ''
        # If an Admin save overlapped projection, do not send the old private snapshot.
        if not guest_mode and self.guest_mode():
            return self.report(True,preview=preview,sample=False,display=display,single=single,scoped=False)
        if (fast_allowed or local_calendars or laundry_allowed or watch_allowed or modules_allowed or (single and not guest)) and self.store.snapshot()['revision']!=document['revision']:
            return self.report(True,single=single,scoped=False)
        return {
            'revision':document['revision'],'guestMode':guest_mode,
            'privateAllowed':(not guest if single else settings['flags']['allowPrivate'] and not guest_mode and bool(self.viewer_password)),
            'signInAvailable':bool(self.viewer_password) and not local_board and not single,
            'singleWallboard':single, 'wallboardGuest':guest if single else None, 'brand':settings['brand'],
            'welcomeText':'Your local station for weather and household updates.' if single and guest else settings['welcomeText'], 'linkedHA':has_ha and not sample if single else settings['useHomeAssistant'] and not sample, 'theme':settings['theme'], 'timeFormat':settings['timeFormat'], 'temperatureUnit':settings['temperatureUnit'],
            'artwork': ('artwork' if preview else '/household/artwork' if single and private_view else '/artwork') if self.artwork(artwork) else None,
            'scenes':scenes, 'sampleReadings':sample, 'customCards':selected_cards,
            'robotMap':bool(single and scoped and not guest and 'roborock' in published_scenes
                            and robot_map_selected(source_document,ha_origin)),
            'val':val_captions(settings, configured_scenes, val_ready),
            'video':settings['video'] if not single and settings['flags']['weatherVideo'] and not guest else '',
            'warningVideo':settings['warningVideo'] if not (single and scoped) and not sample and settings['flags']['showWarningVideo'] else '',
            'watchVideo':settings['watchVideo'] if not (single and scoped) and not sample and settings['flags']['showWatchVideo'] else '',
            'weatherGraphics':settings['weatherGraphics'], 'displayMotion':settings['displayMotion'], 'seasonalTheme':settings['seasonalTheme'],
            'racing':({'enabled':True,'view':settings['racing']['view']} if settings['racing']['enabled'] and self.racing.snapshot()['enabled']
                      and not (sample or preview or display or guest_mode) and
                      (racing_scope or (not guest and settings['flags']['allowPrivate'])) else {'enabled':False}),
            'weatherPresentation':{key:settings['flags'][key] for key in ('showWeatherNotices','interruptWeatherWarnings','weatherChime')},
            **({'powerHistory':history} if history else {}),
            **({'instantPower':fast_cursor} if fast_cursor else {}),
            'comfortAirMapped':bool(has_ha and 'comfort' in published_scenes and settings['mapping']['comfort_co2'] and not sample and (not guest or ingress_preview) and not display),
            'cards':{key:(value if key!='comfort' or ((not guest or ingress_preview) and not display) else
                          [row for row in value if not isinstance(row,(list,tuple)) or not row or row[0]!='Indoor CO₂'])
                     for key,value in data.items() if key in published_scenes and key not in ('work','calendar')},
            'calendars':calendar_data, 'familyLayout':settings['familyLayout'], 'familyToday':home_clock['today'], 'houseClock':home_clock, 'weather':weather, 'outside':outside,
            'workLayout':settings['workLayout'] if 'work' in published_scenes else None,
            'cameras':cameras, 'camerasPerPage':settings['camerasPerPage'] if cameras else 0, 'serverNow':int(time()*1000), 'rehearsal':rehearsal if settings['flags']['rehearsals'] and not sample else None,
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
        if getattr(self.server,'single_wallboard',False):
            policy += "; img-src 'self'; media-src 'self'; frame-src 'self'"
        elif self.server.role == 'viewer' or (self.server.role=='ingress' and self.route_path().startswith('/preview/')):
            policy=policy.replace("script-src 'self'","script-src 'self' https://www.youtube.com https://s.ytimg.com")
            policy += "; img-src 'self'; media-src 'self'; frame-src 'self' https://www.youtube-nocookie.com"
        elif self.server.role in ('admin','ingress'):
            policy += "; img-src 'self'"
        if self.server.role=='ingress':
            policy=policy.replace("frame-ancestors 'none'","frame-ancestors 'self'")
        if self.route_path()=='/racing-frame.html':
            policy=policy.replace("frame-ancestors 'none'","frame-ancestors 'self'")
        self.send_header('Content-Security-Policy',policy)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','SAMEORIGIN' if self.server.role=='ingress' or self.route_path()=='/racing-frame.html' else 'DENY')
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

    def cookie(self, name=None):
        if name is None:
            name='rvl_local_preview' if getattr(self.server,'preview_owner',None) else 'rvl_household'
        try:
            value = SimpleCookie(self.headers.get('Cookie','')).get(name)
            return value.value if value else ''
        except CookieError:
            return ''

    def session_cookie(self, token, lifetime):
        name='rvl_local_preview' if getattr(self.server,'preview_owner',None) else 'rvl_household'
        cookie = f'{name}={token}; Path=/household/; Max-Age={lifetime}; HttpOnly; SameSite=Strict'
        if self.server.app.secure_cookies:
            cookie += '; Secure'
        return cookie

    def display_transport(self):
        host=self.server.server_address[0]
        return self.server.app.secure_cookies or (host in ('127.0.0.1','::1') and self.client_address[0] in ('127.0.0.1','::1'))

    def display_cookie(self, token, lifetime):
        base=f'rvl_display={token}; Path=/display/; Max-Age={lifetime}; HttpOnly; SameSite=Strict'
        return base+('; Secure' if self.server.app.secure_cookies else '')

    def owner_client_allowed(self):
        if getattr(self.server,'loopback_owner',False):
            return self.client_address[0]=='127.0.0.1'
        try:
            private_address(self.client_address[0])
            return True
        except ValueError:
            return False

    def authorized(self):
        if self.server.role=='ingress':
            if self.client_address[0]==self.server.gateway and self.ingress_path():
                return True
            self.json_response(403, {'error':'Open the app through Home Assistant Ingress.'})
            return False
        if getattr(self.server,'owner',None) and not self.owner_client_allowed():
            self.json_response(403, {'error':'Admin is available only within the selected private scope.'})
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
        app=self.server.app
        if app.guest_mode():
            return self.json_response(404,{'error':'Artwork not found.'})
        before=app.store.snapshot()
        name=before['settings']['artwork']
        file=app.artwork(name)
        if file:
            content=file.read_bytes()
            after=app.store.snapshot()
            if (not after['settings']['flags']['guestMode'] and
                    (not getattr(self.server,'single_wallboard',False) or
                     (after['revision']==before['revision'] and (self.open_wallboard() or after['settings']['flags']['allowPrivate'])))):
                return self.send(200,content,mimetypes.guess_type(name)[0])
        self.json_response(404,{'error':'Artwork not found.'})

    def windows_tv_client_allowed(self):
        network=getattr(self.server,'private_tv_subnet',None)
        if network is None:return True
        try:return ipaddress.IPv4Address(self.client_address[0]) in network
        except ValueError:return False

    def local_plaintext_admin(self, host):
        return (host in ('127.0.0.1','::1') and self.client_address[0]==host
                and not isinstance(self.connection,ssl.SSLSocket))

    def device_draft_admin_origin(self):
        """Trust the actual listener/socket, not X-Forwarded-* or a client-provided host."""
        if self.server.role!='admin':
            return None
        owner=getattr(self.server,'owner',None)
        if getattr(self.server,'remote_admin_scope',None) is not None:
            return owner.endpoint if owner and owner.record and self.admin_lan_peer() else None
        host,port=self.server.server_address[:2]
        authority=('['+host+']' if ':' in host else host)+':'+str(port)
        if authority!=self.server.admin_host or self.headers.get_all('Host')!=[authority]:
            return None
        if self.local_plaintext_admin(host):
            return 'http://'+authority
        if (owner and owner.tls and isinstance(self.connection,ssl.SSLSocket)
                and owner.endpoint=='https://'+authority and owner.record and self.owner_client_allowed()):
            return owner.endpoint
        return None

    def local_wallboard(self):
        host,port=self.server.server_address[:2]
        authority='127.0.0.1:'+str(port)
        origin=self.headers.get_all('Origin')
        site=self.headers.get_all('Sec-Fetch-Site')
        return (getattr(self.server,'local_wallboard_enabled',False)
                and self.server.role=='viewer' and host==self.client_address[0]=='127.0.0.1'
                and self.headers.get_all('Host')==[authority]
                and (origin is None or origin==['http://'+authority])
                and (site is None or site==['same-origin'])
                and not any(name.lower()=='forwarded' or name.lower().startswith('x-forwarded-')
                            for name in self.headers))

    def setup(self):
        if getattr(self.server,'single_wallboard',False) or getattr(self.server,'remote_admin_scope',None):
            self.request.settimeout(6)
        super().setup()

    def handle(self):
        try:
            super().handle()
        except ssl.SSLError:
            if not (getattr(self.server,'single_wallboard',False) or getattr(self.server,'remote_admin_scope',None)):
                raise

    def exact_scope(self,authority,scheme,*,wallboard_entry=False):
        site=self.headers.get_all('Sec-Fetch-Site')
        ordinary=site in (None,['same-origin'],['none'])
        # Admin and the TV are separate ports. Only a top-level GET of
        # the read-only viewer document may cross that same-site boundary.
        standard_tv=getattr(self.server,'standard_tv',False) or getattr(self.server,'open_tv',False)
        entries=('/','/household/')
        if standard_tv:entries+=('/household','/household/guest','/household/guest/','/display','/display/')
        entry=(wallboard_entry and (site==['same-site'] or
               (standard_tv and site==['cross-site'])) and self.command=='GET'
               and self.route_path() in entries and self.headers.get_all('Origin') is None
               and self.headers.get_all('Sec-Fetch-Mode')==['navigate']
               and self.headers.get_all('Sec-Fetch-Dest')==['document'])
        return (self.headers.get_all('Host')==[authority]
                and self.headers.get_all('Origin') in (None,[scheme+'://'+authority])
                and (ordinary or entry)
                and not any(key.lower()=='forwarded' or key.lower().startswith('x-forwarded-')
                            for key in self.headers))

    def scoped_wallboard(self):
        if not getattr(self.server,'single_wallboard',False):
            return False
        authority=self.server.wallboard_authority
        if self.server.wallboard_tls:
            return (isinstance(self.connection,ssl.SSLSocket) and self.windows_tv_client_allowed()
                    and self.exact_scope(authority,'https',wallboard_entry=True))
        if getattr(self.server,'addon_tv',False):
            hosts=self.headers.get_all('Host') or []
            if len(hosts)!=1:return False
            host,sep,port=hosts[0].partition(':')
            if not sep or port!=str(self.server.server_port):return False
            try:
                private_address(host)
                peer=ipaddress.IPv4Address(private_address(self.client_address[0]))
                allowed=self.server.private_tv_subnet or ipaddress.IPv4Network(host+'/24',strict=False)
                if peer not in allowed or ipaddress.IPv4Address(host) not in allowed:return False
            except ValueError:
                return False
            return self.exact_scope(hosts[0],'http')
        if getattr(self.server,'private_tv_subnet',None) is not None:
            return (self.windows_tv_client_allowed() and not isinstance(self.connection,ssl.SSLSocket)
                    and self.exact_scope(authority,'http',wallboard_entry=getattr(self.server,'open_tv',False)))
        return (self.client_address[0]==self.server.server_address[0]=='127.0.0.1'
                and self.exact_scope(authority,'http',wallboard_entry=True))

    def admin_lan_peer(self):
        scope=getattr(self.server,'remote_admin_scope',None)
        if scope is None:
            return True
        try:
            return (isinstance(self.connection,ssl.SSLSocket)
                    and ipaddress.IPv4Address(self.client_address[0]) in scope
                    and self.exact_scope(self.server.admin_host,'https'))
        except ValueError:
            return False

    def tempest_admin_allowed(self):
        owner=getattr(self.server,'owner',None)
        origin=self.device_draft_admin_origin()
        app=self.server.app
        if not origin or not owner or not owner.record or origin!=owner.endpoint:return False
        if app.windows_tempest:
            return bool(self.server.role=='admin' and getattr(self.server,'loopback_owner',False)
                        and self.local_plaintext_admin('127.0.0.1') and self.exact_scope(self.server.admin_host,'http'))
        return bool(app.tempest and (origin.startswith('https://') or
                    (getattr(self.server,'loopback_owner',False) and self.exact_scope(self.server.admin_host,'http'))))

    def private_wallboard_transport(self):
        if getattr(self.server,'addon_tv',False) or not self.scoped_wallboard():
            return False
        return bool(self.server.wallboard_tls or
                    (self.server.server_address[0]=='127.0.0.1' and self.client_address[0]=='127.0.0.1'
                     and not getattr(self.server,'private_tv_subnet',None)))

    def open_wallboard(self):
        return bool(getattr(self.server,'open_tv',False) and self.scoped_wallboard())

    def private_wallboard(self):
        if self.open_wallboard():
            return not self.server.app.guest_mode()
        if getattr(self.server,'standard_tv',False):
            return False
        owner=self.server.app.household_owner
        return bool(self.private_wallboard_transport() and owner.record and not owner.limited(self.client_address[0])
                    and self.credentials(b'household',b'',lambda p:owner.verify(p,self.client_address[0])))

    def serve_robot_map(self):
        app=self.server.app
        if self.address().query or not self.private_wallboard():
            return self.json_response(404,{'error':'Map unavailable.'})
        def pick_now():
            return robot_map_selected(app.ha_source(app.wallboard_document(self.open_wallboard())),ha_origin)
        expected=pick_now()
        if expected is None:
            return self.json_response(404,{'error':'Map unavailable.'})
        body=app.robot_maps.get(expected)
        # Recheck after upstream I/O; Guest or disabling the page also clears
        # any active map client and cancels in-memory reuse.
        if (not body or not self.private_wallboard() or pick_now()!=expected
                or not app.robot_maps.register(self.connection,expected)):
            return self.json_response(404,{'error':'Map unavailable.'})
        try:
            self.connection.settimeout(3)
            if pick_now()==expected:
                return self.send(200,body,'image/png')
        except (OSError,TimeoutError):
            pass
        finally:
            app.robot_maps.release(self.connection)

    def racing_tv_scope(self):
        # Explicit local-only access does not grant access to any HA or camera data.
        if not getattr(self.server,'single_wallboard',False) or not self.scoped_wallboard():return False
        cfg=self.server.app.store.snapshot()['settings']['racing']
        if cfg['tvAddress'] and cfg['tvAddress']!=self.client_address[0]:return False
        if self.client_address[0]==self.server.server_address[0]=='127.0.0.1':return True
        # A LAN racing viewer requires owner opt-in AND the exact configured TV subnet.
        return cfg['audience']=='approved_tv' and getattr(self.server,'private_tv_subnet',None) is not None

    def fast_event_wait(self,authorize):
        app=self.server.app
        # Same-origin authenticated read only; no cross-origin triggering.
        if self.headers.get_all('Sec-Fetch-Site') not in (None,['same-origin']) or not authorize():
            return self.json_response(403,{'error':'Viewer authorization required.'})
        query=self.address().query
        try:q=parse_qs(query,max_num_fields=2,keep_blank_values=True,strict_parsing=True) if len(query)<=128 else {}
        except ValueError:q={}
        boots,sequences=q.get('boot',[]),q.get('since',[])
        if set(q)!={'boot','since'} or len(boots)!=1 or len(sequences)!=1 or not re.fullmatch(r'[a-f0-9]{32}',boots[0]) or not re.fullmatch(r'[0-9]{1,16}',sequences[0]):
            return self.json_response(400,{'error':'Invalid viewer cursor.'})
        document=app.store.snapshot()
        revision=document['revision'];flags=document['settings']['flags']
        if flags['guestMode'] or not flags['allowPrivate'] or not configured_fields(document['settings']):
            return self.json_response(403,{'error':'Private viewer unavailable.'})
        if not app.fast_clients.acquire(blocking=False):
            return self.json_response(503,{'error':'Viewer wait limit reached.'})
        try:
            current=app.fast_feed.wait(revision,boots[0],int(sequences[0]),timeout=2)
            latest=app.store.snapshot()
            if latest['revision']!=revision or latest['settings']['flags']['guestMode'] or not latest['settings']['flags']['allowPrivate'] or not authorize():
                return self.json_response(403,{'error':'Viewer authorization changed.'})
            return self.json_response(200,current or {'available':False})
        finally:
            app.fast_clients.release()

    def racing_stream(self,authorize):
        app=self.server.app
        def allowed():
            settings=app.store.snapshot()['settings']
            private_scope=self.racing_tv_scope() or settings['flags']['allowPrivate'] or bool(getattr(self.server,'open_tv',False)
                          and getattr(self.server,'single_wallboard',False) and self.scoped_wallboard())
            return (settings['racing']['enabled'] and not settings['flags']['guestMode'] and private_scope
                    and (not settings['racing']['tvAddress'] or settings['racing']['tvAddress']==self.client_address[0])
                    and app.racing.snapshot()['enabled'] and authorize())
        if self.address().query or not allowed():
            return self.json_response(404,{'error':'Racing unavailable.'})
        if not app.racing_clients.acquire(blocking=False):
            return self.json_response(503,{'error':'Racing display limit reached.'})
        try:
            self.send_response(200)
            self.send_header('Content-Type','text/event-stream')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Connection','close')
            self.end_headers()
            self.connection.settimeout(2)
            start=monotonic();checked=start;last=None
            while monotonic()-start<120:
                now=monotonic()
                if now-checked>=1:
                    if not allowed():break
                    checked=now
                payload=app.racing.snapshot()
                if not payload['enabled']:break
                latest=payload['latest']
                # Send each fresh packet once; repeat the idle/hold signal every
                # 250 ms so the browser cannot continue a stale takeover.
                key=(latest.get('timestamp_ms'),latest.get('mode'),latest.get('fresh'),
                     int(now*4) if not latest.get('fresh') else None)
                if key!=last:
                    body=json.dumps(payload,allow_nan=False,separators=(',',':')).encode()
                    self.wfile.write(b'data: '+body+b'\n\n');self.wfile.flush();last=key
                sleep(1/60)
        except (OSError,ValueError):
            pass
        finally:
            app.racing_clients.release()
            self.close_connection=True

    def do_GET(self):
        if not self.admin_lan_peer():
            return self.json_response(403,{'error':'Use the approved Admin HTTPS address.'})
        if not self.windows_tv_client_allowed():
            return self.json_response(403,{'error':'Windows TV is only shared with the approved private subnet.'})
        path = self.route_path()
        if getattr(self.server,'single_wallboard',False):
            if not self.scoped_wallboard():
                return self.json_response(403,{'error':'Use the approved Wallboard address.'})
            app=self.server.app
            if path=='/household/api/racing':
                authorize=lambda:self.racing_tv_scope() or self.private_wallboard()
                if not authorize():return self.json_response(404,{'error':'Racing unavailable.'})
                return self.racing_stream(authorize)
            open_tv=self.open_wallboard()
            standard_tv=open_tv or getattr(self.server,'standard_tv',False)
            if path=='/api/viewer' or (standard_tv and path=='/household/api/viewer'):
                return self.json_response(200,app.report(True,single=True,scoped=True,
                    addon_tv=getattr(self.server,'addon_tv',False),racing_scope=self.racing_tv_scope(),history_allowed=open_tv,
                    private_view=open_tv,open_tv=open_tv))
            if standard_tv and path in ('/household','/household/','/household/guest','/household/guest/','/display','/display/'):
                # An explicit empty fragment discards any old private display token.
                return self.send(303,extra={'Location':'/#' if path.startswith('/display') else '/'})
            if standard_tv and path=='/':
                content=(ROOT/'viewer/index.html').read_bytes().replace(
                    b'<input id="guest" type="checkbox" checked>',b'<input id="guest" type="checkbox" checked disabled>')
                return self.send(200,content,'text/html; charset=utf-8')
            if path.startswith('/household/'):
                if open_tv:
                    if not self.private_wallboard():
                        return self.json_response(404,{'error':'Private content unavailable.'})
                    if path=='/household/roborock/map':return self.serve_robot_map()
                    if path=='/household/artwork':return self.image()
                    if path.startswith('/household/camera/'):
                        key=path.removeprefix('/household/camera/')
                        if key in CAMERAS:return self.camera(key,None)
                    return self.json_response(404,{'error':'Not found.'})
                if standard_tv or not self.private_wallboard_transport() or not app.household_owner.record:
                    return self.json_response(404,{'error':'Private viewer unavailable on this connection.'})
                if not self.private_wallboard():
                    if path=='/household/':
                        return self.send(401,extra={'WWW-Authenticate':'Basic realm="Radio Valley Household", charset="UTF-8"'})
                    return self.json_response(403,{'error':'Private viewer authorization required.'})
                if path=='/household/':
                    return self.send(200,(ROOT/'viewer/index.html').read_bytes(),'text/html; charset=utf-8')
                if path=='/household/api/viewer-events':
                    return self.fast_event_wait(self.private_wallboard)
                if path=='/household/api/viewer':
                    report=app.report(True,single=True,scoped=True,private_view=True)
                    if not self.private_wallboard():
                        return self.json_response(403,{'error':'Private viewer authorization changed.'})
                    return self.json_response(200,report)
                if path=='/household/roborock/map':
                    return self.serve_robot_map()
                if path=='/household/artwork':
                    if not self.private_wallboard():return self.json_response(404,{'error':'Artwork unavailable.'})
                    return self.image()
                if path.startswith('/household/camera/'):
                    key=path.removeprefix('/household/camera/')
                    if key in CAMERAS:
                        return self.camera(key,None)
                return self.json_response(404,{'error':'Not found.'})
            if path not in STATIC['viewer']:
                return self.json_response(404,{'error':'Not found.'})
        preview_owner=getattr(self.server,'preview_owner',None)
        if preview_owner:
            if self.client_address[0]!='127.0.0.1' or self.headers.get_all('Host')!=[self.server.preview_host]:
                return self.json_response(403,{'error':'Use the local camera preview address.'})
            if path=='/':
                return self.send(200,b'Local camera preview is on this PC only. <a href="/household/">Open preview</a>. Close the browser session when finished.','text/html; charset=utf-8')
            if path.startswith('/display/') or path=='/api/viewer':
                return self.json_response(404,{'error':'Not found.'})
        role = self.server.role
        app = self.server.app
        admin = role in ('admin','ingress')
        owner=getattr(self.server,'owner',None)
        if owner and not owner.record and self.headers.get('Host')==self.server.admin_host:
            if not self.owner_client_allowed():
                return self.json_response(403,{'error':'Setup is only available within the selected private scope.'})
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
        if role=='admin' and app.sign_in and self.local_plaintext_admin('127.0.0.1'):
            result_path='/auth/home-assistant/result/'
            if path==SIGN_IN_CALLBACK:
                try:
                    raw=self.address().query
                    query=parse_qs(raw,max_num_fields=8,keep_blank_values=True) if len(raw)<=8192 else {}
                except ValueError:
                    query={}
                states,codes=query.get('state',[]),query.get('code',[])
                state=states[0] if len(states)==1 else ''
                code=codes[0] if len(codes)==1 and 'error' not in query else ''
                name=SIGN_IN_SESSION+'_'+app.sign_in.attempt(state)
                if not state:
                    names=re.findall(r'(?:^|;\s*)('+SIGN_IN_SESSION+r'_[a-f0-9]{32})=',self.headers.get('Cookie',''))
                    if len(names)==1:name=names[0]
                stage=app.sign_in.complete(self.cookie(name),state,code)
                return self.send(303,extra={
                    'Location':result_path+stage,
                    'Set-Cookie':f'{name}=; Path={SIGN_IN_CALLBACK}; Max-Age=0; HttpOnly; SameSite=Lax',
                })
            if path.startswith(result_path):
                stage=path[len(result_path):]
                if stage=='close.js':
                    return self.send(200,b'window.close();','text/javascript; charset=utf-8')
                message=SIGN_IN_MESSAGES.get(stage,SIGN_IN_MESSAGES['missing'])
                title='Authorization saved' if stage=='connected' else 'Sign-in incomplete'
                close='<script src="close.js"></script>' if stage=='connected' else ''
                body=('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                      '<title>Radio Valley Live</title><link rel="stylesheet" href="/style.css"><body><main><section>'
                      '<h1>'+title+'</h1><p>'+message+'</p><p>Close this tab and return to your original Radio Valley Live setup. Your draft stays there.</p>'
                      '</section></main>'+close+'</body></html>')
                return self.send(200,body.encode(),'text/html; charset=utf-8')
        if admin and path == '/api/settings':
            app.local_addons.prepare_admin()
            document = app.store.snapshot()
            return self.json_response(200, {
                'revision':document['revision'], 'settings':document['settings'],
                'configured':{key:bool(value) for key,value in document['secrets'].items()},
                'cameraRelay':app.owned_relay.status(),
                'localAddons':app.local_addons.status(document['settings']['customCards']),
                'racingStatus':app.racing_status(),
                'cameraPreview':getattr(self.server,'camera_preview',{'status':'off','url':None}),
                'displayLinkAvailable':bool(getattr(self.server,'display_url','')),
                 'householdViewer':urljoin(self.server.viewer_url,'household/') if role=='admin' and app.household_owner.record and getattr(self.server,'private_viewer_available',False) else '',
                'openWallboard':bool(getattr(self.server,'open_tv',False)),
                'standardWallboard':bool(getattr(self.server,'standard_tv',False)),
                'householdConfigured':bool(app.household_owner.record),
                'householdAvailable':role=='admin' and bool(self.device_draft_admin_origin()) and getattr(self.server,'private_viewer_available',False),
                'localWallboard':role=='admin' and getattr(self.server,'local_wallboard',False),
                'tvViewer':self.ingress_path()+'/preview/' if role=='ingress' else self.server.viewer_url,
                'haSignIn':app.sign_in.status(document['settings']['ha_url']) if app.sign_in and role=='admin' else None,
                'deviceDraftAvailable':bool(self.device_draft_admin_origin()),
                'tempestAvailable':self.tempest_admin_allowed(),
                'ingressTokenAvailable':role=='ingress',
                'ingressBuiltInAvailable':role=='ingress' and app.supervisor_read_source is not None,
                'csrf':app.csrf, 'viewer':self.ingress_path()+'/preview/' if role=='ingress' else self.server.viewer_url, 'labels':LABELS, 'metrics':{key:value[1] for key,value in METRICS.items()},
            })
        if admin and role=='ingress' and path=='/api/ingress-ha-ready':
            if not app.admin_sources.acquire(blocking=False):
                return self.json_response(503, {'ready': False})
            try:
                document=app.store.snapshot()
                if document['settings']['ha_url'] or document['secrets']['ha_token']:
                    ready=ha_connection_ready(document['settings'], document['secrets']['ha_token'])
                    return self.json_response(200, {'ready':ready,'builtIn':False})
                ready=bool(app.supervisor_read_source and app.supervisor_read_source.ready())
                return self.json_response(200, {'ready':ready,'builtIn':ready})
            finally:
                app.admin_sources.release()
        if admin and path=='/api/tempest':
            if not self.tempest_admin_allowed() or self.address().query:
                return self.json_response(404,{'error':'Direct Tempest is unavailable on this Admin connection.'})
            return self.json_response(200,app.tempest_status())
        if admin and path=='/api/device-templates':
            try:
                request_query=self.address().query
                if len(request_query)>512:
                    raise ValueError('Device picker query too large')
                requested=parse_qs(request_query,keep_blank_values=True,max_num_fields=8).get('kind')
                if requested is not None and (len(requested)!=1 or requested[0] not in DEVICE_TEMPLATES):
                    raise ValueError('Unknown device template')
            except ValueError:
                return self.json_response(400,{'error':'Unknown device template.'})
            if not app.admin_sources.acquire(blocking=False):
                return self.json_response(503,{'error':'The device picker is busy.'})
            try:
                current=app.store.snapshot()
                signed=role=='admin' and app.sign_in and app.sign_in.status(current['settings']['ha_url'])=='connected'
                document=app.ha_source(current,ingress_discovery=role=='ingress',allow_supervisor=role=='ingress')
                if signed and not document['secrets']['ha_token']:
                    return self.json_response(200,{'status':'not_connected','reason':getattr(app.sign_in,'refresh_stage','') or 'refresh-response','devices':[]})
                args=(document['settings'],document['secrets']['ha_token'])
                found=device_templates(*args,requested[0]) if requested is not None else roborock_templates(*args)
                return self.json_response(200,found)
            finally:
                app.admin_sources.release()
        if admin and path=='/api/entities':
            query=parse_qs(self.address().query).get('q',[''])[0].lower()
            if not re.fullmatch(r'[a-z0-9_.]{2,60}',query):
                return self.json_response(200,{'entities':[]})
            if not app.admin_sources.acquire(blocking=False):
                return self.json_response(503,{'error':'The entity picker is busy.'})
            try:
                document=app.ha_source(app.store.snapshot(),allow_supervisor=False)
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
            if relative=='/api/viewer-events':
                return self.fast_event_wait(lambda:self.client_address[0]==self.server.gateway and bool(self.ingress_path()))
            if relative=='/api/viewer':
                sample=parse_qs(self.address().query).get('sample')==['1']
                return self.json_response(200,app.report(True,preview=True,sample=sample,ingress_preview=True))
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
            if path == '/household/api/racing':
                authorize=lambda:bool((preview_owner or app.viewer_password) and app.session(self.cookie()))
                if not authorize():return self.json_response(404,{'error':'Racing unavailable.'})
                return self.racing_stream(authorize)
            if path == '/display/':
                if not self.display_transport():
                    return self.json_response(403,{'error':'Private displays require HTTPS.'})
                return self.send(200,(ROOT/'viewer/index.html').read_bytes(),'text/html')
            if path == '/display/api/viewer':
                if not self.display_transport() or not app.display_session(self.cookie('rvl_display')):
                    return self.json_response(403,{'error':'Use a current, private display link.'})
                return self.json_response(200,app.report(False,display=True))
            if path == '/household/guest':
                app.close_session(self.cookie())
                return self.send(303,extra={'Location':'/','Set-Cookie':self.session_cookie('',0)})
            if path == '/household/':
                if not app.viewer_password and not preview_owner:
                    return self.json_response(403, {'error':'Household viewing is unavailable.'})
                token = self.cookie()
                if not app.session(token):
                    address=self.client_address[0]
                    if preview_owner and preview_owner.limited(address):
                        return self.send(429,extra={'Retry-After':'60'})
                    allowed=(self.credentials(b'admin',b'',lambda pw:preview_owner.verify(pw,address))
                             if preview_owner else self.credentials(b'household',app.viewer_password))
                    if not allowed:
                        realm='Radio Valley Local Preview - username: admin' if preview_owner else 'Radio Valley Household'
                        return self.send(401,extra={'WWW-Authenticate':f'Basic realm="{realm}", charset="UTF-8"'})
                active = app.open_session(token)
                return self.send(200,(ROOT/'viewer/index.html').read_bytes(),'text/html',
                                 {'Set-Cookie':self.session_cookie(active,SESSION_SECONDS)})
            if path == '/api/viewer':
                return self.json_response(200,app.report(True,local_board=self.local_wallboard()))
            if path == '/household/api/viewer-events':
                return self.fast_event_wait(lambda:bool((preview_owner or app.viewer_password) and app.session(self.cookie())))
            if path == '/household/api/viewer':
                if not (preview_owner or app.viewer_password) or not app.session(self.cookie()):
                    return self.json_response(403, {'error':'Household viewing requires sign-in.'})
                return self.json_response(200,app.report(False))
            if path == '/artwork':
                return self.image()
            if path.startswith('/household/camera/'):
                token = self.cookie()
                if not (preview_owner or app.viewer_password) or not app.session(token):
                    return self.json_response(403, {'error':'Household viewing requires sign-in.'})
                key = path.removeprefix('/household/camera/')
                if key in CAMERAS:
                    return self.camera(key,token)
        self.json_response(404, {'error':'Not found.'})

    def camera(self,key,token):
        app = self.server.app
        open_tv=self.open_wallboard()
        credential=app.household_owner.record if getattr(self.server,'single_wallboard',False) and not open_tv else None
        def authorized_stream():
            if open_tv:return self.private_wallboard()
            return not getattr(self.server,'single_wallboard',False) or (credential is not None and app.household_owner.record==credential)
        if not authorized_stream() or (credential is not None and not self.private_wallboard()):
            return self.json_response(404,{'error':'Camera unavailable.'})
        document = app.store.snapshot()
        enabled = any(row['id']=='cameras' and row['enabled'] for row in document['settings']['scenes'])
        url = document['secrets'][key]
        alias = document['settings']['cameraAliases'][key]
        slot=CAMERAS.index(key)+1
        managed=app.owned_relay.desired(slot)
        available=app.camera_available(key,document)
        if (key not in CAMERAS[:document['settings']['cameraCount']] or not enabled
                or not available or (token is None and (not self.scoped_wallboard() or not managed))
                or not app.camera_client_active(document['revision'],token,open_tv)):
            return self.json_response(404, {'error':'Camera unavailable.'})
        if not app.media.acquire(blocking=False):
            return self.json_response(503, {'error':'Camera capacity reached.'})
        started = False
        try:
            if not authorized_stream() or not app.add_camera_client(self.connection,document['revision'],token,open_tv):
                return self.json_response(404,{'error':'Camera unavailable.'})
            source = (app.owned_relay.video_from_managed(slot) if managed else
                      video_from_alias(app.relay_socket,alias) if alias else upstream(url))
            with source as response:
                if not authorized_stream() or not app.camera_client_active(document['revision'],token,open_tv):
                    return self.json_response(404,{'error':'Camera unavailable.'})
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
                while monotonic()<deadline and authorized_stream() and app.camera_client_active(document['revision'],token,open_tv):
                    chunk=response.read1(65536)
                    if not chunk or not authorized_stream() or not app.camera_client_active(document['revision'],token,open_tv):
                        break
                    self.wfile.write(chunk)
        except (OSError, ValueError, http.client.HTTPException):
            if not started and not app.guest_mode():
                self.json_response(502, {'error':'Camera unavailable.'})
        finally:
            app.forget_camera_client(self.connection)
            app.media.release()

    def do_POST(self):
        if not self.admin_lan_peer():
            return self.json_response(403,{'error':'Use the approved Admin HTTPS address.'})
        if getattr(self.server,'preview_owner',None) or getattr(self.server,'single_wallboard',False):
            return self.json_response(405, {'error':'Local preview is read only.'})
        if not self.windows_tv_client_allowed():
            return self.json_response(403,{'error':'Windows TV is only shared with the approved private subnet.'})
        if self.server.role=='viewer' and self.route_path()=='/display/pair':
            if not self.display_transport():
                return self.json_response(403,{'error':'Private displays require HTTPS.'})
            scheme='https' if self.server.app.secure_cookies else 'http'
            if self.headers.get('Origin')!=scheme+'://'+self.headers.get('Host',''):
                return self.json_response(403,{'error':'Open the display link directly.'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=1024 or self.headers.get_content_type()!='application/json':
                    raise ValueError
                value=json.loads(self.rfile.read(length))
                if not isinstance(value,dict) or not self.server.app.display_session(value.get('key')):
                    raise ValueError
                return self.send(200,b'{"paired":true}',extra={'Set-Cookie':self.display_cookie(value['key'],DISPLAY_SECONDS)})
            except (ValueError,TypeError,UnicodeError):
                return self.json_response(403,{'error':'The private display link is invalid or revoked.'})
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
        draft=self.route_path()=='/api/device-templates'
        tempest=self.route_path()=='/api/tempest'
        if tempest and not self.tempest_admin_allowed():
            return self.json_response(404,{'error':'Direct Tempest is unavailable on this Admin connection.'})
        if draft or tempest:
            allowed_origin=self.device_draft_admin_origin()
            if (not allowed_origin or self.headers.get_all('Origin')!=[allowed_origin]
                    or self.headers.get_all('X-RVL-CSRF')!=[app.csrf]):
                return self.json_response(403,{'error':'Open Admin using verified HTTPS or this computer’s local Admin address.'})
            if self.address().query or self.headers.get_all('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
                return self.json_response(400,{'error':'Invalid device preview request.'})
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length <= (8192 if draft else 65536) or self.headers.get_content_type() != 'application/json':
                raise ValueError
            data = json.loads(self.rfile.read(length))
            path = self.route_path()
            if draft:
                return self.temporary_device_picker(data)
            if tempest:
                try:
                    result=app.tempest_source_action(data)
                except (ValueError,OSError):
                    return self.json_response(400,{'error':'Direct Tempest could not verify a current station on the home network. Retry Listen.'})
                if result is None:
                    return self.json_response(409,{'error':'Settings changed. Reload Admin before changing the weather source.'})
                return self.json_response(200,result)
            if (path in ('/api/home-assistant/sign-in','/api/home-assistant/sign-in-status')
                    and self.server.role=='admin' and app.sign_in and self.local_plaintext_admin('127.0.0.1')):
                if path.endswith('-status'):
                    stage=app.sign_in.progress(data.get('attempt'))
                    return self.json_response(200,{'stage':stage,'message':SIGN_IN_MESSAGES.get(stage,'')})
                try:
                    cookie,target=app.sign_in.begin(data['origin'],data.get('revision'))
                except ValueError as error:
                    return self.json_response(400,{'error':str(error)})
                attempt=app.sign_in.attempt(parse_qs(urlsplit(target).query)['state'][0])
                return self.send(200,json.dumps({'authorize':target,'attempt':attempt}).encode(),extra={
                    'Set-Cookie':f'{SIGN_IN_SESSION}_{attempt}={cookie}; Path={SIGN_IN_CALLBACK}; Max-Age={SIGN_IN_LIFETIME}; HttpOnly; SameSite=Lax',
                })
            if path=='/api/home-assistant/disconnect' and self.server.role=='admin' and app.sign_in:
                revoked=app.sign_in.disconnect()
                if revoked:app.robot_maps.clear()
                return self.json_response(200,{'revoked':revoked})
            if path=='/api/household-password':
                if getattr(self.server,'standard_tv',False):
                    return self.json_response(410,{'error':'Use Open Wallboard TV and the saved Guest Mode setting. No viewer password is needed.'})
                if self.server.role!='admin' or not self.device_draft_admin_origin() or not getattr(self.server,'private_viewer_available',False):
                    return self.json_response(403,{'error':'Use local Admin and a local or protected HTTPS viewer.'})
                action=data.get('action')
                household=app.household_owner
                with household.lock:
                    if action=='clear':
                        household.file.unlink(missing_ok=True)
                        household.record=None
                    elif action=='set':
                        value=data.get('password')
                        if not isinstance(value,str) or not 14<=len(value)<=128 or any(ord(c)<32 or ord(c)==127 for c in value):
                            return self.json_response(400,{'error':'Use 14–128 characters without control characters.'})
                        password=value.encode()
                        admin_owner=getattr(self.server,'owner',None)
                        if ((admin_owner and admin_owner.record and hmac.compare_digest(admin_owner.digest(password,admin_owner.record[0]),admin_owner.record[1]))
                                or (app.password and hmac.compare_digest(password,app.password))):
                            return self.json_response(400,{'error':'Choose a different password from Admin.'})
                        salt=secrets.token_bytes(16)
                        digest=household.digest(password,salt)
                        atomic_private(household.file,json.dumps({'salt':salt.hex(),'digest':digest.hex()}).encode())
                        household.record=(salt,digest)
                    else:
                        raise ValueError
                    household.failures.clear()
                app.cut_private_camera_clients()
                app.robot_maps.clear()
                return self.json_response(200,{'configured':bool(household.record)})
            if path=='/api/display-link':
                if getattr(self.server,'standard_tv',False):
                    return self.json_response(410,{'error':'Use the normal Wallboard TV address. Guest Mode is controlled in Admin.'})
                target=getattr(self.server,'display_url','')
                if data.get('action')=='revoke':
                    app.issue_display(revoke=True)
                    return self.json_response(200,{'revoked':True})
                if data.get('action')!='create' or not target:
                    return self.json_response(409,{'error':'Private display links require a local loopback or HTTPS viewer.'})
                if not app.store.snapshot()['settings']['flags']['allowPrivate']:
                    return self.json_response(409,{'error':'Enable private household viewing before creating a link.'})
                key=app.issue_display()
                return self.json_response(200,{'url':urljoin(target,'display/')+'#'+key})
            if path=='/api/card-preview':
                row=validate_card(data['card'],SCENES)
                if data.get('sample') is True:
                    return self.json_response(200,render_card(row,sample=True))
                if not app.admin_sources.acquire(blocking=False):
                    return self.json_response(503,{'error':'The preview is busy.'})
                try:
                    document=app.ha_source(app.store.snapshot(),allow_supervisor=False)
                    current=entity_state(document['settings'],document['secrets']['ha_token'],row['entity'])
                    return self.json_response(200,render_card(row,current))
                finally:
                    app.admin_sources.release()
            if path=='/api/geocode-address':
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
                if self.server.role=='ingress' and isinstance(data.get('secrets'),dict) and 'ha_token' in data['secrets']:
                    origins=self.headers.get_all('Origin',[])
                    sites=self.headers.get_all('Sec-Fetch-Site')
                    try:
                        allowed=(len(origins)==1 and origins[0].startswith('https://') and
                                 settings_url(origins[0],origin=True)==origins[0] and
                                 (sites is None or sites==['same-origin']))
                    except (ValueError,TypeError):
                        allowed=False
                    if not allowed:
                        return self.json_response(403,{'error':'Open Home Assistant Ingress over HTTPS before submitting a token.'})
                try:
                    data['settings']['video']=video_id(data['settings'].get('video',''))
                    data['settings']['warningVideo']=video_id(data['settings'].get('warningVideo',''))
                except (ValueError,TypeError,AttributeError):
                    return self.json_response(400,{'error':'Paste a direct YouTube video URL, or enter its 11-character ID.'})
                try:
                    saved=app.save_with_camera_relay(data)
                except ValueError:
                    if 'cameraRelay' in data:
                        return self.json_response(400, {'error':'Could not enable the private camera relay. Check the supported RTSP URL, or choose No. No changes were saved.', 'cameraRelay':app.owned_relay.status()})
                    raise
                if not saved:
                    return self.json_response(409, {'error':'Settings changed. Reload before saving.'})
                app.fast_feed.reset()
                app.sync_racing()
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


    def temporary_device_picker(self, data):
        if not isinstance(data,dict) or set(data)!={'kind','origin','token','revision'}:
            return self.json_response(400,{'error':'Invalid device preview request.'})
        origin, token, kind=data['origin'],data['token'],data['kind']
        try:
            if (not isinstance(origin,str) or not origin or ha_origin(origin)!=origin
                    or not isinstance(kind,str) or kind not in ('connection','roborock',*DEVICE_TEMPLATES)
                    or not isinstance(token,str) or not ((kind=='connection' and token=='') or re.fullmatch(r'[A-Za-z0-9._~+/=-]{1,2048}',token))
                    or type(data['revision']) is not int):
                raise ValueError
            # Only literal IP or ordinary ASCII DNS hostnames, never zone/disguised URL syntax.
            hostname=urlsplit(origin).hostname
            try:
                ipaddress.ip_address(hostname)
                if '%' in hostname:
                    raise ValueError
            except ValueError:
                if (not hostname or len(hostname)>253 or any(not re.fullmatch(
                        r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in hostname.split('.'))):
                    raise ValueError
        except (ValueError,TypeError):
            return self.json_response(400,{'error':'Use an HTTPS or private LAN HTTP Home Assistant address and an access token.'})
        app=self.server.app
        if not app.admin_sources.acquire(blocking=False):
            return self.json_response(503,{'error':'The device picker is busy.'})
        try:
            current=app.store.snapshot()
            if (data['revision']!=current['revision'] or
                    (current['settings']['ha_url'] and origin!=current['settings']['ha_url'])):
                return self.json_response(409,{'error':'The Home Assistant address or settings changed. Reload Admin to continue.'})
            if kind=='connection':
                mode='draft'
                if not token:
                    if origin!=current['settings']['ha_url'] or not current['settings']['useHomeAssistant']:
                        return self.json_response(409,{'error':'Use the saved Home Assistant address or reconnect.'})
                    signed=app.sign_in and app.sign_in.status(origin)=='connected'
                    mode='authorization' if signed else 'saved'
                    selected=app.ha_source(current,allow_supervisor=False)
                    token=selected['secrets']['ha_token']
                    if signed and not token:
                        return self.json_response(200,{'stage':getattr(app.sign_in,'refresh_stage','') or 'refresh-response','mode':mode})
                return self.json_response(200,{'stage':check_ha_access(origin,token),'mode':mode})
            return self.json_response(200,device_draft_templates(origin,token,kind))
        finally:
            app.admin_sources.release()


def server_port(raw):
    """Accept literal unprivileged TCP ports; never choose an implied fallback."""
    if not (isinstance(raw,str) and 1<=len(raw)<=5 and raw.isascii() and raw.isdecimal()
            and 1024<=int(raw)<=65535):
        raise argparse.ArgumentTypeError('Use a TCP port from 1024 to 65535.')
    return int(raw)


def viewer_port(raw):
    port=server_port(raw)
    if port==8781:
        raise argparse.ArgumentTypeError('TV port 8781 is reserved for Admin.')
    return port


def open_listener(contexts, listener, address, port, kind, handler):
    try:
        return contexts.enter_context(listener((address,port),handler))
    except OSError as exc:
        guidance=' Close the process using it or choose another TV port.' if kind=='TV' else ' Stop the conflicting process before starting Admin.'
        raise OSError(f'{kind} port {port} is unavailable on {address}.{guidance}') from exc

LOCAL_CAMERA_PREVIEW_PORT = 8782


def start_local_camera_preview(contexts, listener, app, owner, requested, viewer_port):
    app.local_camera_preview_ready=False
    if not requested:
        return None,{'status':'off','url':None}
    if viewer_port==LOCAL_CAMERA_PREVIEW_PORT:
        return None,{'status':'port_conflict','url':None}
    try:
        preview=contexts.enter_context(listener(('127.0.0.1',LOCAL_CAMERA_PREVIEW_PORT),Handler))
    except OSError as exc:
        conflict=exc.errno==errno.EADDRINUSE or getattr(exc,'winerror',None) in (10013,10048)
        return None,{'status':'port_conflict' if conflict else 'unavailable','url':None}
    preview.app=app
    preview.role='viewer'
    preview.preview_owner=owner
    preview.preview_host='127.0.0.1:'+str(preview.server_port)
    Thread(target=preview.serve_forever,daemon=True).start()
    app.local_camera_preview_ready=True
    return preview,{'status':'ready','url':'http://'+preview.preview_host+'/household/'}


def scoped_network(address,cidr):
    address=private_address(address)
    network=ipaddress.IPv4Network(cidr,strict=True)
    private_address(str(network.network_address))
    private_address(str(network.broadcast_address))
    if network.prefixlen<16 or ipaddress.IPv4Address(address) not in network:
        raise ValueError('Use the actual approved RFC 1918 subnet (/16 or narrower).')
    return address,network


def scoped_tls(host,cert,key,*,local_ip=None):
    numeric=local_ip is not None and host==private_address(local_ip)
    if not numeric and (not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+',host)
            or len(host)>253 or not any(c.isalpha() for c in host.rsplit('.',1)[-1])):
        raise ValueError('Use the exact trusted DNS hostname.')
    key=Path(key)
    if key.is_symlink() or not key.is_file() or not owner_private(key):
        raise ValueError('TLS key must be a regular owner-only file.')
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,str(key),password=b'')
    def require_sni(sock,name,ctx):
        return None if name==host or (numeric and name is None) else ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
    context.set_servername_callback(require_sni)
    return context


def serve(*, gateway=INGRESS_GATEWAY, argv=None, on_ready=None, on_preview_ready=None, supervisor_read_source=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', default='./private-data')
    parser.add_argument('--launch-mode', choices=('standalone','ingress'), default='standalone')
    parser.add_argument('--artwork-config', help='Read-only artwork and initial layout folder')
    parser.add_argument('--wallboard-http',action='store_true')
    parser.add_argument('--addon-tv-subnet')
    parser.add_argument('--lan-tv', action='store_true', help='Enable the read-only LAN TV listener in ingress mode')
    parser.add_argument('--lan-address', help='Serve standalone on a specified trusted private IPv4 address with browser-based first-run admin setup')
    parser.add_argument('--windows-tempest',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--tempest-interface',help='Experimental macOS or Linux direct Tempest on this exact owned HTTPS LAN interface; off unless specified')
    parser.add_argument('--tempest-address')
    parser.add_argument('--tempest-subnet')
    parser.add_argument('--loopback-owned', action='store_true', help='Loopback-only standalone with an existing hashed Admin password')
    parser.add_argument('--windows-tv-subnet', help='Required exact trusted IPv4 subnet for Windows TV sharing')
    parser.add_argument('--windows-tv-lan', help='Share only the Guest TV viewer on one trusted IPv4; Admin stays on loopback')
    parser.add_argument('--require-owner', action='store_true', help='Fail before binding if no valid Admin password is already stored')
    parser.add_argument('--lan-https', action='store_true', help='Optional HTTPS for both LAN endpoints; uses an installation-local certificate')
    parser.add_argument('--viewer-host', default='127.0.0.1')
    parser.add_argument('--viewer-port','--tv-port', type=viewer_port, default=8780, help='TV port (default 8780; 8781 reserved for Admin)')
    parser.add_argument('--admin-port', type=server_port, default=8781)
    parser.add_argument('--disable-ha-sign-in',action='store_true',help='Use only manual Home Assistant tokens in standalone admin')
    parser.add_argument('--relay-socket', help='Private go2rtc Unix socket')
    parser.add_argument('--secure-viewer-cookies', action='store_true', help='Required when household viewing is served over HTTPS')
    parser.add_argument('--local-camera-preview', action='store_true',
                        help='Enable an owner-authenticated camera preview at 127.0.0.1:8782')
    parser.add_argument('--single-wallboard',action='store_true')
    parser.add_argument('--wallboard-tls',nargs=3,metavar=('HOST','CERT','KEY'))
    parser.add_argument('--split-admin-tls',nargs=5,metavar=('IP','CIDR','HOST','CERT','KEY'))
    args = parser.parse_args(argv)
    if args.local_camera_preview and not args.loopback_owned:
        parser.error('Local camera preview requires owned loopback Admin.')
    password = os.environ.pop('RVL_ADMIN_PASSWORD','')
    ingress=args.launch_mode=='ingress'
    if (not ingress or args.lan_tv) and args.viewer_port==args.admin_port:
        parser.error('Admin and TV must use different TCP ports.')
    lan=args.lan_address
    owned_local=args.loopback_owned
    if owned_local and args.admin_port!=8781 and not args.single_wallboard:
        parser.error('The Windows owned Admin listener must stay at 127.0.0.1:8781.')
    if owned_local and (lan or ingress or args.viewer_host!='127.0.0.1' or args.lan_https):
        parser.error('--loopback-owned requires loopback-only standalone listeners')
    split_tv=args.windows_tv_lan
    split_network=None
    if bool(split_tv)!=bool(args.windows_tv_subnet):
        parser.error('Windows TV sharing requires both its exact address and private subnet')
    if split_tv:
        if not owned_local:
            parser.error('--windows-tv-lan requires --loopback-owned')
        try:
            split_tv=private_address(split_tv)
            split_network=ipaddress.IPv4Network(args.windows_tv_subnet,strict=True)
            private_address(str(split_network.network_address))
            private_address(str(split_network.broadcast_address))
            if ipaddress.IPv4Address(split_tv) not in split_network:
                raise ValueError('Windows TV IPv4 does not belong to the approved subnet')
        except ValueError as error:
            parser.error(str(error))
    wallboard_context=admin_context=remote_ip=remote_scope=None
    if args.single_wallboard:
        if lan or args.viewer_host!='127.0.0.1' or args.local_camera_preview or (not ingress and not owned_local):
            parser.error('Single Wallboard requires owned standalone or Ingress, without legacy viewer listeners.')
        if args.wallboard_http and (not split_tv or args.wallboard_tls):
            parser.error('Use one explicit Wallboard transport for the approved private address.')
        if split_tv and not args.wallboard_tls and not args.wallboard_http:
            parser.error('Wallboard LAN unavailable: configure an approved device-trusted HTTPS certificate. No limited viewer was started.')
        if ingress and args.lan_tv:
            if args.addon_tv_subnet:
                try:
                    network=ipaddress.IPv4Network(args.addon_tv_subnet,strict=True)
                    _,split_network=scoped_network(str(network.network_address),str(network))
                except ValueError:
                    parser.error('Select a precise private IPv4 LAN subnet for the TV.')
        if args.wallboard_http:
            try:
                _,split_network=scoped_network(split_tv,str(split_network))
            except ValueError:
                parser.error('Wallboard HTTP requires the exact private IPv4 and approved subnet.')
    if args.wallboard_tls or args.split_admin_tls:
        if not args.single_wallboard or (args.wallboard_tls and split_network is None):
            parser.error('Scoped TLS requires Single Wallboard and the approved private LAN scope.')
        try:
            if args.wallboard_tls:
                _,split_network=scoped_network(split_tv,str(split_network))
                wallboard_context=scoped_tls(*args.wallboard_tls)
            if args.split_admin_tls:
                if not owned_local:raise ValueError('Remote Admin requires pre-existing ownership.')
                remote_ip,remote_scope=scoped_network(*args.split_admin_tls[:2])
                admin_context=scoped_tls(*args.split_admin_tls[2:],local_ip=remote_ip)
        except (OSError,ValueError):
            parser.error('Scoped TLS unavailable; confirm exact subnet, hostname, certificate chain, and owner-only private key.')
    if args.require_owner and not (lan or owned_local):
        parser.error('--require-owner requires an owned LAN or loopback mode')
    if owned_local and (args.single_wallboard or not split_tv):
        os.environ.pop('RVL_HOUSEHOLD_PASSWORD',None)
    if owned_local and (password or os.environ.get('RVL_HOUSEHOLD_PASSWORD')):
        parser.error('Owner-authenticated loopback uses only the stored Admin password')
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
    if not ingress and not lan and not owned_local and (len(password)<14 or any(ord(char)<32 for char in password)):
        parser.error('Set RVL_ADMIN_PASSWORD to a unique password of at least 14 characters')
    viewer_password = os.environ.pop('RVL_HOUSEHOLD_PASSWORD','')
    if viewer_password and (len(viewer_password)<14 or viewer_password==password or any(ord(ch)<32 for ch in viewer_password)):
        parser.error('Set a separate household password of at least 14 characters')
    if viewer_password and args.viewer_host not in ('127.0.0.1','localhost') and not args.secure_viewer_cookies:
        parser.error('Use protected HTTPS and secure viewer cookies for off-host household viewing')
    app = App(args.data,password,viewer_password if not ingress else '',args.relay_socket,args.secure_viewer_cookies or args.lan_https,args.artwork_config,owned_relay_allowed=not ingress)
    if ingress and isinstance(supervisor_read_source, SupervisorReadSource):
        app.supervisor_read_source = supervisor_read_source
    if not ingress and not lan and not args.disable_ha_sign_in and f'127.0.0.1:{args.admin_port}'==SIGN_IN_HOST:
        try:
            app.sign_in = SignIn(app.store)
        except (ValueError, OSError, TypeError, KeyError):
            print('The saved Home Assistant sign-in could not load. Manual tokens are still available.',file=sys.stderr,flush=True)
    scheme='https' if args.lan_https or admin_context else 'http'
    owner=None
    if lan or owned_local:
        owner_host=args.split_admin_tls[2] if admin_context else lan or '127.0.0.1'
        try:
            owner=Ownership(app.store.directory,f'{scheme}://{owner_host}:{args.admin_port}')
            owner.prepare(lan or '127.0.0.1',args.lan_https)
            if admin_context:owner.tls=admin_context
            if (owned_local or args.require_owner) and owner.record is None:
                parser.error('Create an Admin password using the interactive launcher before starting')
        except (ValueError,OSError,ssl.SSLError,subprocess.SubprocessError) as error:
            parser.error('Could not initialize private admin: '+str(error))
    if (args.tempest_address or args.tempest_subnet) and not (args.tempest_interface and args.tempest_address and args.tempest_subnet):
        parser.error('Provide the exact Tempest interface, IPv4 address and subnet together.')
    if args.windows_tempest:
        if sys.platform!='win32' or not owned_local or not args.single_wallboard or admin_context or args.tempest_interface:
            parser.error('Windows Direct Tempest setup requires owned local Admin.')
        from windows_tempest_admin import WindowsTempestAdmin
        app.windows_tempest=WindowsTempestAdmin(app.store.directory)
        if app.store.snapshot()['settings']['weather']['temperatureSource']=='tempest':
            with app.camera_change:app._start_windows_tempest_check()
    if args.tempest_interface:
        from tempest_udp import native_tempest_scope, TempestControl
        approved_address=(remote_ip if args.single_wallboard and admin_context else
                          lan if args.lan_https else None)
        approved_network=remote_scope
        if ingress or not owner or not owner.record or not (owner.tls or (owned_local and args.single_wallboard)):
            parser.error('Direct Tempest requires authenticated owned local or HTTPS Admin.')
        try:
            if args.tempest_address:
                explicit_address,explicit_network=scoped_network(args.tempest_address,args.tempest_subnet)
                if owner.tls and (explicit_address!=approved_address or explicit_network!=approved_network):
                    raise ValueError('Tempest must match the approved HTTPS Admin interface and subnet.')
                approved_address,approved_network=explicit_address,explicit_network
            if not approved_address or (not owner.tls and approved_network is None):
                raise ValueError('Owned local Tempest requires an explicit receive interface, IPv4 and subnet.')
            tempest_scope=native_tempest_scope(args.tempest_interface,approved_address,approved_network)
            selected=app.store.snapshot()['settings']['weather']['temperatureSource']=='tempest'
            app.tempest=TempestControl(app.store.directory,tempest_scope,active=selected)
        except (OSError,ValueError,TypeError):
            parser.error('Could not verify exact Tempest interface or private pin; no Tempest socket activated.')
    class OwnedListener(ThreadingHTTPServer):
        allow_reuse_address=False
        allow_reuse_port=False
        def server_bind(self):
            import socket
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            super().server_bind()
    listener=OwnedListener if owned_local else ThreadingHTTPServer
    with ExitStack() as contexts:
        if app.tempest or app.windows_tempest:
            contexts.callback(app.close_tempest)
        admin=open_listener(contexts,listener,'0.0.0.0' if ingress else lan or remote_ip or '127.0.0.1',args.admin_port,'Admin',Handler)
        if owner:
            owner.endpoint=f'{scheme}://{owner_host}:{admin.server_port}'
            if owner.tls:
                admin.socket=owner.tls.wrap_socket(admin.socket,server_side=True,do_handshake_on_connect=False)
        admin.owner=owner
        admin.loopback_owner=owned_local and not admin_context
        admin.remote_admin_scope=remote_scope
        viewer=None
        if not ingress or args.lan_tv:
            host='0.0.0.0' if ingress else lan or split_tv or args.viewer_host
            viewer=open_listener(contexts,listener,host,args.viewer_port,'TV',Handler)
            if wallboard_context:
                viewer.socket=wallboard_context.wrap_socket(viewer.socket,server_side=True,do_handshake_on_connect=False)
            if owner and owner.tls and not args.single_wallboard:
                viewer.socket=owner.tls.wrap_socket(viewer.socket,server_side=True,do_handshake_on_connect=False)
            viewer.app=app
            viewer.role='viewer'
            viewer.local_wallboard_enabled=bool(owned_local and not split_tv and host=='127.0.0.1')
            viewer.private_tv_subnet=split_network
            viewer.single_wallboard=bool(args.single_wallboard or (owned_local and not split_tv and host=='127.0.0.1'))
            viewer.addon_tv=bool(ingress and args.single_wallboard and args.lan_tv)
            viewer.wallboard_tls=bool(wallboard_context)
            viewer.standard_tv=bool(owned_local and viewer.single_wallboard and not ingress)
            viewer.open_tv=bool(viewer.standard_tv and not wallboard_context
                                and (host=='127.0.0.1' or args.wallboard_http))
            viewer.wallboard_authority=(args.wallboard_tls[0] if wallboard_context else host)+':'+str(viewer.server_port)
            app.scoped_wallboard_ready=viewer.single_wallboard and bool(wallboard_context or viewer.local_wallboard_enabled or args.wallboard_http)
            viewer.admin_url=owner.endpoint+'/' if owner and not split_tv and not args.single_wallboard else None
            Thread(target=viewer.serve_forever,daemon=True).start()
        contexts.callback(app.close_camera_relay)
        if sys.platform!='win32' and current_thread() is main_thread():
            def shutdown_on_termination(signum, frame):
                raise KeyboardInterrupt
            previous_termination=signal.signal(signal.SIGTERM,shutdown_on_termination)
            contexts.callback(signal.signal,signal.SIGTERM,previous_termination)
        preview,preview_info=start_local_camera_preview(contexts,listener,app,owner,args.local_camera_preview,args.viewer_port)
        if preview_info['status']=='ready':
            print('Local camera preview (Admin credentials): '+preview_info['url'],flush=True)
        elif preview_info['status'] in ('port_conflict','unavailable'):
            print('Local camera preview unavailable on 127.0.0.1:8782; Admin and TV are still available.',flush=True)
        # HA ingress has no managed executable; old Unix-socket configurations stay independent.
        app.owned_relay.restore(app.store.snapshot()['cameraRelay'])
        admin.app=app
        admin.camera_preview=preview_info
        admin.local_wallboard=bool(viewer and getattr(viewer, "local_wallboard_enabled", False))
        admin.gateway=gateway
        admin.role='ingress' if ingress else 'admin'
        admin.admin_host=(owner_host if admin_context else lan or '127.0.0.1')+':'+str(admin.server_port)
        admin.viewer_url=scheme+'://'+(lan or split_tv or '127.0.0.1')+':'+str(viewer.server_port)+'/' if viewer else ''
        admin.open_tv=bool(viewer and getattr(viewer,'open_tv',False))
        admin.standard_tv=bool(viewer and getattr(viewer,'standard_tv',False))
        admin.private_viewer_available=bool(not admin.standard_tv and not ingress and viewer and args.single_wallboard and
            (wallboard_context or (viewer.server_address[0]=='127.0.0.1' and not split_tv)))
        admin.display_url=admin.viewer_url if viewer and not viewer.single_wallboard and (args.lan_https or (
            not ingress and not lan and viewer.server_address[0]=='127.0.0.1' and not app.secure_cookies)) else ''
        if viewer and viewer.single_wallboard:
            admin.display_url=''
            if viewer:
                admin.viewer_url=('https' if wallboard_context else 'http')+'://'+viewer.wallboard_authority+'/'
        if owner:
            owner.open_setup()
            print('TV: '+admin.viewer_url+' | Setup: '+owner.endpoint+'/',flush=True)
            if not owner.record:
                print('Create your admin password in the browser within 30 minutes. Use a trusted LAN only.',flush=True)
        print('Viewer port '+(str(viewer.server_port) if viewer else 'disabled')+'; admin '+admin.admin_host,flush=True)
        try:
            if on_preview_ready:
                on_preview_ready(dict(preview_info))
            if on_ready:
                on_ready(admin.shutdown)
            admin.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if preview:
                preview.shutdown()
            if viewer:
                viewer.shutdown()
            app.fast_feed.close()
            app.sources.executor.shutdown(wait=False,cancel_futures=True)
            app.power_history.executor.shutdown(wait=False,cancel_futures=True)
            app.laundry_sources.executor.shutdown(wait=False,cancel_futures=True)
            app.homewatch_sources.executor.shutdown(wait=False,cancel_futures=True)
            app.roborock_sources.executor.shutdown(wait=False,cancel_futures=True)
            app.robot_maps.clear()
            app.addon_sources.executor.shutdown(wait=False,cancel_futures=True)
            app.weather.work.shutdown(wait=False,cancel_futures=True)


if __name__ == '__main__':
    try:
        serve()
    except OSError as error:
        if isinstance(error.__cause__, OSError) and str(error).startswith(('Admin port ','TV port ')):
            sys.exit(str(error))
        sys.exit('Could not start connected starter. Check the local ports, settings and directory permissions.')
    except (ValueError, TypeError, KeyError):
        sys.exit('Could not start connected starter. Check the local ports, settings and directory permissions.')
