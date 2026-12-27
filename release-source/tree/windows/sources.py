"""Optional, read-only adapters. Never return raw upstream responses or addresses."""
import json
import errno
from http.client import HTTPException, RemoteDisconnected
from ssl import SSLError
import math
import re
import socket
import ipaddress
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo

from settings import METRICS, WEATHER_METRICS, text, ha_origin, private_ha_address
from cards import ENTITY_ID, render_card
from family_month import expanded_month, project


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


# Supervisor grants app-administrator rights; this object only exposes a narrow
# application allowlist, not a Home Assistant permission scope.
SUPERVISOR_CORE = 'http://supervisor/core'


class SupervisorReadSource:
    __slots__ = ('_credential',)

    def __init__(self, credential):
        if not isinstance(credential, str) or not re.fullmatch(r'[A-Za-z0-9._~-]{16,4096}', credential):
            raise ValueError('Invalid built-in Home Assistant credential')
        self._credential = credential

    def open(self, url, data=None):
        if not url.startswith(SUPERVISOR_CORE + '/api/'):
            raise ValueError('Unsupported built-in Home Assistant request')
        path = url[len(SUPERVISOR_CORE):]
        fixed_templates = (ROBOROCK_TEMPLATE, *DEVICE_TEMPLATES.values())
        if data is None:
            entity = path.removeprefix('/api/states/')
            if path != '/api/' and (entity == path or not ENTITY_ID.fullmatch(entity)):
                raise ValueError('Unsupported built-in Home Assistant read')
        elif path != '/api/template' or not any(
                data == json.dumps({'template': t}).encode() for t in fixed_templates):
            raise ValueError('Unsupported built-in Home Assistant discovery')
        headers={'Accept-Encoding':'identity','Authorization':'Bearer '+self._credential}
        if data is not None:
            headers['Content-Type']='application/json'
        return build_opener(ProxyHandler({}), NoRedirect()).open(Request(url,data=data,headers=headers),timeout=3)

    def event_credential(self):
        # Only the fixed internal read-only event client uses this credential.
        return self._credential

    def ready(self):
        try:
            row=json.loads(bounded(SUPERVISOR_CORE+'/api/',1024,self))
            return isinstance(row,dict) and row.get('message')=='API running.'
        except HTTPError as error:
            error.close()
            return False
        except (OSError,ValueError):
            return False


def _private_http_request(url, headers, data):
    parts=urlsplit(url)
    origin=ha_origin('http://'+parts.netloc)
    source=urlsplit(origin)
    if not parts.path.startswith('/api/'):
        raise ValueError('Private Home Assistant HTTP is only for the API')
    port=source.port or 80
    try:
        literal=ipaddress.ip_address(source.hostname)
    except ValueError:
        answers=socket.getaddrinfo(source.hostname,port,type=socket.SOCK_STREAM)
        addresses=tuple(dict.fromkeys(row[4][0] for row in answers))
    else:
        addresses=(str(literal),)
    if not addresses or any(not private_ha_address(address) for address in addresses):
        raise ValueError('Unencrypted Home Assistant connections must resolve only to private LAN addresses')
    # Connect to the validated numeric address, not the DNS name again.
    host=ipaddress.ip_address(addresses[0])
    pinned=f'[{host.compressed}]' if host.version==6 else str(host)
    authority=pinned+(f':{port}' if port!=80 else '')
    target=urlunsplit(('http',authority,parts.path,parts.query,''))
    return build_opener(ProxyHandler({}),NoRedirect()).open(
        Request(target,data=data,headers={**headers,'Host':source.netloc}),timeout=3)


