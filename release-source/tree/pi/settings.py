"""Validate and persist one settings document for both local listeners."""

from private_permissions import owner_private
from lan_setup import atomic_private
from owned_camera_relay import OFF as CAMERA_RELAY_OFF, saved_config as camera_relay_saved
import ipaddress
import json
import math
import re
from copy import deepcopy
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from cards import CARD_LIMIT, SCENE_LIMIT, validate_card

from roborock_scene import FIELDS as ROBOROCK_FIELDS
from racing_receiver import GAME_NAME_BY_KEY, DEFAULT_PORT, player_address

MODULE_SCENES = frozenset(('domestic','printer','infrastructure'))

SCENES = ('now', 'weather', 'comfort', 'power', 'backup', 'calendar', 'work', 'cameras', 'laundry', 'homewatch', 'roborock', 'domestic', 'printer', 'infrastructure')
LABELS = dict(zip(SCENES, ('Now', 'Weather', 'Comfort & Context', 'Power & Energy', 'Backup Power', 'Family Calendar', 'Shift Calendar', 'Cameras', 'Laundry', 'Home Watch', 'Robot Vacuum', 'Domestic Affairs', '3D Printer', 'Infrastructure')))
WEATHER_METRICS = {
    'weather_humidity': ('Humidity', ('%',), 0, 100),
    'weather_wind': ('Wind', ('mph','km/h','m/s','kn'), 0, 500),
    'weather_gust': ('Gust', ('mph','km/h','m/s','kn'), 0, 500),
    'weather_direction': ('Direction', ('°','deg'), 0, 360),
    'weather_pressure': ('Pressure', ('hPa','mbar','inHg','Pa'), 15, 120000),
    'weather_dew': ('Dew point', ('°F','°C'), -150, 150),
    'weather_feels': ('Feels like', ('°F','°C'), -150, 180),
    'weather_uv': ('UV index', ('','UV index'), 0, 30),
    'weather_rain': ('Rain today', ('in','mm'), 0, 2000),
}
METRICS = {
    'outside': ('weather', 'Outside'), 'indoor': ('comfort', 'Indoor'),
    'demand': ('power', 'Demand'), 'energy': ('power', 'Energy today'),
    'current': ('power', 'Measured current (A sensor)'),
    'alarm_state': ('homewatch','Alarm panel status'),
    **{key:('roborock',spec[0]) for key,spec in ROBOROCK_FIELDS.items()},
    'robot_map':('roborock','Optional verified Roborock map image'),
    'alarm_fault': ('homewatch','Alarm panel trouble sensor'),
    **{f'alarm_contact_{i}':('homewatch',f'Door / window contact {i}') for i in range(1,7)},
    'runtime': ('backup', 'Estimated runtime'), 'charge': ('backup', 'Battery charge'),
    **{key:('comfort',label) for key,label in {
        'comfort_outdoor':'Outdoor temperature', 'comfort_secondary':'Second indoor temperature', 'comfort_rh':'Indoor humidity',
        'comfort_outdoor_rh':'Outdoor humidity', 'comfort_dew':'Indoor dew point',
        'comfort_outdoor_dew':'Outdoor dew point', 'comfort_cool':'Cooling setpoint',
        'comfort_heat':'Heating setpoint', 'comfort_action':'HVAC action', 'comfort_co2':'Indoor CO₂',
    }.items()},
    **{f'{device}_{key}':('laundry',f'{device.title()} {label}') for device in ('washer','dryer')
       for key,label in (('status','cycle status'),('progress','cycle progress (%)'),('power','power (W)'))},
    **{key:('weather',label) for key,(label,*_) in WEATHER_METRICS.items()},
}
FLAGS = ('sampleReadings', 'weatherVideo', 'rehearsals', 'allowPrivate', 'guestMode', 'showWeatherNotices', 'interruptWeatherWarnings', 'showWarningVideo', 'weatherChime', 'showWatchVideo')
VAL_SCENES = ('now', 'power', 'comfort', 'weather', 'backup')
CAMERAS = tuple(f'camera_{i}' for i in range(1, 19))
MAX_CAMERAS_PER_PAGE = 9
SECRETS = ('ha_token','family_ical','work_ical',*CAMERAS)
ASSET = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\.(?:png|jpg|webp)')
ENTITY = re.compile(r'(?:sensor|binary_sensor)\.[a-z0-9_]{1,100}')
ALIAS = re.compile(r'[a-z][a-z0-9_-]{0,39}')
VIDEO = re.compile(r'[A-Za-z0-9_-]{11}')
def video_id(value):
    value=text(value,300).strip()
    if not value or VIDEO.fullmatch(value):
        return value
    parts=urlsplit(value)
    host=parts.hostname
    if parts.scheme not in ('https','http') or parts.username or parts.password or parts.port is not None:
        raise ValueError('Use a direct YouTube video URL or an 11-character video ID')
    path=parts.path.strip('/').split('/')
    target=''
    if host=='youtu.be' and len(path)==1:
        target=path[0]
    elif host in ('youtube.com','www.youtube.com','m.youtube.com','www.youtube-nocookie.com','youtube-nocookie.com'):
        if path==['watch'] and host not in ('www.youtube-nocookie.com','youtube-nocookie.com'):
            values=parse_qs(parts.query,max_num_fields=16).get('v',[])
            target=values[0] if len(values)==1 else ''
        elif len(path)==2 and path[0] in ('live','shorts','embed'):
            target=path[1]
    if not VIDEO.fullmatch(target):
        raise ValueError('Use a direct YouTube video URL or an 11-character video ID')
    return target

