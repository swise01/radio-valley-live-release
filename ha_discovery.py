"""Read-only Home Assistant device discovery; never send credentials or raw HA data to the viewer."""
from hashlib import sha256
import json
import logging
import math
from pathlib import Path
import re
import sys
from time import monotonic
from urllib.parse import urlsplit, urlunsplit

from settings import ENTITY, STATION_METRICS

WHEEL='websockets-16.0-py3-none-any.whl'
WHEEL_SHA='1637db62fad1dc833276dded54215f2c7fa46912301a24bd94d45d46a011ceec'
wheel=Path(__file__).resolve().parent/'vendor'/WHEEL
try:
    vendored=wheel.is_file() and sha256(wheel.read_bytes()).hexdigest()==WHEEL_SHA
except OSError:
    vendored=False
connect=None
if vendored:
    sys.path.insert(0,str(wheel))
    try:
        from websockets.sync.client import connect
    except ImportError:
        pass
    finally:
        sys.path.remove(str(wheel))

_LOG=logging.getLogger('rvl.ha.discovery')
_LOG.addHandler(logging.NullHandler())
_LOG.propagate=False
_LOG.setLevel(logging.CRITICAL)
TEMP={'°F','°C'}
WIND={'mph','km/h','m/s','kn','ft/s','knots'}
RAIN={'mm','cm','in','inch','inches'}
PRESSURE={'hPa','mbar','inHg','inHg','kPa','Pa','bar','mmHg'}
UV={'','UV','UV index','UV Index'}
COMPATIBLE={
    'outside':TEMP,'indoor':TEMP,'demand':{'W','kW'},'energy':{'Wh','kWh'},
    'runtime':{'s','min','h'},'charge':{'%'},
    'weather_humidity':{'%'},'weather_wind':WIND,'weather_gust':WIND,
    'weather_rain_today':RAIN,'weather_pressure':PRESSURE,'weather_uv':UV,
}
CLASSES={
    'outside':{'temperature'},'indoor':{'temperature'},'demand':{'power'},'energy':{'energy'},
    'runtime':{'duration'},'charge':{'battery'},
    'weather_humidity':{'humidity'},'weather_wind':{'wind_speed','speed'},'weather_gust':{'wind_speed','speed'},
    'weather_rain_today':{'precipitation','distance'},'weather_pressure':{'atmospheric_pressure','pressure'},
    'weather_uv':set(),
}
WORD_TESTS={
    'outside':r'\b(?:outdoor|outside|air) temperature\b|\btemperature\b',
    'indoor':r'\b(?:indoor|room|inside) temperature\b',
    'demand':r'\b(?:demand|instantaneous power|power)\b',
    'energy':r'\b(?:energy today|daily energy|today energy)\b',
    'runtime':r'\b(?:runtime|run time|time remaining)\b',
    'charge':r'\b(?:battery charge|battery level|charge)\b',
    'weather_humidity':r'\bhumidity\b',
    'weather_wind':r'\bwind (?:speed|avg|average)\b',
    'weather_gust':r'\bgust(?:s)?\b',
    'weather_rain_today':r'\b(?:rain(?:fall)? today|today s rain(?:fall)?|daily rain(?:fall)?|rain daily|today rain|rain accumulation today|daily precipitation|precipitation today)\b',
    'weather_pressure':r'\b(?:barometric|pressure)\b',
    'weather_uv':r'\buv(?: index)?\b',
}
WORD_TESTS={key:re.compile(pattern) for key,pattern in WORD_TESTS.items()}
MAX_STATES=5_000


def _text(value,limit=82):
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in value).split())[:limit] if isinstance(value,str) else ''


def _message(ws,deadline):
    left=deadline-monotonic()
    if left<=0:
        raise TimeoutError()
    item=json.loads(ws.recv(timeout=min(2.2,left)))
    if not isinstance(item,dict):
        raise ValueError('Invalid Home Assistant message')
    return item


def _websocket_inventory(base,token,*,connector=None):
    parts=urlsplit(base)
    if parts.scheme!='https' or not parts.hostname or parts.username is not None or parts.password is not None or parts.path not in ('','/') or parts.query or parts.fragment:
        raise ValueError('Discovery requires the saved HTTPS origin')
    connector=connector or connect
    if connector is None:
        raise OSError('Optional WebSocket transport unavailable')
    endpoint=urlunsplit(('wss',parts.netloc,'/api/websocket','',''))
    deadline=monotonic()+7.0
    with connector(endpoint,proxy=None,open_timeout=2.5,close_timeout=0.20,
                   compression=None,max_size=10_000_000,max_queue=8,ping_interval=None,logger=_LOG) as ws:
        if _message(ws,deadline).get('type')!='auth_required':
            raise ValueError('Unexpected Home Assistant handshake')
        ws.send(json.dumps({'type':'auth','access_token':token},separators=(',',':')))
        if _message(ws,deadline).get('type')!='auth_ok':
            raise PermissionError('Saved authorization was not accepted')
        def command(id,method):
            ws.send(json.dumps({'id':id,'type':method}))
            data=_message(ws,deadline)
            if data.get('id')!=id or data.get('type')!='result' or data.get('success') is not True:
                return None
            return data.get('result')
        rows=command(1,'get_states')
        if not isinstance(rows,list):
            raise OSError('Could not read Home Assistant states')
        registry=devices=areas=None
        try:
            registry=command(2,'config/entity_registry/list_for_display')
            if isinstance(registry,dict) and isinstance(registry.get('entities'),list):
                devices=command(3,'config/device_registry/list')
                areas=command(4,'config/area_registry/list')
        except Exception:
            # States are already authorization-filtered. Show them even if registry metadata is denied or slow.
            pass
        return rows,registry,devices,areas