def upstream(url, token='', data=None):
    if isinstance(token, SupervisorReadSource):
        return token.open(url,data)
    headers = {'Accept-Encoding': 'identity'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if data is not None:
        headers['Content-Type']='application/json'
    if token and urlsplit(url).scheme=='http':
        return _private_http_request(url,headers,data)
    return build_opener(NoRedirect()).open(Request(url, data=data, headers=headers), timeout=3)


def _draft_template_transport(url, token, data):
    """Send a draft token directly over verified HTTPS or explicit private LAN HTTP."""
    headers={'Accept-Encoding':'identity','Authorization':'Bearer '+token,'Content-Type':'application/json'}
    if urlsplit(url).scheme=='http':
        return _private_http_request(url,headers,data)
    return build_opener(ProxyHandler({}),NoRedirect()).open(Request(url,data=data,headers=headers),timeout=3)


def bounded(url, limit, token=''):
    with upstream(url, token) as response:
        data = response.read(limit+1)
    if len(data) > limit:
        raise ValueError('Source is too large')
    return data



def exchange_failure(error):
    reason=getattr(error,'reason',error)
    if isinstance(reason,SSLError):
        return 'tls'
    if isinstance(reason,socket.gaierror):
        return 'connection-dns'
    number=getattr(reason,'errno',None)
    if number in (errno.EHOSTUNREACH,errno.ENETUNREACH,errno.ENETDOWN,errno.EADDRNOTAVAIL,getattr(errno,'EHOSTDOWN',-1)):
        return 'connection-unreachable'
    if number==errno.ECONNREFUSED:
        return 'connection-refused'
    if number in (errno.EACCES,errno.EPERM):
        return 'connection-denied'
    if isinstance(reason,TimeoutError) or number==errno.ETIMEDOUT:
        return 'connection-timeout'
    if isinstance(reason,RemoteDisconnected) or number in (errno.ECONNRESET,errno.EPIPE):
        return 'connection-closed'
    if isinstance(reason,HTTPException):
        return 'connection-http'
    return 'connection'

def ha_failure(error):
    if isinstance(error,HTTPError):
        error.close()
        if 300<=error.code<400:return 'redirect'
        return {400:'bad-request',401:'unauthorized',403:'forbidden',404:'endpoint',429:'limited',
                502:'proxy',503:'proxy',504:'proxy'}.get(error.code,'service')
    return exchange_failure(error) if isinstance(error,(OSError,HTTPException)) else 'response'


def check_ha_access(origin,token):
    if not origin or not token:return 'not-connected'
    try:
        with _draft_template_transport(origin+'/api/',token,None) as response:
            payload=response.read(1025)
        if len(payload)>1024:return 'response'
        data=json.loads(payload)
        return 'ready' if isinstance(data,dict) and data.get('message')=='API running.' else 'response'
    except (ValueError,OSError,HTTPException,RecursionError) as error:
        return ha_failure(error)


def ha_connection_ready(settings, token):
    """Verify saved user auth with one bounded read; never return upstream details."""
    origin = settings.get('ha_url', '')
    try:
        if not token or not origin or ha_origin(origin) != origin:
            return False
        row = json.loads(bounded(origin + '/api/', 1024, token))
        return isinstance(row, dict) and row.get('message') == 'API running.'
    except HTTPError as error:
        error.close()
        return False
    except (OSError, ValueError):
        return False


def entity_state(settings, token, entity):
    if (not settings['useHomeAssistant'] or not settings['ha_url'] or not token
            or not ENTITY_ID.fullmatch(entity)):
        return None
    try:
        row=json.loads(bounded(settings['ha_url']+'/api/states/'+quote(entity,safe='.'),16384,token))
        configured=row.get('entity_id',entity)
        return row if configured==entity else None
    except (OSError,ValueError,AttributeError):
        return None


def entity_picker(settings, token, query):
    if not settings['useHomeAssistant'] or not settings['ha_url'] or not token:
        return []
    try:
        rows=json.loads(bounded(settings['ha_url']+'/api/states',2_000_000,token))
    except (OSError,ValueError):
        return []
    if not isinstance(rows,list):
        return []
    ids={row.get('entity_id') for row in rows if isinstance(row,dict)
         and isinstance(row.get('entity_id'),str) and ENTITY_ID.fullmatch(row['entity_id'])
         and query in row['entity_id']}
    return sorted(ids)[:65]


# No request parameter becomes a URL path, a template fragment, or an HA service call.
ROBOROCK_TEMPLATE = """{% set all = integration_entities('roborock') | sort %}
{%- set props = namespace(rows=[]) %}
{%- for robot in (all | select('match','^vacuum[.]') | list)[:24] %}
  {%- set dev = device_id(robot) %}
  {%- if dev and states(robot) not in ('unknown','unavailable') and not state_attr(robot,'restored') %}
    {%- set b = namespace(ids=[]) %}
    {%- for sibling in (device_entities(dev) | sort)[:100] if sibling in all and sibling.startswith('sensor.') %}
      {%- if state_attr(sibling,'device_class') == 'battery' and state_attr(sibling,'unit_of_measurement') == '%'
             and not state_attr(sibling,'restored') %}
        {%- set reading = states(sibling) | float(-1) %}
        {%- if 0 <= reading <= 100 %}{%- set b.ids = b.ids + [sibling] %}{%- endif %}
      {%- endif %}
    {%- endfor %}
    {%- set props.rows = props.rows + [{'vacuum':robot,'batteries':b.ids,'name':state_attr(robot,'friendly_name')}] %}
  {%- endif %}
{%- endfor -%}
{{ props.rows | to_json }}"""


def roborock_templates(settings, token, *, transport=None):
    if not settings['useHomeAssistant'] or not settings['ha_url'] or not token:
        return {'status':'not_connected','robots':[]}
    try:
        payload=json.dumps({'template':ROBOROCK_TEMPLATE}).encode()
        with (transport or upstream)(settings['ha_url']+'/api/template',token,payload) as response:
            data=response.read(65537)
        if len(data)>65536:
            raise ValueError('Oversized device discovery')
        rows=json.loads(data)
        if not isinstance(rows,list) or len(rows)>24:
            raise ValueError('Invalid device discovery')
    except HTTPError as error:
        error.close()
        return {'status':'not_permitted' if error.code in (401,403) else 'unavailable','robots':[]}
    except (OSError, ValueError):
        return {'status':'unavailable','robots':[]}
    robots=[]
    seen=set()
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'vacuum','batteries','name'}:
            continue
        vacuum=row['vacuum']
        if (not isinstance(vacuum,str) or not vacuum.startswith('vacuum.')
                or not ENTITY_ID.fullmatch(vacuum) or vacuum in seen):
            continue
        seen.add(vacuum)
        name=row['name']
        name=(''.join(c for c in name[:100] if c.isprintable()).strip()[:55]
              if isinstance(name,str) else '') or vacuum
        cards=[{'entity':vacuum,'title':'Robot status','mode':'status'}]
        b=row['batteries']
        if (isinstance(b,list) and len(b)==1 and isinstance(b[0],str)
                and b[0].startswith('sensor.') and ENTITY_ID.fullmatch(b[0])):
            cards.append({'entity':b[0],'title':'Robot battery','mode':'number'})
        robots.append({'name':name,'cards':cards})
    return {'status':'ready','robots':robots}


# The caller selects one fixed template, never a free-form template, service, URL, or network target.
_DEVICE_FIELDS = {
    'weather': {'outside': ('temperature', ('°C','°F')),
                'weather_humidity': ('humidity', ('%',)),
                'weather_wind': ('wind_speed', ('mph','km/h','m/s','kn')),
                'weather_rain': ('precipitation', ('in','mm'))},
    'power': {'demand': ('power', ('W','kW')), 'energy': ('energy', ('Wh','kWh')),
              'current': ('current', ('A','mA'))},
    'homewatch': {'alarm_state':None},
    'comfort': {'indoor': None, 'comfort_action': None},
    **{kind:{f'{kind}_{role}':None for role in ('status','progress','power')} for kind in ('washer','dryer')},
}
_HVAC_ACTIONS = {'cooling':'Cooling','heating':'Heating','idle':'Idle','off':'Off',
                 'fan':'Fan','drying':'Drying','defrosting':'Defrosting','preheating':'Preheating'}
