"""Optional read-only NWS point projection. No browser request sends the point."""
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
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
        if kind=='Alert':
            # Only original, actual active alerts may chime; revisions/cancellations never do.
            alert['notificationIdentity']=min(ids)
        accepted.update(dict.fromkeys(ids,alert))
    priority={'warning':3,'watch':2,'advisory':1}
    unique={id(item):item for item in accepted.values()}
    return sorted(unique.values(),key=lambda item:(-priority[item['tier']],-item['level'],item['event'],item['expires']))


def forecast(data, now):
    periods=[]
    for item in data['properties']['periods'][:16]:
        try:
            start,end=stamp(item['startTime']),stamp(item['endTime'])
            unit=item.get('temperatureUnit')
            day=item.get('isDaytime')
            raw=item.get('temperature')
            if end<=now or start>=end or unit not in ('F','C') or not finite(raw) or type(day) is not bool:
                continue
            value=raw if unit=='F' else raw*9/5+32
            if not -150<=value<=180:
                continue
            rain=(item.get('probabilityOfPrecipitation') or {}).get('value')
            periods.append({'label':short(item.get('name'),35),'value':round(value),'unit':'°F',
                            'source':'NWS point forecast','status':short(item.get('shortForecast'),100),
                            'start':start.isoformat(),'end':end.isoformat(),'day':day,
                            'rain':round(rain) if finite(rain) and 0<=rain<=100 else None})
        except (KeyError,ValueError,TypeError,AttributeError):
            continue
    return periods


def daily_forecast(periods, zone, now):
    tz=solar_zone(zone) if zone else None
    if tz is None:
        return []
    today=now.astimezone(tz).date()
    days={}
    for item in periods:
        try:
            start,end=stamp(item['start']).astimezone(tz),stamp(item['end']).astimezone(tz)
            if end<=now or start.date() < today or (start.date()-today).days>=7:
                continue
            date=start.date()
            # A night period beginning after midnight belongs to the calendar date it starts.
            row=days.setdefault(date,{'date':date.isoformat(),'label':date.strftime('%a'),'high':None,'low':None,
                                       'dayText':'','nightText':'','rain':None})
            key='high' if item['day'] else 'low'
            row[key]=item['value']
            row['dayText' if item['day'] else 'nightText']=item['status']
            if item['rain'] is not None:
                row['rain']=max(row['rain'] or 0,item['rain'])
        except (KeyError,ValueError,TypeError,AttributeError):
            continue
    return [days[date] for date in sorted(days)]


def observation_metrics(properties, observed, code):
    result={}
    source=f'Nearby NWS station {code}'
    def add(key,label,field,converters,low,high):
        row=properties.get(field)
        if not isinstance(row,dict) or not finite(row.get('value')) or row.get('qualityControl') in ('X','Q','B'):
            return
        unit=row.get('unitCode','').removeprefix('wmoUnit:')
        if unit not in converters:
            return
        factor,offset,target=converters[unit]
        value=row['value']*factor+offset
        if low<=value<=high:
            result[key]={'label':label,'value':round(value,1),'unit':target,'source':source,'at':observed.isoformat()}
    temps={'degC':(1.8,32,'°F'),'degF':(1,0,'°F')}
    speed={'km_h-1':(.621371,0,'mph'),'m_s-1':(2.236936,0,'mph'),'mi_h-1':(1,0,'mph'),'kn':(1.15078,0,'mph')}
    add('weather_humidity','Humidity','relativeHumidity',{'percent':(1,0,'%')},0,100)
    add('weather_wind','Wind','windSpeed',speed,0,300)
    add('weather_gust','Gust','windGust',speed,0,300)
    add('weather_direction','Direction','windDirection',{'degree_(angle)':(1,0,'°'),'degree':(1,0,'°')},0,360)
    add('weather_pressure','Pressure','barometricPressure',{'Pa':(.01,0,'hPa'),'hPa':(1,0,'hPa')},700,1100)
    add('weather_dew','Dew point','dewpoint',temps,-150,150)
    add('weather_feels','Feels like','heatIndex',temps,-150,180)
    if 'weather_feels' not in result:
        add('weather_feels','Feels like','windChill',temps,-150,180)
    return result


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
            if (not finite(value) or temp.get('qualityControl') in ('X','Q','B') or unit not in ('wmoUnit:degC','wmoUnit:degF') or
                    not -30 <= (now-observed).total_seconds() <= 5400):
                continue
            if unit.endswith('degF'):
                value=(value-32)*5/9
            if not -100<=value<=65:
                continue
            valid.append((observed,-distance,code,round(value*9/5+32,1),row))
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            continue
    if not valid:
        return None
    at,_,code,value,properties=max(valid,key=lambda x:x[:3])
    return {'value':value,'unit':'°F','source':f'Nearby NWS station {code}', 'at':at.isoformat(),
            'condition':short(properties.get('textDescription'),100),'metrics':observation_metrics(properties,at,code)}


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
                'daily':daily_forecast(report['forecast']['value'] or [],zone,logical_now) if report['forecast']['status']=='live' else [],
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


