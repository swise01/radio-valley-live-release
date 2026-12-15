"""Optional read-only NWS point projection. No browser request sends the point."""
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
import os
from threading import Lock
from time import monotonic
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sources import NoRedirect
from daylight import solar_day

ORIGIN = 'https://api.weather.gov'
MAX_ALERTS = 100
RETRY_SECONDS = 60


def stamp(value):
    result = datetime.fromisoformat(value)
    if not result.tzinfo:
        raise ValueError('Date requires timezone')
    return result


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def short(value, limit):
    return ' '.join(value.split())[:limit] if isinstance(value,str) else ''


def api(url, identification):
    parsed = urlsplit(url)
    if (parsed.scheme, parsed.netloc) != ('https','api.weather.gov') or parsed.fragment:
        raise ValueError('Invalid NWS endpoint')
    headers = {'User-Agent':('RadioValleyStarter/1.0'+(f' ({identification})' if identification else '')),
               'Accept':'application/geo+json'}
    with build_opener(NoRedirect()).open(Request(url,headers=headers),timeout=5) as response:
        data=response.read(1_500_001)
    if len(data)>1_500_000:
        raise ValueError('NWS response exceeds budget')
    return json.loads(data)


def point_path(point):
    return f"{point['latitude']:.4f},{point['longitude']:.4f}"


def features(data):
    values=data['features']
    if not isinstance(values,list) or len(values)>MAX_ALERTS or not all(isinstance(x,dict) for x in values):
        raise ValueError('Invalid feature collection')
    return values


CIVIL_EVENTS = {'Civil Danger Warning','Civil Emergency Message','Evacuation Immediate',
                'Shelter In Place Warning','Law Enforcement Warning','Local Area Emergency',
                'Public Safety Alert','Emergency Message'}
LIFE_EVENTS = {'Tornado Warning','Flash Flood Warning','Tsunami Warning','Extreme Wind Warning',
               'Hurricane Warning','Typhoon Warning','Dust Storm Warning'}


def alert_treatment(event, properties):
    urgent = (properties.get('urgency') in ('Immediate','Expected') and
              properties.get('severity') in ('Extreme','Severe') and
              properties.get('certainty') in ('Observed','Likely'))
    if event in CIVIL_EVENTS and urgent:
        return 'warning','civil'
    if event.endswith(' Warning'):
        return 'warning','life' if event in LIFE_EVENTS else 'warning'
    if event.endswith(' Watch'):
        return 'watch','watch'
    if event.endswith(' Advisory'):
        return 'advisory','advisory'
    return ('warning','warning') if urgent else ('advisory','advisory')


def active_alerts(data, now):
    """Use the official point-filtered active listing, not a local polygon substitute."""
    record=[]
    for item in features(data):
        properties=item['properties']
        if properties.get('status')!='Actual':
            continue
        kind=properties.get('messageType')
        if kind not in ('Alert','Update','Cancel'):
            continue
        sent=stamp(properties['sent'])
        if sent>now:
            continue
        identifiers=frozenset(filter(None,(item.get('id'),properties.get('id'),properties.get('@id'))))
        if not identifiers:
            raise ValueError('Alert without identity')
        references=set()
        for reference in properties.get('references') or ():
            if isinstance(reference,dict):
                references.update(filter(None,(reference.get('identifier'),reference.get('@id'))))
        record.append((sent, kind, identifiers, references, properties))
    superseded=set()
    accepted={}
    for sent,kind,ids,refs,properties in sorted(record,key=lambda row:(row[0], {'Alert':0,'Update':1,'Cancel':2}[row[1]]),reverse=True):
        if kind in ('Update','Cancel'):
            superseded.update(refs-ids)
        if kind=='Cancel' or ids&superseded or any(key in accepted for key in ids):
            continue
        end=min(stamp(value) for value in (properties.get('expires'),properties.get('ends')) if value)
        if end<=now:
            continue
        event=short(properties.get('event'),90)
        if not event:
            raise ValueError('Alert without event name')
        tier,presentation=alert_treatment(event,properties)
        level={'Extreme':4,'Severe':3,'Moderate':2,'Minor':1}.get(properties.get('severity'),0)
        alert=dict(event=event, tier=tier, presentation=presentation, sent=sent.isoformat(), area=short(properties.get('areaDesc'),420),
                   headline=short(properties.get('headline'),340),
                   instruction=short(properties.get('instruction'),4000), description=short(properties.get('description'),6000), expires=end.isoformat(),
                   level=level)
        accepted.update(dict.fromkeys(ids,alert))
    priority={'warning':3,'watch':2,'advisory':1}
    unique={id(item):item for item in accepted.values()}
    return sorted(unique.values(),key=lambda item:(-priority[item['tier']],-item['level'],item['event'],item['expires']))