_HVAC_MODES = ('off','heat','cool','heat_cool','auto','dry','fan_only')
_SENSOR_TEMPLATE = """{% set classes = DEVICE_CLASSES %}
{% set p = namespace(rows=[], overflow=false) %}
{% for s in states.sensor if s.attributes.get('device_class') in classes %}
  {% set dev = device_id(s.entity_id) %}
  {% if dev %}
    {% if p.rows | length < 384 %}
      {% set period = 'unspecified' %}
      {% set reset = as_datetime(s.attributes.get('last_reset'), none) %}
      {% if reset is not none and reset.tzinfo is not none %}
        {% set r = as_local(reset) %}
        {% if r.date() == now().date() and r.hour == 0 and r.minute == 0 %}
          {% set period = 'midnight_today' %}
        {% endif %}
      {% endif %}
      {% set p.rows = p.rows + [{'device':dev,'name':device_attr(dev,'name_by_user') or device_attr(dev,'name'),
          'entity':s.entity_id,'class':s.attributes.get('device_class'),'unit':s.attributes.get('unit_of_measurement'),
          'state':s.state,'restored':s.attributes.get('restored',false),'period':period,
          'action':none,'temperature':none}] %}
    {% else %}{% set p.overflow = true %}{% endif %}
  {% endif %}
{% endfor %}
{{ {'overflow':p.overflow,'rows':p.rows} | to_json }}"""
_CLIMATE_TEMPLATE = """{% set p = namespace(rows=[], overflow=false) %}
{% for s in states.climate %}
  {% set dev = device_id(s.entity_id) %}
  {% if dev %}
    {% if p.rows | length < 384 %}
      {% set p.rows = p.rows + [{'device':dev,'name':device_attr(dev,'name_by_user') or device_attr(dev,'name'),
          'entity':s.entity_id,'class':none,'unit':s.attributes.get('temperature_unit'),'state':s.state,'restored':s.attributes.get('restored',false),
          'period':'unspecified','action':s.attributes.get('hvac_action'),
          'temperature':s.attributes.get('current_temperature')}] %}
    {% else %}{% set p.overflow = true %}{% endif %}
  {% endif %}
{% endfor %}
{{ {'overflow':p.overflow,'rows':p.rows} | to_json }}"""
_LAUNDRY_PATTERN={'washer':'(?:washer|washing_machine)', 'dryer':'(?:dryer|tumble_dryer)'}
_LAUNDRY_TEMPLATE=_SENSOR_TEMPLATE.replace(
    "s.attributes.get('device_class') in classes",
    "s.entity_id is match('^sensor[.](?:[a-z0-9]+_)*APPLIANCE(?:_|$)') and (s.attributes.get('device_class') in classes or s.attributes.get('unit_of_measurement') == '%')"
).replace('DEVICE_CLASSES', "['enum','power']")
# Only panel roots and binary entities attached directly in the HA device registry.
# No location, friendly_name, history, state or other attributes for linked sensors.
_HOME_WATCH_TEMPLATE = """{% set p = namespace(rows=[], panels=[], overflow=false) %}
{% for panel in states.alarm_control_panel %}
  {% set dev = device_id(panel.entity_id) %}
  {% if dev and p.panels | length < 64 %}
    {% set p.panels = p.panels + [dev] %}
    {% set p.rows = p.rows + [{'device':dev,'name':device_attr(dev,'name_by_user') or device_attr(dev,'name'),
       'entity':panel.entity_id,'class':none,'unit':none,'state':none,'restored':panel.attributes.get('restored',false),
       'period':'unspecified','action':none,'temperature':none}] %}
  {% elif dev %}{% set p.overflow = true %}{% endif %}
{% endfor %}
{% for s in states.binary_sensor if s.attributes.get('device_class') in ['door','window','opening','problem','tamper'] %}
  {% set child = device_id(s.entity_id) %}
  {% if child %}
    {% set via = device_attr(child,'via_device_id') %}
    {% set root = child if child in p.panels else via %}
    {% set cls = s.attributes.get('device_class') %}
    {% if root and (p.panels | select('eq', root) | list | length) == 1 and not (child != root and cls in ['problem','tamper']) %}
      {% if p.rows | length < 384 %}
        {% set p.rows = p.rows + [{'device':root,'name':device_attr(root,'name_by_user') or device_attr(root,'name'),
          'entity':s.entity_id,'class':cls,'unit':none,'state':none,'restored':s.attributes.get('restored',false),
          'period':'unspecified','action':child,'temperature':none}] %}
      {% else %}{% set p.overflow = true %}{% endif %}
    {% endif %}
  {% endif %}
{% endfor %}
{{ {'overflow':p.overflow,'rows':p.rows} | to_json }}"""
from roborock_scene import TEMPLATE as ROBOROCK_PAGE_TEMPLATE, templates as roborock_page_templates, readings as roborock_page_readings
def _reading_template(kind):
    roles=_DEVICE_FIELDS[kind].values()
    classes=sorted({cls for cls,_ in roles})
    units=sorted({unit for _,allowed in roles for unit in allowed})
    fallback="not s.attributes.get('device_class') and s.attributes.get('unit_of_measurement') in "+repr(units)
    if kind=='weather':
        fallback+=" and (s.attributes.get('unit_of_measurement') != '%' or 'humid' in s.entity_id or 'humid' in (s.attributes.get('friendly_name') or '')|lower or 'rh' in s.entity_id.split('_'))"
    return (_SENSOR_TEMPLATE.replace("s.attributes.get('device_class') in classes",
        "(s.attributes.get('device_class') in classes or ("+fallback+"))")
        .replace('DEVICE_CLASSES',repr(classes))
        .replace("{% set period = 'unspecified' %}","{% set period = 'other_reset' if s.attributes.get('last_reset') is not none else 'unspecified' %}")
        .replace("'action':none", "'label':(s.attributes.get('friendly_name') or '')[:120],'state_class':s.attributes.get('state_class'),'action':none"))


DEVICE_TEMPLATES = {
    'roborock':ROBOROCK_PAGE_TEMPLATE,

    'weather': _reading_template('weather'),
    'power': _reading_template('power'),
    'comfort': _CLIMATE_TEMPLATE,
    'homewatch': _HOME_WATCH_TEMPLATE,
    **{kind:_LAUNDRY_TEMPLATE.replace('APPLIANCE',pattern) for kind,pattern in _LAUNDRY_PATTERN.items()},
}
_DEVICE_ID = re.compile(r'[0-9a-f]{32}')
_CLIMATE_ID = re.compile(r'climate\.[a-z0-9_]{1,100}')
_DEVICE_ROW_KEYS = {'device','name','entity','class','unit','state','restored','period','action','temperature'}


def _bounded_float(value):
    if isinstance(value,bool):
        return None
    try:
        reading=float(value)
        return reading if math.isfinite(reading) else None
    except (TypeError,ValueError,OverflowError):
        return None


def _words(text):
    return re.sub('[^a-z0-9]+','_',text.casefold()).strip('_') if isinstance(text,str) else ''


def _has(text, pattern):
    return re.search(r'(?:^|_)(?:'+pattern+r')(?:_|$)',text) is not None


def _role_names(row):
    device=_words(row['name'])
    names=[_words(row['entity'].partition('.')[2]),_words(row.get('label'))]
    return [name.removeprefix(device+'_') if device else name for name in names if name]


def _period_evidence(row,names):
    if row['period'] not in ('unspecified','midnight_today'):return False
    daily=r'today|todays|today_s|daily|local_day|day_to_date|since_midnight'
    if any(_has(n,r'last|previous|yesterday|hourly|hour|hours|minute|minutes|24h|24hr|weekly|monthly|yearly|week|month|year|lifetime|all_time|rolling|rate|intensity|duration|forecast|predicted|average|avg|maximum|minimum|peak|historic|historical') for n in names):
        return False
    if row['period']=='midnight_today':return True
    # Some stations report a named calendar-day observation with no last_reset.
    return any(_has(n,daily) for n in names) and (
        _has(_words(row.get('label')),daily) or row.get('state_class') in ('measurement','total','total_increasing'))