def fresh_observation(row, now, max_age):
    if not isinstance(row,dict):
        return None
    try:
        if 0 <= (now-stamp(row['at'])).total_seconds() <= max_age:
            return row
    except (ValueError,TypeError,KeyError,OverflowError):
        pass
    return None


def choose_outside(config,nws,data):
    observation=nws.get('observation') or {}
    now=datetime.now(timezone.utc)
    nws_reading=fresh_observation(observation.get('value'),now,5400) if observation.get('status')=='live' else None
    ha_reading=fresh_observation(data.get('outside_reading'),now,900)
    choice=config['temperatureSource']
    if choice=='nws':
        if nws_reading or not config['fallback'] or not ha_reading:
            return nws_reading
        return {**ha_reading,'source':ha_reading['source']+' · fallback'}
    if ha_reading or not config['fallback'] or not nws_reading:
        return ha_reading
    return {**nws_reading,'fallbackFrom':'ha','notice':'Home Assistant temperature unavailable · showing NWS temperature'}


def current_weather(nws, data, outside, *, source_prefs=None, mapped_weather=()):
    observation=nws.get('observation') or {}
    at=datetime.now(timezone.utc)
    row=fresh_observation(observation.get('value'),at,5400) if observation.get('status')=='live' else None
    nws_metrics=dict((row or {}).get('metrics',{}))
    ready_ha={key:item for key,item in (data.get('weather_readings') or {}).items()
              if fresh_observation(item,at,900)}
    metrics={**nws_metrics,**ready_ha}
    notice=(outside or {}).get('notice','')
    if (outside or {}).get('fallbackFrom')=='ha' and not ready_ha:
        notice='Home Assistant weather unavailable · showing NWS readings'
    elif not outside and source_prefs and source_prefs['temperatureSource']=='ha' and source_prefs['fallback']:
        notice='Current weather readings unavailable'
    # Label failures of mapped metrics too, without mislabelling ordinary NWS-only metrics.
    partial=bool((set(mapped_weather)&nws_metrics.keys())-ready_ha.keys())
    metric_notice=('Some Home Assistant readings unavailable · showing NWS where available'
                   if partial and (outside or {}).get('fallbackFrom')!='ha' else '')
    status=observation.get('status','unknown')
    if status=='live' and row is None:
        status='stale'
    return {'temperature':outside,'condition':(row or {}).get('condition',''),
            'conditionSource':(row or {}).get('source',''),'conditionAt':(row or {}).get('at',''),
            'metrics':list(metrics.values()),'observationStatus':status,'nwsEnabled':bool(nws.get('enabled')),
            'temperatureNotice':notice,'metricNotice':metric_notice}
