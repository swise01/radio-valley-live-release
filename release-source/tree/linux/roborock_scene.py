"""Private generic Roborock scene; no map, service calls or generic device matching."""
from datetime import datetime, timezone
from collections import Counter
from hashlib import sha256
from urllib.error import HTTPError
import json
import re

# field: title, verified role, domain, device class, conservative default English object-ID suffix
FIELDS={
 'robot_vacuum':('Robot status','robot','vacuum',None,()),
 'robot_battery':('Battery','robot','sensor','battery',()),
 'robot_activity':('Current activity','robot','sensor','enum',('status',)),
 'robot_room':('Last reported room','robot','sensor','enum',('current_room',)),
 'robot_dock_fault':('Dock fault','dock','sensor','enum',('dock_error',)),
 'robot_dock_clean':('Clean water tank','dock','binary_sensor','problem',('clean_box_empty','clean_water_tank')),
 'robot_dock_dirty':('Dirty water tank','dock','binary_sensor','problem',('dirty_box_full','dirty_water_tank')),
 'robot_detergent':('Cleaning solution','dock','binary_sensor','problem',('clean_fluid_empty','cleaning_fluid','detergent_empty')),
 'robot_dock_drying':('Mop drying','dock','binary_sensor','running',('mop_drying','mop_drying_status')),
 'robot_main_brush':('Main brush life','robot','sensor','duration',('main_brush_time_left','main_brush_time_remaining')),
 'robot_filter':('Filter life','robot','sensor','duration',('filter_time_left','filter_time_remaining')),
}
_ENTITY=re.compile(r'[a-z_][a-z0-9_]*[.][a-z0-9_]{1,100}\Z')
_DEVICE=re.compile(r'[a-f0-9]{32}\Z')
_MISSING={'unknown','unavailable','none','null',''}

# Identify robot ↔ dock inside HA via its exact built-in registry identifiers.
# No identifier, cloud key, serial, map, or arbitrary template parameter leaves HA.
# Do not infer a dock via friendly names, room, battery values, or account tie alone.
TEMPLATE="""{% set ids = integration_entities('roborock') | sort %}
{%- set result = namespace(robots=[]) %}
{%- set vacuums = ids | select('match','^vacuum[.]') | list %}
{%- set sensors = ids | select('match','^(sensor|binary_sensor|image)[.]') | list %}
{%- for robot in vacuums if vacuums | length <= 24 and sensors | length <= 384 %}
 {%- set robotdev = device_id(robot) %}
 {%- set rid = namespace(values=[]) %}
 {%- for pair in ((device_attr(robotdev,'identifiers') or []) if robotdev else []) if robotdev and pair[0]=='roborock' %}
  {%- set rid.values=rid.values+[pair[1]] %}
 {%- endfor %}
 {%- if robotdev and rid.values | length == 1 %}
  {%- set r = namespace(members=[]) %}
  {%- for entity in sensors %}
   {%- set dev = device_id(entity) %}
   {%- set d = namespace(role='', matches=0) %}
   {%- if dev and dev == robotdev %}
    {%- set d.role = 'robot' %}
   {%- elif dev %}
    {%- for pair in (device_attr(dev,'identifiers') or []) if pair[0]=='roborock' and pair[1]==rid.values[0]~'_dock' %}
     {%- set d.matches = d.matches+1 %}
    {%- endfor %}
    {%- if d.matches==1 %}{%- set d.role='dock' %}{%- endif %}
   {%- endif %}
   {%- if d.role and r.members | length < 65 %}
    {%- set r.members = r.members+[{'entity':entity,'device':dev,'role':d.role,
            'class':state_attr(entity,'device_class'),'unit':state_attr(entity,'unit_of_measurement'),
            'restored':state_attr(entity,'restored') | default(false,true),
            'available':states(entity) not in ('unavailable','unknown')}] %}
   {%- endif %}
  {%- endfor %}
  {%- set result.robots=result.robots+[{'robot':robot,'device':robotdev,
       'name':state_attr(robot,'friendly_name'),'members':r.members}] %}
 {%- endif %}
{%- endfor -%}
{{ result.robots | to_json }}"""

def _match(key,row):
    _,role,domain,device_class,suffixes=FIELDS[key]
    e=row['entity']
    if row['role']!=role or not e.startswith(domain+'.') or row['restored'] is not False:
        return False
    if device_class!=row['class']:return False
    if key=='robot_battery' and row['unit']!='%':return False
    if device_class=='duration' and row['unit'] not in ('s','min','h','d'):return False
    # Renamed/localized IDs without one clear known role stay for manual mapping.
    return not suffixes or any(e.split('.')[1]==v or e.endswith('_'+v) for v in suffixes)

