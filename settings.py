"""Validate and persist one settings document for both local listeners."""
import json
import math
import os
import re
import tempfile
from copy import deepcopy
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from cards import CARD_LIMIT, SCENE_LIMIT, validate_card

SCENES = ('now', 'weather', 'comfort', 'power', 'backup', 'calendar', 'work', 'cameras')
LABELS = dict(zip(SCENES, ('Now', 'Weather', 'Comfort', 'Power & Energy', 'Backup Power', 'Calendar', 'Work', 'Cameras')))
STATION_METRICS = ('outside','weather_humidity','weather_wind','weather_gust','weather_rain_today','weather_pressure','weather_uv')
METRICS = {
    'outside': ('weather', 'Outside'), 'indoor': ('comfort', 'Indoor'),
    'demand': ('power', 'Demand'), 'energy': ('power', 'Energy today'),
    'runtime': ('backup', 'Estimated runtime'), 'charge': ('backup', 'Battery charge'),
    'weather_humidity': ('weather', 'Humidity'), 'weather_wind': ('weather', 'Wind speed'),
    'weather_gust': ('weather', 'Wind gust'), 'weather_rain_today': ('weather', 'Rain today'),
    'weather_pressure': ('weather', 'Pressure'), 'weather_uv': ('weather', 'UV index'),
}
FLAGS = ('sampleReadings', 'weatherVideo', 'rehearsals', 'allowPrivate')
VAL_SCENES = ('now', 'power', 'comfort', 'weather')
CAMERAS = ('camera_1','camera_2','camera_3','camera_4')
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

IDENTITY_KEYS = ('stationID', 'homeName', 'valIdentityTemplate')
IDENTITY_TOKENS = re.compile(r"\{(stationID|homeName)\}")