def _rank_sensor(kind,key,row):
    if row['restored'] is not False or not row['entity'].startswith('sensor.'):return 0
    expected,units=_DEVICE_FIELDS[kind][key]
    cls,unit=row['class'],row['unit']
    value=_bounded_float(row['state'])
    if unit not in units or value is None or cls not in (expected,None,''):return 0
    state_class=row.get('state_class')
    if state_class not in (None,'','measurement','total','total_increasing'):return 0
    if key not in ('weather_rain','energy') and state_class in ('total','total_increasing'):return 0
    names=_role_names(row)
    def has(pattern):return any(_has(n,pattern) for n in names)
    if has(r'forecast|predicted|estimate|estimated|target|setpoint|yesterday|lifetime|all_time|rolling|historical|diagnostic|calibration|offset'):return 0
    if key in ('weather_rain','energy') and not _period_evidence(row,names):return 0
    if kind=='weather':
        if has(r'indoor|inside|internal|soil|water|battery|cpu|board|pool|wet_?bulb|globe|dew_?point|feels?_like|real_?feel|heat_index|wind_?chill|apparent|humidex|frost_?point|delta_t|high|low|min|max|peak|maximum|minimum|gusts?|lull|avg|average|mean|nearcast|corrected|final|derived|direction|bearing|speed_of_sound'):return 0
        if key=='outside':
            if not (-90<=value<=65 if unit=='°C' else -130<=value<=150):return 0
            known=has(r'(?:air|outdoor|outside|ambient)_temp(?:erature)?|temp(?:erature)?_(?:air|outdoor|outside|ambient)')
            simple=has(r'temperature|temp')
        elif key=='weather_humidity':
            if not 0<=value<=100:return 0
            known=has(r'relative_humidity|(?:outdoor|outside)_humidity')
            simple=has(r'humidity|rh')
        elif key=='weather_wind':
            if not 0<=value<=500:return 0
            known=has(r'wind_speed|wind_velocity|sustained_wind')
            simple=has('wind')
        else:
            if not 0<=value<=(2000 if unit=='mm' else 80):return 0
            known=simple=has(r'rain|rainfall|precip|precipitation')
        if not cls and not (known or simple):return 0
        return 3 if known else 2 if simple else 1
    if key=='demand':
        if abs(value)>(1_000_000 if unit=='W' else 1_000):return 0
    elif value<0:return 0
    if has(r'circuits?|channels?|branch|breakers?|outlet|plug|socket|relay|loads?_\d+|ct_?\d+|phase_?[abc123]?|leg_?[abc123]?|l[123]|line_?[123]|solar|pv|export(?:ed)?|production|produced|generation|generator|battery|feed_?through|reactive|apparent|factor|peak|maximum|max|minimum|min|average|avg|cost|price|return(?:ed)?|import(?:ed)?|net|grid|aux|sub_?panel'):return 0
    # Never infer a main meter from a device name shared by all of its circuits.
    role={'demand':r'power|demand|watts|wattage|power_usage|power_consumption|consumption|usage',
          'energy':r'energy|energy_consumption|consumption|energy_usage|usage|kwh|wh',
          'current':r'current|amps|amperage|electric_current|measured_current'}[key]
    if not cls and not has(role):return 0
    if key=='demand' and has('energy|amperage|amps'):return 0
    if key=='current' and has('energy|power|demand'):return 0
    if key=='energy' and has('amperage|amps|power'):return 0
    aggregate=r'main(?:s|_panel|_meter|_feed)?|whole_(?:home|house|panel|building)|panel_total|total_panel|total|aggregate|panel|site|home|house|service_entrance'
    modifier=r'active|real|instantaneous|instant|live|now|measured|daily|today|todays|today_s|local_day|day_to_date|since_midnight|draw|electric|electrical|consumed|consumption'
    def clean(name):
        return re.sub(r'(?:^|_)(?:'+modifier+r')(?=_|$)','',name).strip('_')
    for name in names:
        name=clean(name)
        if re.fullmatch(r'(?:(?:'+aggregate+r')_)+(?:'+role+r')|(?:'+role+r')_(?:'+aggregate+r')',name):
            return 3
    if any(re.fullmatch(role,clean(n)) for n in names) and _has(_words(row['name']),r'main|mains|panel|meter|whole_house|whole_home'):
        return 2
    return 1


_LAUNDRY_ACTIVE={'running':'Running','washing':'Washing','rinsing':'Rinsing','spinning':'Spinning',
                 'drying':'Drying','cooling':'Cooling down'}
_LAUNDRY_IDLE={'idle':'Idle','off':'Off','paused':'Paused','standby':'Standby'}
_LAUNDRY_DONE={'complete','completed','finished'}


def laundry_value(kind, role, entity, attrs, state):
    unit=attrs.get('unit_of_measurement')
    cls=attrs.get('device_class')
    if role=='status':
        if cls!='enum' or not isinstance(state,str):
            return None
        state=state.casefold()
        opposite=('washing','rinsing','spinning') if kind=='dryer' else ('drying','cooling')
        return state if state not in opposite and state in (_LAUNDRY_ACTIVE.keys() | _LAUNDRY_IDLE.keys() | _LAUNDRY_DONE) else None
    value=_bounded_float(state)
    if value is None or value<0:
        return None
    if role=='progress':
        return value if unit=='%' and value<=100 and re.search(r'(?:^|_)(?:cycle_)?progress$',entity) else None
    if role=='power' and cls=='power' and unit in ('W','kW'):
        watts=value*1000 if unit=='kW' else value
        return watts if watts<=50000 else None
    return None


class LaundryReadings:
    def __init__(self):
        self.previous={}
        self.signature=None

    def read(self,settings,token,clock,now):
        mapping=settings['mapping']
        signature=(settings['ha_url'],token,tuple((k,v) for k,v in mapping.items() if k.startswith(('washer_','dryer_'))))
        if signature!=self.signature:
            self.previous.clear()
            self.signature=signature
        cards=[]
        for kind in ('washer','dryer'):
            readings={}
            for role in ('status','progress','power'):
                entity=mapping.get(kind+'_'+role,'')
                if not entity:
                    continue
                row=entity_state(settings,token,entity)
                try:
                    if not isinstance(row,dict) or row.get('entity_id')!=entity:
                        continue
                    attrs=row['attributes']
                    if not isinstance(attrs,dict) or attrs.get('restored') is True:
                        continue
                    reported=datetime.fromisoformat(row['last_reported'] if 'last_reported' in row else row['last_updated'])
                    if reported.tzinfo is None or not 0<=(now-reported).total_seconds()<=120:
                        continue
                    value=laundry_value(kind,role,entity,attrs,row['state'])
                    if value is None:
                        continue
                    if role=='status':
                        changed=datetime.fromisoformat(row['last_changed'])
                        if changed.tzinfo is None or changed>reported:
                            continue
                        readings['changed']=changed
                    readings[role]=value
                except (ValueError,KeyError,TypeError):
                    continue
            state=readings.get('status')
            changed=readings.get('changed')
            prior=self.previous.pop(kind,None)
            title=_LAUNDRY_ACTIVE.get(state) or _LAUNDRY_IDLE.get(state)
            if state in _LAUNDRY_DONE:
                if (prior and 0<=clock-prior[2]<=80 and 0<=(now-changed).total_seconds()<=120 and
                        ((prior[0] in _LAUNDRY_ACTIVE and changed>prior[1]) or (prior[0]=='seen_done' and changed==prior[1]))):
                    title='Cycle complete'
                    self.previous[kind]=('seen_done',changed,clock)
            elif title:
                self.previous[kind]=(state,changed,clock)
            details=[]
            if state in _LAUNDRY_ACTIVE and 'progress' in readings:
                details.append(f"{readings['progress']:g}% complete")
            if 'power' in readings:
                power=f"{readings['power']:g} W"
                if title:
                    details.append(power)
                else:
                    title=power
            if title:
                cards.append({'label':kind.title(),'value':title,'status':' · '.join(details),'source':'Home Assistant','layout':'laundry'})
        return cards