def forecast(data, now):
    periods=[]
    for item in data['properties']['periods'][:12]:
        end=stamp(item['endTime'])
        if end<=now or item.get('temperatureUnit') not in ('F','C') or not finite(item.get('temperature')):
            continue
        periods.append({'label':short(item.get('name'),35),'value':item['temperature'],
                        'unit':'°'+item['temperatureUnit'],'source':'NWS point forecast',
                        'status':short(item.get('shortForecast'),100)})
        if len(periods)>=4:
            break
    return periods


def distance_km(point, coordinates):
    lon,lat=coordinates[:2]
    angle=math.pi/180
    p1,p2=point['latitude']*angle,lat*angle
    l1,l2=point['longitude']*angle,lon*angle
    a=math.sin((p2-p1)/2)**2+math.cos(p1)*math.cos(p2)*math.sin((l2-l1)/2)**2
    return 12742*math.asin(math.sqrt(max(0,min(1,a))))


def nearby_observation(point, metadata, read, now):
    stations=features(read(metadata['observationStations']))
    eligible=[]
    for station in stations:
        fields=station.get('properties') or {}
        code=fields.get('stationIdentifier')
        geometry=station.get('geometry') or {}
        if not isinstance(code,str) or not re.fullmatch(r'[A-Za-z0-9]{3,12}',code) or geometry.get('type')!='Point':
            continue
        coordinates=geometry.get('coordinates') or []
        if len(coordinates)<2 or not all(finite(x) for x in coordinates[:2]):
            continue
        distance=distance_km(point,coordinates)
        if distance<=160:
            eligible.append((distance,code))
    valid=[]
    for distance,code in sorted(eligible)[:3]:
        try:
            row=read(f'{ORIGIN}/stations/{code}/observations/latest')['properties']
            observed=stamp(row['timestamp'])
            temp=row['temperature']
            value,unit=temp['value'],temp['unitCode']
            if (not finite(value) or unit not in ('wmoUnit:degC','wmoUnit:degF') or
                    not -30 <= (now-observed).total_seconds() <= 5400):
                continue
            if unit.endswith('degF'):
                value=(value-32)*5/9
            if not -100<=value<=65:
                continue
            valid.append((observed,-distance,code,round(value*9/5+32,1)))
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            continue
    if not valid:
        return None
    at,_,code,value=max(valid)
    return {'value':value,'unit':'°F','source':f'Nearby NWS station {code}', 'at':at.isoformat()}


@lru_cache(maxsize=8)
def solar_zone(name):
    if name:
        try:
            return ZoneInfo(name)
        except (ValueError, ZoneInfoNotFoundError):
            return None
    local = os.environ.get('TZ', '')
    if local and (zone:=solar_zone(local.removeprefix(':'))):
        return zone
    try:
        with open('/etc/localtime','rb') as source:
            return ZoneInfo.from_file(source)
    except (OSError, ValueError):
        return datetime.now().astimezone().tzinfo


def daylight_at_pin(point, name=None, *, now=None):
    if not finite(point.get('latitude')) or not finite(point.get('longitude')):
        return None
    if point.get('enabled') and not name:
        return None
    tz = solar_zone(name)
    if tz is None:
        return None
    current = (now or datetime.now(timezone.utc)).astimezone(tz)
    return solar_day(current.date(),point['latitude'],point['longitude'],tz)