DEFAULT = {
    'revision': 0,
    'settings': {
        **dict.fromkeys(IDENTITY_KEYS, ''),
        'brand': 'Radio Valley Live', 'welcomeText': 'Your local station for weather and household updates.',
        'useHomeAssistant': False, 'customCards':[], 'workLayout':'standard', 'familyLayout':'week', 'timeFormat':'24h', 'weatherGraphics':'static',
        'pageCopy': {name:{'name':LABELS[name], 'headline':''} for name in SCENES}, 'theme': 'slate', 'artwork': '', 'video': '',
        'scenes': [{'id': name, 'enabled': name not in ('work','cameras'), 'seconds': 15} for name in SCENES],
        'mapping': {key: '' for key in METRICS},
        'cameraAliases': dict.fromkeys(CAMERAS, ''),
        'cameraLabels': {key: f'Camera {i}' for i, key in enumerate(CAMERAS, 1)},
        'flags': {'sampleReadings': True, 'weatherVideo': False, 'rehearsals': True, 'allowPrivate': False},
        'val': {'enabled': True, 'scenes': {name: True for name in VAL_SCENES}},
        'ha_url': '',
        'weather': {'enabled':False, 'latitude':None, 'longitude':None, 'identification':'',
                    'temperatureSource':'ha', 'fallback':False},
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


def exact(mapping, fields):
    if not isinstance(mapping, dict) or set(mapping) != set(fields):
        raise ValueError('Invalid settings fields')


def cleaned(settings, secrets):
    exact(settings, DEFAULT['settings'])
    exact(settings['flags'], FLAGS)
    exact(settings['val'], ('enabled', 'scenes'))
    exact(settings['val']['scenes'], VAL_SCENES)
    if type(settings['val']['enabled']) is not bool or any(type(value) is not bool for value in settings['val']['scenes'].values()):
        raise ValueError('Val switches must be on or off')
    exact(settings['mapping'], METRICS)
    exact(settings['pageCopy'], SCENES)
    exact(settings['cameraLabels'], CAMERAS)
    exact(settings['cameraAliases'], CAMERAS)
    exact(secrets, SECRETS)
    scenes = settings['scenes']
    if not isinstance(scenes, list) or len(scenes) != len(SCENES):
        raise ValueError('Include every scene once')
    for row in scenes:
        exact(row, ('id', 'enabled', 'seconds'))
        if (not isinstance(row['id'], str) or type(row['enabled']) is not bool or
                type(row['seconds']) is not int or not 5 <= row['seconds'] <= 180):
            raise ValueError('Scene seconds must be a whole number from 5 to 180')
    if {row['id'] for row in scenes} != set(SCENES) or not any(
        row['enabled'] and row['id'] not in ('calendar','work','cameras') for row in scenes
    ):
        raise ValueError('Include every scene once and enable a scene available in Guest')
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
    for key, limit in zip(IDENTITY_KEYS, (16, 48, 95)):
        value = text(settings[key], limit)
        remainder = IDENTITY_TOKENS.sub('', value) if key == 'valIdentityTemplate' else value
        if any(ch in remainder for ch in '{}<>') or (key == 'valIdentityTemplate' and value and remainder == value):
            raise ValueError('Use plain identity text and only the listed Val placeholders')
        settings[key] = value
    settings['brand'] = text(settings['brand'], 60)
    settings['welcomeText'] = text(settings['welcomeText'], 140)
    if settings['timeFormat'] not in ('12h','24h'):
        raise ValueError('Invalid display time format')
    if settings['weatherGraphics'] not in ('static','animated'):
        raise ValueError('Choose static or animated weather graphics')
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
    artwork=text(settings['artwork'],72)
    if artwork and not ASSET.fullmatch(artwork):
        raise ValueError('Invalid artwork')
    settings['artwork']=artwork
    settings['ha_url'] = url(settings['ha_url'], origin=True)
    weather=settings['weather']
    exact(weather,DEFAULT['settings']['weather'])
    if (type(weather['enabled']) is not bool or type(weather['fallback']) is not bool or
            weather['temperatureSource'] not in ('ha','nws')):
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
        if value and not ENTITY.fullmatch(value):
            raise ValueError('Use sensor or binary_sensor entity IDs')
        settings['mapping'][key] = value
    settings['cameraLabels'] = {key: text(value, 35) or 'Camera' for key,value in settings['cameraLabels'].items()}
    for key, value in settings['cameraAliases'].items():
        value = text(value, 40)
        if value and not ALIAS.fullmatch(value):
            raise ValueError('Use a relay alias with lowercase letters, digits, underscores or hyphens')
        settings['cameraAliases'][key] = value
    secrets = {key: text(value, 2048) if key == 'ha_token' else url(value, webcal=key in ('family_ical','work_ical')) for key,value in secrets.items()}
    return settings, secrets


LAYOUT_KEYS = ('brand','welcomeText','theme','artwork','scenes','pageCopy','customCards','workLayout','familyLayout','timeFormat','weatherGraphics')
LAYOUT_FORMAT = 'radio-valley-layout-1'


def layout_document(settings):
    return {'format':LAYOUT_FORMAT,'layout':{key:deepcopy(settings[key]) for key in LAYOUT_KEYS}}


def import_layout(document, settings, secrets):
    exact(document,('format','layout'))
    if document['format']!=LAYOUT_FORMAT:
        raise ValueError('Unsupported layout format')
    layout=document['layout']
    if isinstance(layout,dict):
        layout={**{key:settings[key] for key in ('familyLayout','timeFormat','weatherGraphics')},**layout}
    exact(layout,LAYOUT_KEYS)
    return cleaned(settings|layout,secrets)[0]


class Store:
    def __init__(self, directory, bootstrap=None):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.is_symlink() or self.directory.stat().st_mode & 0o077:
            raise ValueError('The data directory must be owner-only (0700)')
        self.path = self.directory / 'settings.json'
        self.lock = Lock()
        self.data = deepcopy(DEFAULT)
        if self.path.exists() or self.path.is_symlink():
            if self.path.is_symlink() or self.path.stat().st_mode & 0o077 or self.path.stat().st_size > 65536:
                raise ValueError('The settings file must be owner-only (0600)')
            with self.path.open(encoding='utf-8') as handle:
                document = json.load(handle)
            stored_settings = DEFAULT['settings'] | document['settings']
            identity = document.get('identity', {})
            if not isinstance(identity, dict) or not set(identity) <= set(IDENTITY_KEYS):
                raise ValueError('Invalid saved identity')
            stored_settings.update(identity)
            if isinstance(stored_settings['mapping'],dict):
                extra=document.get('stationMapping',{})
                if not isinstance(extra,dict) or not set(extra)<=set(STATION_METRICS[1:]):
                    raise ValueError('Invalid saved station readings')
                stored_settings['mapping'] = DEFAULT['settings']['mapping'] | stored_settings['mapping'] | extra
            if 'useHomeAssistant' not in document['settings'] and stored_settings['ha_url']:
                stored_settings['useHomeAssistant']=True
            settings, secrets = cleaned(stored_settings, DEFAULT['secrets'] | document['secrets'])
            revision = document['revision']
            if type(revision) is not int or revision < 0:
                raise ValueError('Invalid stored revision')
            self.data = dict(revision=revision, settings=settings, secrets=secrets)
        elif bootstrap and (bootstrap.exists() or bootstrap.is_symlink()):
            if bootstrap.is_symlink() or not bootstrap.is_file() or bootstrap.stat().st_size>65536:
                raise ValueError('Invalid bootstrap layout file')
            with bootstrap.open(encoding='utf-8') as handle:
                layout=import_layout(json.load(handle),self.data['settings'],self.data['secrets'])
            self.update(0,layout,{})

    def snapshot(self):
        with self.lock:
            return deepcopy(self.data)

    def update(self, revision, settings, patch):
        if not isinstance(patch, dict) or not set(patch) <= set(SECRETS):
            raise ValueError('Invalid secret fields')
        with self.lock:
            if type(revision) is not int or revision != self.data['revision']:
                return False
            settings, secrets = cleaned(settings, self.data['secrets'] | patch)
            after = dict(revision=revision+1, settings=settings, secrets=secrets)
            # Keep new station slots in an optional document extension. Earlier 1.2
            # RC binaries ignore it and continue to read the six legacy slots.
            on_disk = deepcopy(after)
            on_disk['identity'] = {key:on_disk['settings'].pop(key) for key in IDENTITY_KEYS}
            on_disk['stationMapping'] = {key:on_disk['settings']['mapping'].pop(key) for key in STATION_METRICS[1:]}
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory, delete=False) as handle:
                temporary = Path(handle.name)
                try:
                    json.dump(on_disk, handle)
                    handle.flush()
                    os.fsync(handle.fileno())
                    os.replace(temporary, self.path)
                finally:
                    temporary.unlink(missing_ok=True)
            self.data = after
            return True