def _matches_device_role(kind, key, row):
    entity=row['entity']
    leaf=entity.partition('.')[2]
    if row['restored'] is not False:
        return False
    if kind=='homewatch':
        return entity.startswith('alarm_control_panel.')
    if kind in _LAUNDRY_PATTERN:
        return bool(re.search(r'(?:^|_)'+_LAUNDRY_PATTERN[kind]+r'(?:_|$)',leaf)) and laundry_value(
            kind,key.split('_',1)[1],entity,{'device_class':row['class'],'unit_of_measurement':row['unit']},row['state']) is not None
    if kind=='comfort':
        if not _CLIMATE_ID.fullmatch(entity) or row['state'] not in _HVAC_MODES:
            return False
        if key=='comfort_action':
            return isinstance(row['action'],str) and row['action'] in _HVAC_ACTIONS
        value=_bounded_float(row['temperature'])
        return row['unit'] in ('°C','°F') and value is not None and -100 <= value <= 160
    return _rank_sensor(kind,key,row)>=2


_CONTACT_CLASSES={'door','window','opening'}
_PROBLEM_CLASSES={'problem','tamper'}


def related_alarm_sensors(root, rows):
    """A duplicate per physical device/role is ambiguous and never suggested."""
    candidates={}
    for row in rows:
        identity,cls=row['action'],row['class']
        if (not row['entity'].startswith('binary_sensor.') or row['restored'] is not False or
                not isinstance(identity,str) or not _DEVICE_ID.fullmatch(identity) or not isinstance(cls,str)):
            continue
        if cls in _CONTACT_CLASSES:
            role='contact'
        elif cls in _PROBLEM_CLASSES and identity==root:
            role='fault'
        else:
            continue
        candidates.setdefault((identity,role),[]).append(row['entity'])
    contacts=sorted(values[0] for (_,role),values in candidates.items() if role=='contact' and len(values)==1)
    faults=[values[0] for (_,role),values in candidates.items() if role=='fault' and len(values)==1]
    return [{'role':'contact','entity':e} for e in contacts[:12]]+(
        [{'role':'fault','entity':faults[0]}] if len(faults)==1 else [])


def device_templates(settings, token, kind, *, transport=None):
    if kind=='roborock':
        return roborock_page_templates(settings,token,transport or upstream)
    empty={'devices':[]}
    def failure(reason,status='unavailable'):
        return {'status':status,'reason':reason,**empty}
    if not settings['useHomeAssistant'] or not settings['ha_url'] or not token:
        return {'status':'not_connected',**empty}
    try:
        payload=json.dumps({'template':DEVICE_TEMPLATES[kind]}).encode()
        with (transport or upstream)(settings['ha_url']+'/api/template',token,payload) as response:
            data=response.read(200001)
        if len(data)>200000:
            return failure('too-large')
        contents=json.loads(data)
        if isinstance(contents,dict) and contents.get('overflow') is True:return failure('too-large')
        if (not isinstance(contents,dict) or set(contents)!={'overflow','rows'}
                or contents['overflow'] is not False or not isinstance(contents['rows'],list)
                or len(contents['rows'])>384):
            raise ValueError('Invalid or incomplete device discovery')
    except (OSError,ValueError,HTTPException,RecursionError) as error:
        reason=ha_failure(error)
        return failure(reason,'not_permitted' if reason in ('unauthorized','forbidden') else 'unavailable')
    groups={}
    allowed=[_DEVICE_ROW_KEYS]
    if kind in ('weather','power'):allowed.append(_DEVICE_ROW_KEYS|{'label','state_class'})
    owners={}
    for row in contents['rows']:
        if not isinstance(row,dict) or set(row) not in allowed:
            # Suppressing one row and matching another could hide ambiguity.
            return failure('invalid-row')
        device,entity=row['device'],row['entity']
        if (not isinstance(device,str) or not _DEVICE_ID.fullmatch(device) or not isinstance(entity,str)
                or not ENTITY_ID.fullmatch(entity) or row['restored'] not in (None,True,False)):
            return failure('invalid-row')
        if kind in ('weather','power'):
            if entity in owners or any(row.get(k) is not None and not isinstance(row[k],str) for k in ('class','unit','label','state_class','period')):
                return failure('invalid-row')
            owners[entity]=device
        name=row['name']
        name=(''.join(c for c in name[:100] if c.isprintable()).strip()[:55]
              if isinstance(name,str) else '') or 'Home Assistant device'
        group=groups.setdefault(device,{'name':name,'rows':{}})
        if entity in group['rows']:
            return failure('invalid-row')
        group['rows'][entity]=row
    devices=[]
    for device,group in groups.items():
        found={}
        options={}
        for key in _DEVICE_FIELDS[kind]:
            if kind in ('weather','power'):
                ranks={e:_rank_sensor(kind,key,row) for e,row in group['rows'].items()}
                best=max(ranks.values(),default=0)
                candidates=sorted(e for e,rank in ranks.items() if rank and rank==best)
                eligible=sorted((e for e,rank in ranks.items() if rank),key=lambda e:(-ranks[e],e))
                automatic=len(candidates)==1 and best>=2
            else:
                candidates=[row['entity'] for row in group['rows'].values() if _matches_device_role(kind,key,row)]
                automatic=len(candidates)==1
                eligible=sorted(candidates) if kind in ('comfort','washer','dryer') else []
            if eligible:
                options[key]=[{'entity':e,'unit':group['rows'][e]['unit'] if key!='comfort_action' and not key.endswith('_status') else None} for e in eligible]
            found[key]=dict(status=('matched' if automatic else 'ambiguous' if candidates else 'missing'),
                            entity=candidates[0] if automatic else None)
        item={'id':device,'name':group['name'],'matches':found}
        if options:item['options']=options
        if kind=='homewatch':
            if found['alarm_state']['status']!='matched':
                if not any(e.startswith('alarm_control_panel.') for e in group['rows']):
                    continue
                item['related']=[]
            else:
                item['related']=related_alarm_sensors(device,group['rows'].values())
        devices.append(item)
    return {'status':'ready','devices':sorted(devices,key=lambda d:(d['name'].casefold(),d['id']))}