def _keys(item):
    attributes=item.get('attributes')
    return attributes if isinstance(attributes,dict) else {}


def _readable(row):
    entity=row.get('entity_id')
    return isinstance(entity,str) and ENTITY.fullmatch(entity) is not None


def _available(row):
    try:return math.isfinite(float(row.get('state')))
    except (TypeError,ValueError,OverflowError):return False


def _keys_of_collection(rows,key='id'):
    return {row[key]:row for row in rows if isinstance(row,dict) and isinstance(row.get(key),str)} if isinstance(rows,list) else {}


def _compatible(row):
    attributes=_keys(row)
    unit=_text(attributes.get('unit_of_measurement'),20)
    name=_text(attributes.get('friendly_name'),120) or row['entity_id']
    words=re.sub('[^a-z0-9]+',' ',(name+' '+row['entity_id'].split('.',1)[-1]).casefold())
    device_class=_text(attributes.get('device_class'),40)
    compatible=[]; strong=[]
    if not row['entity_id'].startswith('sensor.'):
        return compatible,strong
    for field,units in COMPATIBLE.items():
        if unit not in units:
            continue
        named=bool(WORD_TESTS[field].search(words))
        typed=device_class in CLASSES[field]
        if field=='weather_uv' and not named:
            continue
        if field=='weather_gust' and not named or field=='weather_wind' and WORD_TESTS['weather_gust'].search(words):
            continue
        if field=='weather_pressure' and re.search(r'\b(?:trend|delta|tendency)\b',words):
            continue
        if field in ('weather_humidity','charge') and not (named or typed):
            continue
        if field in ('weather_rain_today','runtime','energy') and not (named or typed):
            continue
        if field in ('outside','indoor') and re.search(r'\b(?:dew point|soil|battery|wet bulb)\b',words):
            continue
        compatible.append(field)
        if named or typed and field not in ('weather_rain_today','energy','runtime','indoor','outside'):
            strong.append(field)
    return compatible,strong


def _group_inventory(rows,registry,devices,areas,mapping):
    compact=registry.get('entities') if isinstance(registry,dict) else None
    by_entity=_keys_of_collection(compact,'ei')
    by_device=_keys_of_collection(devices)
    by_area=_keys_of_collection(areas,'area_id')
    groups={};readable={}
    fitting=[row for row in rows if isinstance(row,dict) and _readable(row)]
    if len(fitting)>MAX_STATES:
        return {'status':'too_many','groups':[],'missing':[]}
    for row in fitting:
        entity=row['entity_id']
        if entity in readable:continue
        readable[entity]=row
        item=by_entity.get(entity,{})
        linked=item.get('di') if isinstance(item.get('di'),str) else ''
        device=by_device.get(linked,{})
        area=item.get('ai') or device.get('area_id')
        location=by_area.get(area,{}) if isinstance(area,str) else {}
        attrs=_keys(row)
        typed,strong=_compatible(row)
        if not typed:continue
        provider=_text(item.get('pl'),45) if linked else ''
        guid=linked+':'+provider if linked else 'states'
        name=(_text(device.get('name_by_user')) or _text(device.get('name')) or _text(device.get('model'))) if linked else ''
        group=groups.setdefault(guid,{'id':guid,'name':name or ('Home Assistant device' if linked else 'Other readable sensors'),
                                    'room':_text(location.get('name')),'provider':provider,
                                    'entities':[]})
        if item.get('ec') or item.get('hb') or not linked:
            strong=[]
        group['entities'].append({'id':entity,'name':_text(attrs.get('friendly_name')) or _text(item.get('en')) or entity,
            'unit':_text(attrs.get('unit_of_measurement'),20),'available':_available(row),'slots':typed,'strong':strong})
    for group in groups.values():
        entries=group['entities']
        group['entities']=sorted(entries,key=lambda e:(not e['available'],e['name'].casefold(),e['id']))
        picks={}
        for key in STATION_METRICS:
            candidates=[row['id'] for row in entries if row['available'] and key in row['strong']]
            if len(candidates)==1:
                picks[key]=candidates[0]
        # Never recommend the same ambiguous reading for two fields.
        group['suggestions']={k:v for k,v in picks.items() if list(picks.values()).count(v)==1}
        for item in entries:item.pop('strong',None)
    return {'status':'ready' if isinstance(compact,list) else 'states_only',
            'groups':sorted(groups.values(),key=lambda g:(g['id']=='states',-len(g['suggestions']),g['name'].casefold(),g['id'])),
            'missing':[key for key,entity in mapping.items() if entity and entity not in readable]}


def discover(settings,token,*,fallback):
    base=settings.get('ha_url','')
    if not settings.get('useHomeAssistant') or not base or not token:
        return {'status':'not_connected','groups':[],'missing':[]}
    registry=devices=areas=None
    try:
        rows,registry,devices,areas=_websocket_inventory(base,token)
    except Exception:
        # Keep the existing TLS-validated, redirect-free REST path as the fallback.
        try:
            rows=fallback(base,token)
        except Exception:
            return {'status':'unavailable','groups':[],'missing':[]}
    if not isinstance(rows,list):return {'status':'unavailable','groups':[],'missing':[]}
    return _group_inventory(rows,registry,devices,areas,settings.get('mapping',{}))