def templates(settings,token,transport):
    if not settings['useHomeAssistant'] or not settings['ha_url'] or not token:
        return {'status':'not_connected','devices':[]}
    try:
        with transport(settings['ha_url']+'/api/template',token,json.dumps({'template':TEMPLATE}).encode()) as response:
            body=response.read(65537)
        if len(body)>65536:raise ValueError
        rows=json.loads(body)
        if not isinstance(rows,list) or len(rows)>24:raise ValueError
    except HTTPError as e:
        e.close()
        return {'status':'not_permitted' if e.code in (401,403) else 'unavailable','devices':[]}
    except (OSError,ValueError):
        return {'status':'unavailable','devices':[]}
    out=[]
    counts=Counter(row['device'] for row in rows if isinstance(row,dict) and isinstance(row.get('device'),str))
    for robot in rows:
        if not isinstance(robot,dict) or set(robot)!={'robot','device','name','members'}:continue
        e,dev,members=robot['robot'],robot['device'],robot['members']
        if (type(e) is not str or not e.startswith('vacuum.') or not _ENTITY.fullmatch(e)
                or type(dev) is not str or not _DEVICE.fullmatch(dev) or counts[dev]!=1
                or not isinstance(members,list) or len(members)>64):continue
        valid={}; dup=set()
        for row in members:
            if not isinstance(row,dict) or set(row)!={'entity','device','role','class','unit','restored','available'}:continue
            actual,d,r=row['entity'],row['device'],row['role']
            if not isinstance(actual,str) or not _ENTITY.fullmatch(actual) or not isinstance(d,str) or not _DEVICE.fullmatch(d):continue
            if (r=='robot' and d==dev) or (r=='dock' and d!=dev):
                if actual in valid:dup.add(actual)
                valid[actual]=row
        docks={row['device'] for row in valid.values() if row['role']=='dock'}
        options=[row for entity,row in valid.items() if entity not in dup and (row['role']=='robot' or len(docks)==1)]
        matches={'robot_vacuum':{'status':'matched','entity':e}}
        for key in list(FIELDS)[1:]:
            candidates=[row['entity'] for row in options if _match(key,row)]
            matched=len(candidates)==1
            matches[key]={'status':'matched' if matched else 'ambiguous' if candidates else 'missing',
                          'entity':candidates[0] if matched else None}
        name=robot['name']
        pretty=''.join(c for c in name[:120] if c.isprintable()).strip()[:55] if isinstance(name,str) else ''
        # Device fingerprint scopes one UI selection; not a device serial.
        out.append({'id':sha256(dev.encode()).hexdigest()[:32],'name':pretty or 'Roborock vacuum',
                    'matches':matches,'dockAvailable':len(docks)==1,
                    'maps':[{'entity':row['entity']} for row in options if row['role']=='robot'
                            and row['entity'].startswith('image.') and row['restored'] is False and row['available'] is True][:12],
                    'dockFields':[key for key,v in FIELDS.items() if v[1]=='dock']})
    return {'status':'ready','devices':out}

def _reading_for(key,e,row,now):
    title,_,domain,klass,_=FIELDS[key]
    if not isinstance(row,dict) or row.get('entity_id')!=e:return None
    try:
        attrs=row['attributes']; state=row['state']
        stamp=datetime.fromisoformat(row.get('last_reported') or row['last_updated'])
        if stamp.tzinfo is None or not -15<=(now-stamp).total_seconds()<=900:return None
    except (KeyError,ValueError,TypeError,AttributeError):
        return None
    if not isinstance(attrs,dict) or attrs.get('restored') or not isinstance(state,str) or state.casefold() in _MISSING:return None
    if klass and attrs.get('device_class')!=klass:return None
    if domain=='binary_sensor':
        if state not in ('on','off'):return None
        if key=='robot_dock_drying':
            state='Drying' if state=='on' else 'Not drying'
        else:
            state='Needs attention' if state=='on' else 'No issue reported'
    elif key=='robot_battery':
        try:num=float(state)
        except ValueError:return None
        if attrs.get('unit_of_measurement')!='%' or not 0<=num<=100:return None
        state=f'{num:g}%'
    elif domain=='vacuum':
        state={'cleaning':'Cleaning','docked':'At dock','returning':'Returning',
              'paused':'Paused','idle':'Idle','error':'Needs attention'}.get(state)
        if state is None:return None
    elif klass=='duration':
        unit=attrs.get('unit_of_measurement')
        try:num=float(state)
        except ValueError:return None
        if unit not in ('s','min','h','d') or not 0<=num<=31536000:return None
        state=f'{num:g} {unit}'
    elif key!='robot_room':
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,54}',state):return None
        state=state.replace('_',' ').capitalize()
    else:
        state=''.join(c for c in state[:72] if c.isprintable()).strip()
        if not state:return None
    return {'label':title,'value':state,'source':'Home Assistant','layout':'lead' if key=='robot_vacuum' else 'normal'}

def readings(settings,token,read_state,now=None):
    now=now or datetime.now(timezone.utc)
    result=[]
    for key,(_,_,domain,__,___) in FIELDS.items():
        e=settings['mapping'].get(key,'')
        if not isinstance(e,str) or not e.startswith(domain+'.') or not _ENTITY.fullmatch(e):continue
        value=_reading_for(key,e,read_state(settings,token,e),now)
        if value:result.append(value)
        elif key=='robot_vacuum':
            result.append({'label':'Robot status','value':'Unavailable','source':'Home Assistant','layout':'lead'})
    return result