def device_draft_templates(origin, token, kind):
    settings={'useHomeAssistant':True,'ha_url':origin}
    if kind=='roborock':
        return roborock_page_templates(settings,token,_draft_template_transport)
    return device_templates(settings,token,kind,transport=_draft_template_transport)


def custom_cards(settings, token, *, event_stamps=None):
    enabled={row['id'] for row in settings['scenes'] if row['enabled']}
    rows=[row for row in settings['customCards'] if row['enabled'] and row['scene'] in enabled]
    entities=set(row['entity'] for row in rows)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=dict(zip(entities,pool.map(lambda entity:entity_state(settings,token,entity),entities)))
    if event_stamps is not None:
        from fast_events import timestamp
        for card in rows:
            row=results.get(card['entity'])
            if card.get('powerCircuit') and isinstance(row,dict):
                stamp=timestamp(row.get('last_reported') or row.get('last_updated'))
                if stamp is not None:event_stamps['card:'+card['id']]=stamp
    return {row['id']:render_card(row,results.get(row['entity'])) for row in rows}


def metrics(settings, token, *, event_rows=None, selected=None):
    base = settings['ha_url']
    if not settings['useHomeAssistant'] or not base or not token:
        return {}
    cards = {}
    enabled={row['id'] for row in settings['scenes'] if row['enabled']}
    for key, name in settings['mapping'].items():
        if selected is not None and key not in selected:continue
        if METRICS[key][0] in ('laundry','homewatch','roborock') or not name or (METRICS[key][0] not in enabled and not ('now' in enabled and key in ('outside',))):
            continue
        try:
            row = event_rows.get(name) if event_rows is not None else json.loads(bounded(base+'/api/states/'+quote(name, safe='.'), 16384, token))
            if not isinstance(row,dict) or row.get('attributes',{}).get('restored') is True:
                continue
            if key=='demand' and (not name.startswith('sensor.') or row.get('entity_id',name)!=name or
                    row.get('attributes',{}).get('device_class') not in (None,'power')):
                continue
            state = row['state']
            is_climate = key in ('indoor','comfort_action') and bool(_CLIMATE_ID.fullmatch(name))
            if is_climate and state not in _HVAC_MODES:
                continue
            if is_climate and key == 'comfort_action':
                state = row.get('attributes',{}).get('hvac_action')
            raw = None if key == 'comfort_action' else _bounded_float(
                row.get('attributes',{}).get('current_temperature') if is_climate else state)
            if key != 'comfort_action' and raw is None:
                continue
            unit = row.get('attributes',{}).get('unit_of_measurement') or ''
            stamp = datetime.fromisoformat(row['last_reported'] if 'last_reported' in row else row['last_updated'])
            if not 0 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= 900:
                continue
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if is_climate and key=='indoor':
            # HA supplies the same system unit used for current_temperature.
            unit = row.get('attributes',{}).get('temperature_unit')
            if not -100 <= raw <= 160:
                continue
        if key in WEATHER_METRICS:
            label,units,low,high=WEATHER_METRICS[key]
            pressure_ok=key!='weather_pressure' or ((700<=raw<=1100 if unit in ('hPa','mbar') else 70000<=raw<=110000 if unit=='Pa' else 20<=raw<=33 if unit=='inHg' else False))
            if unit in units and low<=raw<=high and pressure_ok:
                cards.setdefault('weather_readings',{})[key]={'label':label,'value':raw,'unit':unit,'source':'Home Assistant sensor','at':stamp.isoformat()}
            continue
        if key == 'comfort_action':
            if is_climate:
                mode=row['state'].replace('_',' / ').title()
                cards.setdefault('comfort',[]).append(['System mode',mode,'Home Assistant'])
            if isinstance(state,str) and state in _HVAC_ACTIONS:
                cards.setdefault('comfort',[]).append(['HVAC action',_HVAC_ACTIONS[state],'Home Assistant'])
            continue
        accepted_units = {
            'outside': ('°F','°C'), 'indoor': ('°F','°C'),
            'demand': ('W','kW'), 'energy': ('Wh','kWh'), 'current': ('A','mA'),
            **{k:('°F','°C') for k in ('comfort_outdoor','comfort_secondary','comfort_dew','comfort_outdoor_dew','comfort_cool','comfort_heat')},
            'comfort_rh': ('%',), 'comfort_outdoor_rh': ('%',), 'comfort_co2': ('ppm',),
            'runtime': ('s','min','h'), 'charge': ('%',),
        }
        if unit not in accepted_units.get(key, ()):
            continue
        if key == 'current':
            raw = raw / 1000 if unit == 'mA' else raw
            unit = 'A'
        if (key in ('current','runtime') and raw < 0) or (key in ('charge','comfort_rh','comfort_outdoor_rh') and not 0 <= raw <= 100) or (key == 'comfort_co2' and not 0 < raw <= 100000):
            continue
        if key=='outside':
            if unit in ('°F','°C'):
                cards['outside_reading']={'value':raw,'unit':unit,'source':'Home Assistant outside sensor',
                                          'at':stamp.isoformat()}
            continue
        if key in ('demand','current'):
            cards.setdefault('_instant_at',{})[key]=stamp.timestamp()
        if key=='demand':
            cards['_demand_time']=stamp.timestamp()
        scene, label = METRICS[key]
        entry = [label, f'{raw:g} {unit}'.strip(), 'Home Assistant']
        if key in ('indoor','comfort_outdoor','comfort_secondary','comfort_rh','comfort_outdoor_rh'):
            cards.setdefault(scene, []).append([*entry, {'value':raw,'unit':unit,'at':stamp.isoformat()}])
        else:
            cards.setdefault(scene, []).append(entry)
        if 'now' in enabled and scene in enabled and key in ('indoor','demand'):
            cards.setdefault('now', []).append(entry)
    return cards


def property_line(event, field):
    return re.search(rf'^{field}((?:;[^:\r\n]+)*):([^\r\n]*)',event,re.MULTILINE)


