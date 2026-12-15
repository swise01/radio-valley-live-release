"""Read-only device profile planner. No Home Assistant network transport."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock

# Current Core registry commands; transport is deliberately only fictional.
READ_COMMANDS = frozenset(('config/device_registry/list', 'config/entity_registry/list', 'get_states'))
DOMAINS = {'roborock': ('roborock',), 'tempest': ('weatherflow', 'weatherflow_cloud')}
ENTITY = re.compile(r'[a-z][a-z0-9_]*\.[a-z0-9_]+')
MAX_AGE = 900
DURATION = ('s', 'min', 'h')
WIND = ('m/s', 'mph', 'km/h', 'kn')

@dataclass(frozen=True)
class Field:
    label: str
    domain: str
    keys: tuple = ()
    cls: str = ''
    kind: str = 'number'
    units: tuple = ()
    limits: tuple = (0, 1000000)
    dock: bool = False
    mapping: str = ''
    platforms: tuple = ()

def sensor(label, key, units, limits=(0,1000000), **kwargs):
    return Field(label, 'sensor', (key,) if key else (), units=units, limits=limits, **kwargs)

def binary(label, key, **kwargs):
    return Field(label, 'binary_sensor', (key,) if key else (), kind='bool', **kwargs)

ROBOT = {
    'activity': Field('Robot activity', 'vacuum', kind='vacuum'),
    'battery': sensor('Battery charge', '', ('%',), (0,100), cls='battery'),
    'charging': binary('Charging', '', cls='battery_charging'),
    'room': Field('Current room (private)', 'sensor', ('current_room',), kind='private_text'),
    'progress': sensor('Job completion', 'clean_percent', ('%',), (0,100)),
    'elapsed': sensor('Elapsed cleaning time', 'cleaning_time', DURATION),
    'area': sensor('Cleaned area', 'cleaning_area', ('m²','ft²')),
    'last_start': Field('Last cleaning started', 'sensor', ('last_clean_start',), kind='timestamp'),
    'last_end': Field('Last cleaning ended', 'sensor', ('last_clean_end',), kind='timestamp'),
    'error': Field('Robot error', 'sensor', ('vacuum_error',), kind='enum'),
    'map': Field('Map image (not loaded)', 'image', kind='image'),
    'drying': binary('Dock mop drying', 'mop_drying_status', dock=True),
    'dry_remaining': sensor('Drying time remaining', 'mop_drying_remaining_time', DURATION, dock=True),
    'clean_empty': binary('Clean water empty', 'clean_box_empty', dock=True),
    'dirty_full': binary('Dirty water full', 'dirty_box_full', dock=True),
    'solution_empty': binary('Cleaning solution empty or not installed', 'clean_fluid_empty', dock=True),
    'dock_error': Field('Dock error', 'sensor', ('dock_error',), kind='enum', dock=True),
    'brush': sensor('Main brush life remaining', 'main_brush_time_left', DURATION),
    'filter': sensor('Filter life remaining', 'filter_time_left', DURATION),
    'dock_brush': sensor('Dock cleaning brush life remaining', 'cleaning_brush_time_left', DURATION, dock=True),
}
TEMP = ('°C','°F')
TEMP_FIELDS = {
    'temperature': Field('Temperature', 'sensor', ('air_temperature',), 'temperature','number',TEMP,(-150,180),mapping='outside'),
    'humidity': Field('Humidity','sensor',('relative_humidity',),'humidity','number',('%',),(0,100),mapping='weather_humidity'),
    'station_pressure': sensor('Station pressure','station_pressure',('hPa','mbar','inHg','Pa'),(15,120000),mapping='weather_pressure',platforms=('weatherflow',)),
    'sea_level_pressure': sensor('Sea-level pressure','sea_level_pressure',('hPa','mbar','inHg','Pa'),(15,120000),platforms=('weatherflow_cloud',)),
    'wind': Field('Wind speed','sensor',('wind_speed',),'wind_speed','number',WIND,(0,500),mapping='weather_wind'),
    'gust': sensor('Wind gust','wind_gust',WIND,(0,500),mapping='weather_gust'),
    'direction': sensor('Wind direction','wind_direction',('°','deg'),(0,360),mapping='weather_direction'),
    'dew': sensor('Dew point','dew_point',TEMP,(-150,150),mapping='weather_dew'),
    'feels': sensor('Feels like','feels_like',TEMP,(-150,180),mapping='weather_feels'),
    'rain_day': sensor('Rain today','precip_accum_local_day',('mm','in'),(0,2000),mapping='weather_rain',platforms=('weatherflow_cloud',)),
    'rain_minute': Field('Rain over previous minute','sensor',('rain_accumulation_previous_minute',),'precipitation','number',('mm','in'),(0,200),platforms=('weatherflow',)),
    'rain_rate': Field('Rain rate','sensor',('rain_rate',),'precipitation_intensity','number',('mm/h','in/h'),(0,1000),platforms=('weatherflow',)),
    'solar': Field('Solar irradiance','sensor',('solar_radiation',),'irradiance','number',('W/m²',),(0,2000)),
}
FIELDS = {'roborock':ROBOT,'tempest':TEMP_FIELDS}

def identity(entry):
    return (entry['config_entry_id'],entry['platform'],entry['device_id'],entry['id'],entry['unique_id'])

def valid_entity(e):
    return (isinstance(e,dict) and all(isinstance(e.get(k),str) and e[k] for k in
            ('config_entry_id','platform','device_id','id','unique_id','entity_id')) and
            ENTITY.fullmatch(e['entity_id']) and 'disabled_by' in e and e['disabled_by'] is None and
            'hidden_by' in e and e['hidden_by'] is None)

class Registry:
    def __init__(self, adapter):
        self.scope = adapter.scope
        # Authority and permission failures stop the entire discovery; no stale registry fallback.
        self.devices = adapter.read('config/device_registry/list')
        self.entities = adapter.read('config/entity_registry/list')
        self.states = adapter.read('get_states')
        if any(not isinstance(v,list) for v in (self.devices,self.entities,self.states)):
            raise ValueError('Invalid registry response')
        if any(len(v)>20000 for v in (self.devices,self.entities,self.states)):
            raise ValueError('Registry exceeds preview limit')
        self.by_device = {d['id']:d for d in self.devices if isinstance(d,dict) and isinstance(d.get('id'),str)}
        self.by_state = {s['entity_id']:s for s in self.states if isinstance(s,dict) and isinstance(s.get('entity_id'),str)}
        self.entries = [e for e in self.entities if valid_entity(e) and e['device_id'] in self.by_device
                        and 'disabled_by' in self.by_device[e['device_id']] and self.by_device[e['device_id']]['disabled_by'] is None]
        # Reject duplicated IDs/identities instead of resolving to whichever was last.
        for items,key in [(self.devices,lambda x:x['id']), (self.entries,identity),
                          (self.entries,lambda x:x['entity_id']), (self.states,lambda x:x['entity_id'])]:
            keys=[key(x) for x in items]
            if len(set(keys))!=len(keys):
                raise ValueError('Ambiguous registry identifiers')

    def entries_for(self, device, platform, config):
        return [e for e in self.entries if e['device_id']==device and e['platform']==platform and e['config_entry_id']==config]

    def choices(self, profile):
        result=[]
        combinations={(e['device_id'],e['platform'],e['config_entry_id']) for e in self.entries if e['platform'] in DOMAINS[profile]}
        for dev,platform,config in sorted(combinations):
            rows=self.entries_for(dev,platform,config)
            if profile=='roborock' and not any(e['entity_id'].startswith('vacuum.') for e in rows):
                continue
            if profile=='tempest' and not any(match(TEMP_FIELDS['temperature'], e, self.by_state.get(e['entity_id'])) for e in rows):
                continue
            d=self.by_device[dev]
            name=d.get('name_by_user') or d.get('name') or 'Device'
            result.append({'device':dev,'platform':platform,'config':config,'name':name[:100],
                           'label':f'{name[:80]} · {platform} · {dev}'})
        return result

    def dock_link(self, robot, dock):
        a,b=self.by_device[robot],self.by_device[dock]
        if b.get('via_device_id')==robot or a.get('via_device_id')==dock or b.get('parent_device_id')==robot:
            return True
        # Current Roborock Core creates robot identifier (roborock, DUID)
        # and dock identifier (roborock, DUID + "_dock"), even without via_device.
        def ids(d):
            return {i[1] for i in d.get('identifiers',[]) if isinstance(i,(list,tuple)) and len(i)==2 and i[0]=='roborock' and isinstance(i[1],str) and i[1]}
        robot_ids,dock_ids=ids(a),ids(b)
        return len(robot_ids)==len(dock_ids)==1 and next(iter(robot_ids))+'_dock'==next(iter(dock_ids))

    def docks(self, selected):
        dev,platform,config = (selected[k] for k in ('device','platform','config'))
        robot_ids={c['device'] for c in self.choices('roborock') if c['config']==config}
        candidates=[]
        for d in self.devices:
            did=d['id']
            if did==dev or did in robot_ids or d.get('disabled_by') is not None: continue
            rows=self.entries_for(did,platform,config)
            if not any(match(f,e,self.by_state.get(e['entity_id'])) for f in ROBOT.values() if f.dock for e in rows): continue
            # Contradictory exact relationships are unsafe; do not offer another robot's dock.
            owners={r for r in robot_ids if self.dock_link(r,did)}
            if owners-{dev}: continue
            linked=owners=={dev}
            candidates.append({'id':did,'label':(d.get('name_by_user') or d.get('name') or 'Dock')[:80]+' · '+did[-6:], 'linked':linked})
        return candidates

def match(field,e,state):
    if e['entity_id'].split('.')[0]!=field.domain: return False
    if field.platforms and e['platform'] not in field.platforms: return False
    key=e.get('translation_key')
    if key in field.keys: return True
    if e['platform']=='weatherflow' and not key and field.keys and any(e['unique_id'].endswith('_'+k) for k in field.keys):
        return True
    if field.cls and field.label not in ('Rain over previous minute','Rain rate'):
        return not key and isinstance(state,dict) and isinstance(state.get('attributes'),dict) and state['attributes'].get('device_class')==field.cls
    return not field.keys and not field.cls

def value(field,row,now):
    if field.kind=='image': return None
    if not isinstance(row,dict) or not isinstance(row.get('attributes'),dict): return None
    raw=row.get('state')
    if not isinstance(raw,str) or raw in ('unknown','unavailable',''): return None
    try:
        stamp=datetime.fromisoformat(row.get('last_reported') or row['last_updated'])
        if not 0 <= (now-stamp).total_seconds() <= MAX_AGE: return None
        unit=row['attributes'].get('unit_of_measurement','')
        if field.kind=='number':
            n=float(raw)
            if not math.isfinite(n) or unit not in field.units or not field.limits[0]<=n<=field.limits[1]: return None
            if 'pressure' in field.label.lower():
                if not ((700<=n<=1100 if unit in ('hPa','mbar') else 70000<=n<=110000 if unit=='Pa' else 20<=n<=33)): return None
            result=n
        elif field.kind=='bool':
            if raw not in ('on','off'): return None
            result=raw=='on';unit=''
        elif field.kind=='timestamp':
            parsed=datetime.fromisoformat(raw)
            if parsed.tzinfo is None or parsed>now+timedelta(minutes=1): return None
            result=parsed.isoformat();unit=''
        elif field.kind=='vacuum':
            if raw not in ('cleaning','docked','returning','idle','paused','error'): return None
            result=raw;unit=''
        elif field.kind in ('enum','private_text'):
            options=row['attributes'].get('options')
            if not isinstance(options,list) or raw not in options or len(raw)>80 or any(ord(c)<32 for c in raw): return None
            result=raw;unit=''
        else: return None
    except (ValueError,TypeError,KeyError,OverflowError):
        return None
    return {'value':result,'unit':unit,'at':stamp.isoformat()}

def offer(registry, profile, selection, dock_choice=None, overrides=None, previous=None, manual=None):
    """Plan against one explicit account/config/device; never write existing settings."""
    if profile not in FIELDS: raise ValueError('Unsupported profile')
    choices=registry.choices(profile)
    selected=next((c for c in choices if all(selection.get(k)==c[k] for k in ('device','platform','config'))),None)
    if not selected: raise ValueError('Choose an available device')
    fields=FIELDS[profile]
    overrides=overrides or {}
    if not isinstance(overrides,dict) or not set(overrides)<=set(fields): raise ValueError('Invalid overrides')
    manual=manual or {}
    if previous and (previous.get('scope')!=registry.scope or previous.get('selection')!=selected or previous.get('profile')!=profile):
        # Names can change; compare exact identity rather than whole label.
        if previous.get('scope')!=registry.scope or previous.get('profile')!=profile or any(previous.get('selection',{}).get(k)!=selected[k] for k in ('device','platform','config')):
            raise ValueError('Saved profile belongs to a different fixture account or device')
    docks=registry.docks(selected) if profile=='roborock' else []
    linked=[d['id'] for d in docks if d['linked']]
    if dock_choice is None and previous: dock_choice=previous.get('dock_choice')
    if dock_choice is not None and dock_choice!='none' and dock_choice not in {d['id'] for d in docks}: raise ValueError('Dock is outside the selected device scope')
    dock=next(iter(linked)) if dock_choice is None and len(linked)==1 else (dock_choice if dock_choice not in (None,'none') else None)
    dock_status='Found' if dock else 'Needs choice' if docks and dock_choice!='none' else 'Optional not available'
    robot_rows=registry.entries_for(selected['device'],selected['platform'],selected['config'])
    dock_rows=registry.entries_for(dock,selected['platform'],selected['config']) if dock else []
    results=[]; bindings={}
    now=datetime.now(timezone.utc)
    for name,f in fields.items():
        rows=[e for e in (dock_rows if f.dock else robot_rows) if match(f,e,registry.by_state.get(e['entity_id']))]
        opts=[{'key':e['id'],'entity':e['entity_id']} for e in rows]
        old=(previous or {}).get('bindings',{}).get(name)
        chosen=None; locked=False
        override=overrides.get(name)
        if override is not None:
            locked=True
            if override!='skip':
                chosen=next((e for e in rows if e['id']==override),None)
                if not chosen: raise ValueError('Override is not an eligible entity for this field')
        elif old:
            locked=old['locked']
            if old['identity'] is not None:
                chosen=next((e for e in rows if list(identity(e))==old['identity']),None)
            # A removed/disabled old identity must not silently switch to another candidate.
        elif len(rows)==1:
            chosen=rows[0]
        state='Found' if chosen else 'Needs choice' if (len(rows)>1 or (old and old['identity'] is not None) or (f.dock and dock_status=='Needs choice')) else 'Optional not available'
        if locked and override=='skip': state='Optional not available'
        if locked and old and old['identity'] is None and override is None: state='Optional not available'
        reading=value(f,registry.by_state.get(chosen['entity_id']),now) if chosen else None
        if chosen and reading is None and f.kind!='image': state='Optional not available'
        if chosen and f.kind=='image': state='Found' # no token, URL, image bytes, geometry or map positions.
        if f.mapping and manual.get(f.mapping): state='Needs choice'; reading=None
        stored_identity=list(identity(chosen)) if chosen else old['identity'] if old and override is None else None
        if chosen or locked or old:
            bindings[name]={'identity':stored_identity,'locked':locked}
        results.append({'key':name,'label':f.label,'status':state,'reading':reading,'selected':chosen['id'] if chosen else 'skip' if locked and stored_identity is None else '',
                        'entity':chosen['entity_id'] if chosen else '', 'options':opts,'manualKept':bool(f.mapping and manual.get(f.mapping)),
                        'mapDeferred':f.kind=='image'})
    return {'profile':profile,'scope':registry.scope,'selection':selected,'dock_choice':dock_choice,'dock':dock,'dockStatus':dock_status,
            'docks':docks,'fields':results,'bindings':bindings}

def public_plan(plan):
    # Only the local admin preview sees this; even there, no raw registry or unique IDs.
    return {k:v for k,v in plan.items() if k not in ('scope','bindings')}

class FixtureAdapter:
    def __init__(self, data):
        self.data=data
        self.scope=data['scope']
        self.calls=[]
    def read(self, command):
        if command not in READ_COMMANDS: raise ValueError('Not an approved read command')
        self.calls.append(command)
        if self.data.get('status')!='connected': raise PermissionError('Fictional connection unavailable or registry permission denied')
        return deepcopy(self.data[command])

class PreviewStore:
    """Separate owner-only synthetic choices; never changes settings or sources."""
    def __init__(self, path):
        self.path=Path(path)
        self.lock=Lock()
    def read(self):
        if not self.path.exists() and not self.path.is_symlink(): return {}
        if self.path.is_symlink() or not self.path.is_file() or self.path.stat().st_mode & 0o077 or self.path.stat().st_size>65536:
            raise ValueError('Invalid preview plan file')
        return json.loads(self.path.read_text())
    def save(self, profile, plan):
        with self.lock:
            saved=self.read()
            saved[profile]={k:plan[k] for k in ('profile','scope','selection','dock_choice','bindings')}
            with NamedTemporaryFile(mode='w',encoding='utf8',dir=self.path.parent,delete=False) as f:
                try:
                    json.dump(saved,f);f.flush();os.fsync(f.fileno());os.replace(f.name,self.path)
                finally:
                    if os.path.exists(f.name): os.unlink(f.name)

def preview_val_evidence(plan, *, enabled, guest, alert, now=None):
    """Future normal-page eligibility; preview never calls installed Val or registers scenes."""
    if not enabled or guest or alert: return {}
    now=now or datetime.now(timezone.utc)
    fields={f['key']:f for f in plan['fields']}
    # No room, map, error strings, private schedule, guessed job success, or binary-derived percentages.
    keys=('activity','battery','charging','progress') if plan['profile']=='roborock' else ('temperature','humidity','wind','gust','rain_rate')
    facts={}
    for key in keys:
        field=fields.get(key,{})
        reading=field.get('reading')
        if field.get('status')!='Found' or not reading: continue
        try:
            if 0<=(now-datetime.fromisoformat(reading['at'])).total_seconds()<=MAX_AGE:
                facts[key]=dict(reading)
        except (ValueError,TypeError,KeyError): pass
    return facts