DEFAULT = {
    'revision': 0,
    'settings': {
        'brand': 'Radio Valley Live', 'welcomeText': 'Your local station for weather and household updates.',
        'useHomeAssistant': False, 'customCards':[], 'workLayout':'standard', 'familyLayout':'week', 'timeFormat':'24h', 'temperatureUnit':'F', 'weatherGraphics':'static', 'displayMotion':'system', 'seasonalTheme':'off', 'printerVisibility':'active', 'printerActivityCard':'',
        'racing':{'enabled':False,'source':'','port':DEFAULT_PORT,'game':'auto','view':'auto','grace':6,'audience':'private','tvAddress':''},
        'pageCopy': {name:{'name':LABELS[name], 'headline':''} for name in SCENES}, 'theme': 'slate', 'artwork': '', 'video': '', 'warningVideo': '', 'watchVideo': '',
        'scenes': [{'id': name, 'enabled': False, 'seconds': 15} for name in SCENES],
        'mapping': {key: '' for key in METRICS},
        'cameraCount': 6,
        'camerasPerPage': 6,
        'cameraAliases': dict.fromkeys(CAMERAS, ''),
        'cameraLabels': {key: f'Camera {i}' for i, key in enumerate(CAMERAS, 1)},
        'flags': {'sampleReadings': False, 'weatherVideo': False, 'rehearsals': True, 'allowPrivate': False, 'guestMode': False, 'showWeatherNotices': True, 'interruptWeatherWarnings': True, 'showWarningVideo': False, 'weatherChime': False, 'showWatchVideo': False},
        'val': {'enabled': True, 'scenes': {name: True for name in VAL_SCENES}},
        'ha_url': '',
        'weather': {'enabled':False, 'latitude':None, 'longitude':None, 'identification':'', 'firstPointAutoEnable':True,
                    'temperatureSource':'nws', 'fallback':True},
    },
    'secrets': {key: '' for key in SECRETS},
}


def text(value, limit):
    if (not isinstance(value, str) or len(value) > limit or
            any(ord(ch) < 32 or ord(ch) == 127 for ch in value)):
        raise ValueError('Invalid text or length')
    return value.strip()


def url(value, *, origin=False, webcal=False):
    value = text(value, 2048)
    if not value:
        return ''
    if any(c.isspace() or c in '\\<>' for c in value):
        raise ValueError('Enter a valid HTTPS address')
    parsed = urlsplit(value)
    if webcal and parsed.scheme == 'webcal':
        parsed = parsed._replace(scheme='https')
        value = parsed.geturl()
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None or
            parsed.password is not None or parsed.fragment or
            (origin and (parsed.path not in ('','/') or parsed.query)) or
            not 0 < (parsed.port or 443) < 65536):
        raise ValueError('Enter an HTTPS address without user information or fragments')
    return value.rstrip('/') if origin else value