def decode_date(match):
    if not match:
        return None
    options, value=match.groups()
    if len(value)==8:
        return datetime.strptime(value,'%Y%m%d'),True
    if value.endswith('Z'):
        return datetime.strptime(value,'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).astimezone(),False
    local=datetime.strptime(value,'%Y%m%dT%H%M%S')
    if zone:=re.search(r';TZID=([^;]+)',options):
        local=local.replace(tzinfo=ZoneInfo(zone[1])).astimezone()
    return local,False


def ical_text(value,limit):
    return text(re.sub(r'\\[nN]', ' ', value).replace(r'\,',',').replace(r'\;',';')[:limit],limit)


def work_item(event, start, all_day, title, masked):
    marker=re.match(r'^(Vacation|Holiday|PTO|Paid Time Off|Time Off)(?:$|\s*[:–—-])',title,re.IGNORECASE)
    finish=decode_date(property_line(event,'DTEND'))
    last=finish[0] if finish and finish[1]==all_day else None
    if last and last.replace(tzinfo=None)<=start.replace(tzinfo=None):
        last=None
    day=start.date().isoformat()
    through=(last-timedelta(days=1) if all_day and last else last or start).date().isoformat()
    result={'date':day,'through':through,'title':title,'allDay':all_day,'timeOff':bool(marker),
            'start':None if all_day else start.strftime('%H:%M'),
            'finish':last.strftime('%H:%M') if last and not all_day else None}
    if all_day or masked or marker:
        return result
    if location:=property_line(event,'LOCATION'):
        result['location']=ical_text(location[2],80)
    if description:=property_line(event,'DESCRIPTION'):
        stops=[]
        for line in re.split(r'\\[nN]',description[2]):
            if home:=re.fullmatch(r'Expected home:\s*(?:(\+1) )?([01]\d|2[0-3]):([0-5]\d)',line,re.I):
                result['home']=home[2]+':'+home[3]+(' · next day' if home[1] else '')
            elif stop:=re.fullmatch(r'Stop:\s*([^|]+?)(?:\s*\|\s*Travel:\s*(\d{1,3}) min)?',line,re.I):
                if len(stops)<6 and (stop[2] is None or int(stop[2])<=480):
                    stops.append({'label':ical_text(stop[1],60),'minutes':int(stop[2]) if stop[2] else None})
            elif detail:=re.fullmatch(r'Detail:\s*(.+)',line,re.I):
                result.setdefault('details',[])
                if len(result['details'])<4:
                    result['details'].append(ical_text(detail[1],70))
        if stops:
            result['stops']=stops
    return result


def finite_family_month(unfolded, now):
    """Only use the built-in parser when the feed is fully understood."""
    if re.search(r'^(?:RDATE|EXDATE|RECURRENCE-ID|RRULE|EXRULE|DURATION|VTIMEZONE)[:;]',unfolded,re.I|re.M):
        return None
    rows=[]
    for event in re.findall(r'^BEGIN:VEVENT\r?$([\s\S]*?)^END:VEVENT\r?$',unfolded,re.MULTILINE):
        if re.search(r'^STATUS:CANCELLED\s*$',event,re.M):
            continue
        first=decode_date(property_line(event,'DTSTART'))
        last=decode_date(property_line(event,'DTEND'))
        if not first or (last and last[1]!=first[1]):
            return None
        raw=property_line(event,'SUMMARY')
        masked=re.search(r'^CLASS:(?:PRIVATE|CONFIDENTIAL)\s*$',event,re.M)
        title='Private event' if masked else ical_text(raw[2],70) if raw else 'Family event'
        start,end=(first[0].date(),last[0].date() if last else None) if first[1] else (first[0],last[0] if last else None)
        rows.append((start,end,title))
    return project(now,rows)


def calendar(url, *, work=False, month=False):
    """Finite one-off calendar events. Only structured Work fields leave the server."""
    if not url:
        return None
    try:
        body=bounded(url,256000).decode('utf-8')
    except (OSError,ValueError):
        return None
    if 'BEGIN:VCALENDAR' not in body or 'END:VCALENDAR' not in body:
        return None
    unfolded=re.sub(r'\r?\n[ \t]','',body)
    now=datetime.now().astimezone()
    today=now.date()
    monday=today-timedelta(days=today.weekday())
    events=[]
    for event in re.findall(r'^BEGIN:VEVENT\r?$([\s\S]*?)^END:VEVENT\r?$',unfolded,re.MULTILINE):
        if re.search(r'^(?:RDATE|RECURRENCE-ID|RRULE|EXRULE)[:;]|^STATUS:CANCELLED\s*$',event,re.MULTILINE):
            continue
        first=property_line(event,'DTSTART')
        summary=property_line(event,'SUMMARY')
        if not first or not summary:
            continue
        masked=bool(re.search(r'^CLASS:(?:PRIVATE|CONFIDENTIAL)\s*$',event,re.M))
        try:
            start,all_day=decode_date(first)
            title='Private event' if masked else ical_text(summary[2],70)
            if not title:
                continue
            event_data=work_item(event,start,all_day,title,masked) if work else (
                start.date().isoformat(),'All day' if all_day else start.strftime('%H:%M'),title)
        except (ValueError,KeyError):
            continue
        if work:
            if event_data['through']>=monday.isoformat() and (start.date()-monday).days<14:
                events.append(event_data)
        elif 0<=(start.date()-monday).days<14:
            events.append(event_data)
    if work:
        return sorted(events,key=lambda item:(item['date'],item['start'] or '',item['title']))[:80]
    week=[list(item) for item in sorted(set(events))[:80]]
    if not month:
        return week
    try:
        try:
            month_view=expanded_month(body,now)
        except ImportError:
            month_view=finite_family_month(unfolded,now)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError):
        month_view=None
    return {'events':week,'month':month_view}


class CachedSources:
    refresh_seconds=45

    def __init__(self):
        self.lock = Lock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='private-source')
        self.active = None
        self.revision = None
        self.started = 0
        self.cards = {}

    def read(self, document):
        revision = document['revision']
        with self.lock:
            if self.active and self.active.done():
                try:
                    source_revision, cards = self.active.result()
                    self.revision, self.cards = source_revision, cards
                except Exception:
                    self.revision, self.cards = None, {}
                self.active = None
            if not self.active and (self.revision != revision or monotonic() - self.started >= self.refresh_seconds):
                self.started = monotonic()
                self.active = self.executor.submit(self.refresh, document)
            return self.cards if self.revision == revision and monotonic()-self.started <= self.refresh_seconds+20 else {}

    def ready(self, document):
        with self.lock:
            return self.revision==document['revision'] and monotonic()-self.started<=self.refresh_seconds+20

    @staticmethod
    def refresh(document):
        settings, secrets = document['settings'], document['secrets']
        cards = metrics(settings, secrets['ha_token'])
        cards['custom_cards']=custom_cards(settings,secrets['ha_token'],event_stamps=cards.setdefault('_instant_at',{}))
        if settings['flags']['allowPrivate'] and not settings['flags']['guestMode']:
            enabled = {row['id'] for row in settings['scenes'] if row['enabled']}
            for scene, key in (('calendar','family_ical'),('work','work_ical')):
                if scene in enabled and secrets[key]:
                    cards[scene] = calendar(secrets[key],work=scene=='work',month=scene=='calendar' and settings['familyLayout']=='month')
        return document['revision'], cards