class PointWeather:
    def __init__(self):
        self.work=ThreadPoolExecutor(max_workers=3,thread_name_prefix='nws-point')
        self.lock=Lock()
        self.key=None
        self.jobs={}
        self.ready={}
        self.next={}

    def poll(self, point):
        if not point['enabled']:
            return {'enabled':False,'daylight':daylight_at_pin(point)}
        with self.lock:
            key=(point_path(point),point['identification'])
            if key!=self.key:
                for job in self.jobs.values():
                    job.cancel()
                self.jobs.clear()
                self.ready.clear()
                self.next.clear()
                self.key=key
            now=monotonic()
            for name,job in tuple(self.jobs.items()):
                if not job.done():
                    continue
                del self.jobs[name]
                try:
                    result=job.result()
                except Exception:
                    prior=self.ready.get(name)
                    if prior:
                        self.ready[name]=('stale',prior[1],prior[2])
                    self.next[name]=now+RETRY_SECONDS
                else:
                    self.ready[name]=('live',result,now)
            metadata=self.value('point',now,86_400)['value']
            requests=[('point',21600),('alerts',60)]
            if metadata:
                requests.extend((('forecast',900),('observation',300)))
            for name,due in requests:
                if name not in self.jobs and now>=self.next.get(name,0):
                    self.next[name]=now+due
                    self.jobs[name]=self.work.submit(self.fetch,name,dict(point),metadata)
            report={name:self.value(name,now,limit) for name,limit in
                    (('point',86400),('alerts',150),('forecast',1800),('observation',900))}
        covered=report['point']['value'] is not None
        alerts=report['alerts']
        if report['point']['status']!='live' and not alerts['value']:
            alerts={'status':'unknown','value':[]}
        logical_now=datetime.now(timezone.utc)
        previous=alerts.get('value') or []
        alerts['value']=[row for row in previous if stamp(row['expires'])>logical_now]
        if previous and not alerts['value']:
            alerts['status']='unknown'
        zone=(report['point']['value'] or {}).get('timeZone')
        return {'enabled':True,'coverage':'verified' if covered else 'unknown','alerts':alerts,
                'forecast':report['forecast'],'observation':report['observation'],
                'daylight':daylight_at_pin(point,zone,now=logical_now)}

    def value(self,name,now,limit):
        status,value,at=self.ready.get(name,('unknown',None,now))
        if now-at>limit and status=='live':
            status='stale'
        return {'status':status,'value':value}

    @staticmethod
    def fetch(name,point,metadata):
        def get(url):
            return api(url,point['identification'])
        location=point_path(point)
        now=datetime.now(timezone.utc)
        if name=='point':
            values=get(f'{ORIGIN}/points/{location}')['properties']
            return {key:values.get(key) for key in ('forecast','observationStations','timeZone')}
        if name=='alerts':
            return active_alerts(get(f'{ORIGIN}/alerts/active?'+urlencode({'point':location})),now)
        if name=='forecast':
            return forecast(get(metadata['forecast']),now)
        return nearby_observation(point,metadata,get,now)


def choose_outside(config,nws,data):
    observation=nws.get('observation') or {}
    nws_reading=observation.get('value') if observation.get('status')=='live' else None
    ha_reading=data.get('outside_reading')
    now=datetime.now(timezone.utc)
    if ha_reading and not 0<=(now-stamp(ha_reading['at'])).total_seconds()<=900:
        ha_reading=None
    if nws_reading and not 0<=(now-stamp(nws_reading['at'])).total_seconds()<=5400:
        nws_reading=None
    choice=config['temperatureSource']
    if choice=='nws':
        if nws_reading or not config['fallback'] or not ha_reading:
            return nws_reading
        return {**ha_reading,'source':ha_reading['source']+' · fallback'}
    if ha_reading or not config['fallback'] or not nws_reading:
        return ha_reading
    return {**nws_reading,'source':nws_reading['source']+' · fallback'}