_HA_LAN_NETWORKS = tuple(ipaddress.ip_network(x) for x in
                         ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','127.0.0.0/8','fc00::/7','::1/128'))


def private_ha_address(value):
    address=ipaddress.ip_address(value)
    address=getattr(address,'ipv4_mapped',None) or address
    return getattr(address,'scope_id',None) is None and any(address in n for n in _HA_LAN_NETWORKS)


def ha_origin(value, *, origin=True):
    value=text(value,2048)
    if not value or not value.lower().startswith('http://'):
        return url(value,origin=True)
    error='Use an HTTPS Home Assistant address or a private LAN HTTP address without a path or credentials.'
    if any(c.isspace() or c in '\\<>?#' for c in value):
        raise ValueError(error)
    p=urlsplit(value)
    host=p.hostname
    if (p.scheme!='http' or not host or p.username is not None or p.password is not None or
            p.path not in ('','/') or (p.port is not None and not 1<=p.port<=65535)):
        raise ValueError(error)
    try:
        ip=ipaddress.ip_address(host)
    except ValueError:
        if len(host)>253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',x) for x in host.split('.')):
            raise ValueError(error) from None
        if re.fullmatch(r'[0-9.]+',host):
            raise ValueError(error)
    else:
        if not private_ha_address(host):
            raise ValueError(error)
        host=f'[{ip.compressed}]' if ip.version==6 else str(ip)
    return 'http://'+host+(f':{p.port}' if p.port not in (None,80) else '')


def exact(mapping, fields):
    if not isinstance(mapping, dict) or set(mapping) != set(fields):
        raise ValueError('Invalid settings fields')


def cleaned(settings, secrets):
    exact(settings, DEFAULT['settings'])
    if settings['temperatureUnit'] not in ('F','C'):raise ValueError('Choose Fahrenheit or Celsius')
    exact(settings['flags'], FLAGS)
    exact(settings['val'], ('enabled', 'scenes'))
    exact(settings['val']['scenes'], VAL_SCENES)
    if type(settings['val']['enabled']) is not bool or any(type(value) is not bool for value in settings['val']['scenes'].values()):
        raise ValueError('Val switches must be on or off')
    exact(settings['mapping'], METRICS)
    exact(settings['pageCopy'], SCENES)
    exact(settings['cameraLabels'], CAMERAS)
    exact(settings['cameraAliases'], CAMERAS)
    for key, limit in (('cameraCount', len(CAMERAS)), ('camerasPerPage', MAX_CAMERAS_PER_PAGE)):
        if type(settings[key]) is not int or not 1 <= settings[key] <= limit:
            raise ValueError(f'{key} must be between 1 and {limit}')
    exact(secrets, SECRETS)
    scenes = settings['scenes']
    if not isinstance(scenes, list) or len(scenes) != len(SCENES):
        raise ValueError('Include every scene once')
    for row in scenes:
        exact(row, ('id', 'enabled', 'seconds'))
        if (not isinstance(row['id'], str) or type(row['enabled']) is not bool or
                type(row['seconds']) is not int or not 5 <= row['seconds'] <= 180):
            raise ValueError('Scene seconds must be a whole number from 5 to 180')
    if {row['id'] for row in scenes} != set(SCENES):
        raise ValueError('Include every scene once')
    if any(type(value) is not bool for value in settings['flags'].values()):
        raise ValueError('Feature switches must be on or off')
    settings = deepcopy(settings)
    rows=settings['customCards']
    if not isinstance(rows,list) or len(rows)>CARD_LIMIT:
        raise ValueError('Too many cards')
    rows=[validate_card(row,SCENES) for row in rows]
    if len({row['id'] for row in rows})!=len(rows) or any(
            sum(row['scene']==scene for row in rows)>SCENE_LIMIT for scene in SCENES):
        raise ValueError('Duplicate card ID or too many cards on one page')
    settings['customCards']=rows
    settings['brand'] = text(settings['brand'], 60)
    settings['welcomeText'] = text(settings['welcomeText'], 140)
    racing=settings['racing']
    exact(racing,DEFAULT['settings']['racing'])
    if type(racing['enabled']) is not bool or type(racing['source']) is not str:
        raise ValueError('Invalid racing enable or source')
    if racing['source']:
        racing['source']=player_address(racing['source'])
    if racing['audience'] not in ('private','approved_tv') or not isinstance(racing['tvAddress'],str):
        raise ValueError('Invalid racing display access')
    if racing['tvAddress']:
        racing['tvAddress']=player_address(racing['tvAddress'])
    if racing['enabled'] and not racing['source']:
        raise ValueError('Enter the console private IPv4 address to enable Racing Telemetry')
    if (type(racing['port']) is not int or not 1024<=racing['port']<=65535 or 5200<=racing['port']<=5300 or
        racing['game'] not in GAME_NAME_BY_KEY or racing['view'] not in ('auto','engineering') or
        type(racing['grace']) is not int or not 0<=racing['grace']<=8):
        raise ValueError('Invalid racing profile, port or view')
    if settings['displayMotion'] not in ('system','reduced'):
        raise ValueError('Choose system or reduced motion')
    if settings['seasonalTheme'] not in ('off','auto','winter','spring','summer','autumn','halloween','christmas','newyear','independence'):
        raise ValueError('Invalid seasonal theme')
    if settings['printerVisibility'] not in ('active','configured'):
        raise ValueError('Invalid printer visibility')
    activity=settings['printerActivityCard']
    if not isinstance(activity,str) or (activity and not re.fullmatch(r'[a-f0-9]{32}',activity)):
        raise ValueError('Invalid printer activity card')
    # New modules are always private; older user configurations remain intact.
    for row in rows:
        if row['scene'] in MODULE_SCENES:
            row['guest']=False
    if settings['weatherGraphics'] not in ('static','animated'):
        raise ValueError('Choose static or animated weather graphics')
    if settings['timeFormat'] not in ('12h','24h'):
        raise ValueError('Invalid display time format')
    if settings['familyLayout'] not in ('week','month'):
        raise ValueError('Invalid Family Calendar layout')
    if settings['workLayout'] not in ('standard','travel'):
        raise ValueError('Invalid Work layout')
    if type(settings['useHomeAssistant']) is not bool:
        raise ValueError('Invalid integration choice')
    for key,copy in settings['pageCopy'].items():
        exact(copy,('name','headline'))
        copy['name']=text(copy['name'],40) or LABELS[key]
        copy['headline']=text(copy['headline'],75)
    if not settings['brand'] or settings['theme'] not in ('slate','navy','amber'):
        raise ValueError('Choose a brand name and palette')
    settings['video']=video_id(settings['video'])
    settings['warningVideo']=video_id(settings['warningVideo'])
    settings['watchVideo']=video_id(settings['watchVideo'])
    artwork=text(settings['artwork'],72)
    if artwork and not ASSET.fullmatch(artwork):
        raise ValueError('Invalid artwork')
    settings['artwork']=artwork
    settings['ha_url'] = ha_origin(settings['ha_url'])
    weather=settings['weather']
    exact(weather,DEFAULT['settings']['weather'])
    if (type(weather['enabled']) is not bool or type(weather['fallback']) is not bool or
            type(weather['firstPointAutoEnable']) is not bool or
            weather['temperatureSource'] not in ('ha','nws','tempest')):
        raise ValueError('Invalid weather settings')
    for key,limit in (('latitude',90),('longitude',180)):
        value=weather[key]
        if value is not None and (type(value) not in (float,int) or not math.isfinite(value) or abs(value)>limit):
            raise ValueError('Invalid coordinate')
    weather['identification']=text(weather['identification'],150)
    if weather['identification'] and not re.fullmatch(r'[ -~]+',weather['identification']):
        raise ValueError('Weather service contact must be plain text')
    if weather['enabled'] and (weather['latitude'] is None or weather['longitude'] is None):
        raise ValueError('NWS mode needs a confirmed point')

    for key, value in settings['mapping'].items():
        value = text(value, 110)
        if key=='robot_map':
            if value and not re.fullmatch(r'image[.][a-z0-9_]{1,100}',value):
                raise ValueError('Choose a Home Assistant image entity for the optional robot map.')
            settings['mapping'][key]=value
            continue
        if key in ROBOROCK_FIELDS:
            if value and not re.fullmatch(re.escape(ROBOROCK_FIELDS[key][2])+r'[.][a-z0-9_]{1,100}',value):
                raise ValueError('Use the matching entity type for each Roborock reading.')
            settings['mapping'][key]=value
            continue
        climate = key in ('indoor','comfort_action') and re.fullmatch(r'climate\.[a-z0-9_]{1,100}',value)
        panel=key=='alarm_state' and re.fullmatch(r'alarm_control_panel[.][a-z0-9_]{1,100}',value)
        if key=='alarm_state' and value and not panel:
            raise ValueError('Choose an alarm control panel entity for Home Watch')
        alarm_binary=key=='alarm_fault' or key.startswith('alarm_contact_')
        compatible_binary=alarm_binary and re.fullmatch(r'binary_sensor[.][a-z0-9_]{1,100}',value)
        if alarm_binary and value and not compatible_binary:
            raise ValueError('Choose a binary sensor for alarm contacts or trouble')
        if value and not ENTITY.fullmatch(value) and not climate and not panel and not compatible_binary:
            raise ValueError('Use sensor entity IDs, or a climate entity for Indoor temperature or HVAC action')
        settings['mapping'][key] = value
    alarm_binary_values=[value for key,value in settings['mapping'].items() if value and (
        key=='alarm_fault' or key.startswith('alarm_contact_'))]
    if len(set(alarm_binary_values))!=len(alarm_binary_values):
        raise ValueError('Map each alarm contact or trouble sensor only once')
    settings['cameraLabels'] = {key: text(value, 35) or 'Camera' for key,value in settings['cameraLabels'].items()}
    for key, value in settings['cameraAliases'].items():
        value = text(value, 40)
        if value and not ALIAS.fullmatch(value):
            raise ValueError('Use a relay alias with lowercase letters, digits, underscores or hyphens')
        settings['cameraAliases'][key] = value
    secrets = {key: text(value, 2048) if key == 'ha_token' else url(value, webcal=key in ('family_ical','work_ical')) for key,value in secrets.items()}
    return settings, secrets


LAYOUT_KEYS = ('brand','welcomeText','theme','artwork','scenes','pageCopy','customCards','workLayout','familyLayout','timeFormat','weatherGraphics','displayMotion','seasonalTheme')
LAYOUT_FORMAT = 'radio-valley-layout-1'


def layout_document(settings):
    return {'format':LAYOUT_FORMAT,'layout':{key:deepcopy(settings[key]) for key in LAYOUT_KEYS}}


def with_optional_scenes(settings):
    """Preserve older profiles; newly introduced private scenes default off."""
    scenes,copy=settings.get('scenes'),settings.get('pageCopy')
    if not isinstance(scenes,list) or not isinstance(copy,dict) or not all(
            isinstance(row,dict) and isinstance(row.get('id'),str) for row in scenes):
        return settings
    keys={row['id'] for row in scenes}
    missing=set(SCENES)-keys
    if keys!=set(copy) or not missing or not missing<= {'laundry','homewatch','roborock','domestic','printer','infrastructure'} or keys-set(SCENES):
        return settings
    added=[key for key in SCENES if key in missing]
    return {**settings,'scenes':scenes+[{'id':key,'enabled':False,'seconds':15} for key in added],
            'pageCopy':{**copy,**{key:{'name':LABELS[key],'headline':''} for key in added}}}


def import_layout(document, settings, secrets):
    exact(document,('format','layout'))
    if document['format']!=LAYOUT_FORMAT:
        raise ValueError('Unsupported layout format')
    layout=document['layout']
    if isinstance(layout,dict):
        layout={**{key:settings[key] for key in ('familyLayout','timeFormat','weatherGraphics','displayMotion','seasonalTheme')},**layout}
    exact(layout,LAYOUT_KEYS)
    return cleaned(settings|with_optional_scenes(layout),secrets)[0]


class Store:
    def __init__(self, directory, bootstrap=None):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not owner_private(self.directory):
            raise ValueError('The data directory must be owner-only (0700)')
        self.path = self.directory / 'settings.json'
        self.lock = Lock()
        self.data = deepcopy(DEFAULT)
        self.data['cameraRelay'] = deepcopy(CAMERA_RELAY_OFF)
        if self.path.exists() or self.path.is_symlink():
            if not owner_private(self.path) or self.path.stat().st_size > 65536:
                raise ValueError('The settings file must be owner-only (0600)')
            with self.path.open(encoding='utf-8') as handle:
                document = json.load(handle)
            stored_settings = DEFAULT['settings'] | with_optional_scenes(document['settings'])
            if isinstance(stored_settings.get('racing'),dict):
                stored_settings['racing']=DEFAULT['settings']['racing'] | stored_settings['racing']
            for key in ('cameraLabels', 'cameraAliases'):
                if isinstance(stored_settings.get(key), dict):
                    stored_settings[key] = DEFAULT['settings'][key] | stored_settings[key]
            if isinstance(stored_settings.get('flags'),dict):
                prior_flags=stored_settings['flags']
                stored_settings['flags']=DEFAULT['settings']['flags'] | prior_flags
                if 'showWarningVideo' not in prior_flags:
                    stored_settings['flags']['showWarningVideo']=bool(stored_settings.get('warningVideo'))
            prior_weather=stored_settings.get('weather')
            if isinstance(prior_weather,dict) and 'firstPointAutoEnable' not in prior_weather:
                stored_settings['weather']={**prior_weather,'firstPointAutoEnable':prior_weather.get('latitude') is None and prior_weather.get('longitude') is None}
            if isinstance(stored_settings.get('mapping'),dict):
                stored_settings['mapping']={**{key:'' for key in METRICS},**stored_settings['mapping']}
            val = stored_settings.get('val')
            if isinstance(val, dict) and isinstance(val.get('scenes'), dict) and 'backup' not in val['scenes']:
                val['scenes']['backup'] = True
            if 'useHomeAssistant' not in document['settings'] and stored_settings['ha_url']:
                stored_settings['useHomeAssistant']=True
            settings, secrets = cleaned(stored_settings, DEFAULT['secrets'] | document['secrets'])
            revision = document['revision']
            if type(revision) is not int or revision < 0:
                raise ValueError('Invalid stored revision')
            try:
                relay=camera_relay_saved(document.get('cameraRelay',CAMERA_RELAY_OFF),len(CAMERAS))
            except ValueError:
                relay=deepcopy(CAMERA_RELAY_OFF)
            self.data = dict(revision=revision, settings=settings, secrets=secrets, cameraRelay=relay)
        elif bootstrap and (bootstrap.exists() or bootstrap.is_symlink()):
            if bootstrap.is_symlink() or not bootstrap.is_file() or bootstrap.stat().st_size>65536:
                raise ValueError('Invalid bootstrap layout file')
            with bootstrap.open(encoding='utf-8') as handle:
                layout=import_layout(json.load(handle),self.data['settings'],self.data['secrets'])
            self.update(0,layout,{})

    def snapshot(self):
        with self.lock:
            return deepcopy(self.data)

    def update(self, revision, settings, patch, *, camera_relay=None):
        if not isinstance(patch, dict) or not set(patch) <= set(SECRETS):
            raise ValueError('Invalid secret fields')
        with self.lock:
            if type(revision) is not int or revision != self.data['revision']:
                return False
            settings, secrets = cleaned(settings, self.data['secrets'] | patch)
            if (camera_relay is not None or any(secrets[k] or settings['cameraAliases'][k] for k in CAMERAS)
                    or any(r['enabled'] and r['id']=='cameras' for r in settings['scenes'])):
                raise ValueError('Cameras are unavailable in the Pi release.')
            old_count=self.data['settings']['cameraCount']
            old_page=self.data['settings']['camerasPerPage']
            if settings['cameraCount']>max(6,old_count) or settings['camerasPerPage']>max(6,old_page):
                raise ValueError('New profiles support up to six camera slots. Existing larger layouts cannot be increased.')
            relay=self.data['cameraRelay'] if camera_relay is None else camera_relay_saved(camera_relay,len(CAMERAS))
            after = dict(revision=revision+1, settings=settings, secrets=secrets, cameraRelay=relay)
            atomic_private(self.path, json.dumps(after).encode('utf-8'))
            self.data = after
            return True