def demand_history(document, end):
    settings=document['settings']
    origin=settings['ha_url']
    token=document['secrets']['ha_token']
    entity=settings['mapping']['demand']
    flags=settings['flags']
    if (not flags['allowPrivate'] or flags['guestMode'] or not settings['useHomeAssistant']
            or not any(r['enabled'] and r['id']=='power' for r in settings['scenes'])
            or not isinstance(token,str) or not token or not origin
            or not re.fullmatch(r'sensor[.][a-z0-9_]{1,100}',entity)):
        return None
    start=end-timedelta(hours=12)
    try:
        if ha_origin(origin)!=origin:
            return None
        query=urlencode({'filter_entity_id':entity,'end_time':end.isoformat(),
                         'skip_initial_state':'1','significant_changes_only':'0'})
        url=origin+'/api/history/period/'+quote(start.isoformat(),safe=':')+'?'+query
        request=Request(url,headers={'Authorization':'Bearer '+token,'Accept-Encoding':'identity'})
        limit=4*1024*1024
        response=(_private_http_request(url,dict(request.header_items()),None) if urlsplit(url).scheme=='http'
                  else build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=3))
        with response as reply:
            body=reply.read(limit+1)
        if len(body)>limit:return None
        groups=json.loads(body)
        if not isinstance(groups,list) or len(groups)!=1 or not isinstance(groups[0],list) or len(groups[0])>20000:
            return None
        segments=[]
        last=None
        for row in groups[0]:
            if not isinstance(row,dict) or row.get('entity_id')!=entity:return None
            stamp=datetime.fromisoformat(row.get('last_updated') or row['last_changed'])
            if stamp<start or stamp>end:continue
            attrs=row.get('attributes') or {}
            unit=attrs.get('unit_of_measurement')
            value=_bounded_float(row.get('state'))
            if (value is None or attrs.get('restored') or unit not in ('W','kW')
                    or attrs.get('device_class') not in (None,'power')):
                last=None
                continue
            if last and stamp<last:return None
            if not last or stamp-last>timedelta(minutes=30):
                segments.append([])
            ms=int(stamp.timestamp()*1000)
            points=segments[-1]
            # Keep a real observation per five-minute interval, never fill a gap.
            if points and points[-1][0]//300000==ms//300000:points.pop()
            points.append([ms,value/1000 if unit=='W' else value])
            last=stamp
        if not any(len(segment)>1 for segment in segments):return None
        if sum(map(len,segments))>576:return None
        return {'end':int(end.timestamp()*1000),'segments':segments}
    except HTTPError as error:
        error.close()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError):
        pass
    return None


class PowerHistory(CachedSources):
    refresh_seconds=300

    @staticmethod
    def refresh(document):
        return document['revision'],demand_history(document,datetime.now(timezone.utc))


class AddonSources(CachedSources):
    # Separate cache: anonymous or demo requests never trigger add-on entity reads or share their results.
    @staticmethod
    def refresh(document):
        settings,secrets=document['settings'],document['secrets']
        return document['revision'],{'custom_cards':custom_cards(settings,secrets['ha_token'])}


class LaundrySources(CachedSources):
    """Dedicated private cache; Guest and general dashboard refresh share no cycle history."""

    def __init__(self):
        super().__init__()
        self.laundry=LaundryReadings()

    def refresh(self, document):
        settings,secrets=document['settings'],document['secrets']
        return document['revision'],{'laundry':self.laundry.read(
            settings,secrets['ha_token'],monotonic(),datetime.now(timezone.utc))}


_ALARM_STATES={'disarmed':'Disarmed','armed_home':'Armed · Home','armed_away':'Armed · Away',
               'armed_night':'Armed · Night','armed_vacation':'Armed · Vacation',
               'armed_custom_bypass':'Armed · Custom bypass','pending':'Pending',
               'arming':'Arming','disarming':'Disarming','triggered':'Alarm triggered'}


def alarm_reading(settings,token,now):
    entity=settings['mapping'].get('alarm_state','')
    title='Unavailable'
    if entity.startswith('alarm_control_panel.'):
        row=entity_state(settings,token,entity)
        try:
            attrs=row['attributes']
            stamp=datetime.fromisoformat(row['last_reported'] if 'last_reported' in row else row['last_updated'])
            if (row.get('entity_id')==entity and attrs.get('restored') is not True and stamp.tzinfo is not None and
                    0<=(now-stamp).total_seconds()<=900):
                title=_ALARM_STATES.get(row['state'],'Unavailable')
        except (KeyError,TypeError,ValueError,AttributeError):
            pass
    return {'label':'Security system','value':title,'source':'Home Assistant','layout':'homewatch'}


def _alarm_binary(settings,token,now,entity,classes):
    row=entity_state(settings,token,entity)
    try:
        attrs=row['attributes']
        stamp=datetime.fromisoformat(row['last_reported'] if 'last_reported' in row else row['last_updated'])
        if (row.get('entity_id')==entity and attrs.get('restored') is not True and attrs.get('device_class') in classes
                and stamp.tzinfo is not None and 0<=(now-stamp).total_seconds()<=900):
            value=row['state']
            return value if value in ('on','off') else None
    except (KeyError,TypeError,ValueError,AttributeError):
        pass
    return None


def home_watch_cards(settings,token,now):
    cards=[alarm_reading(settings,token,now)]
    mapping=settings['mapping']
    def card(label,value,caption=''):
        return {'label':label,'value':value,'status':caption,'source':'Home Assistant','layout':'homewatch-detail'}
    contacts=[entity for key,entity in mapping.items() if key.startswith('alarm_contact_') and entity]
    fault=mapping.get('alarm_fault')
    # Never fetch unmapped entities, or pass IDs, raw attributes, or timestamps to the TV.
    tasks=[(e,_CONTACT_CLASSES) for e in contacts]+([(fault,_PROBLEM_CLASSES)] if fault else [])
    if tasks:
        def inspect(task):
            return _alarm_binary(settings,token,now,*task)
        with ThreadPoolExecutor(max_workers=4) as pool:
            states=list(pool.map(inspect,tasks))
        if contacts:
            current=states[:len(contacts)]
            opened=current.count('on');closed=current.count('off');missing=current.count(None)
            caption=f'{closed} closed · {opened} open'+(f' · {missing} unavailable' if missing else '')
            cards.append(card('Door & window contacts',f'{opened} open' if opened else 'Unavailable' if missing else 'All mapped contacts closed',caption))
        if fault:
            cards.append(card('Panel trouble',{'on':'Trouble reported','off':'No trouble reported',None:'Unavailable'}[states[-1]]))
    return cards


class HomeWatchSources(CachedSources):
    @staticmethod
    def refresh(document):
        settings,secrets=document['settings'],document['secrets']
        return document['revision'],{'homewatch':home_watch_cards(settings,secrets['ha_token'],datetime.now(timezone.utc))}


class RoborockSources(CachedSources):
    """Roborock details are retrieved only for an approved private scene."""
    @staticmethod
    def refresh(document):
        settings,secrets=document['settings'],document['secrets']
        return document['revision'],{'roborock':roborock_page_readings(settings,secrets['ha_token'],entity_state)}
