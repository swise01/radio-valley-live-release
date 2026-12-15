"""Optional, read-only adapters. Never return raw upstream responses or addresses."""
import json
import math
import re
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

from settings import METRICS, WEATHER_METRICS, text
from cards import ENTITY_ID, render_card
from family_month import expanded_month, project


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def upstream(url, token=''):
    headers = {'Accept-Encoding': 'identity'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    return build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=3)


def bounded(url, limit, token=''):
    with upstream(url, token) as response:
        data = response.read(limit+1)
    if len(data) > limit:
        raise ValueError('Source is too large')
    return data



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


def custom_cards(settings, token):
    enabled={row['id'] for row in settings['scenes'] if row['enabled']}
    rows=[row for row in settings['customCards'] if row['enabled'] and row['scene'] in enabled]
    entities=set(row['entity'] for row in rows)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=dict(zip(entities,pool.map(lambda entity:entity_state(settings,token,entity),entities)))
    return {row['id']:render_card(row,results.get(row['entity']),
            sample=not settings['useHomeAssistant'] and settings['flags']['sampleReadings']) for row in rows}


def metrics(settings, token):
    base = settings['ha_url']
    if not settings['useHomeAssistant'] or not base or not token:
        return {}
    cards = {}
    enabled={row['id'] for row in settings['scenes'] if row['enabled']}
    for key, name in settings['mapping'].items():
        if not name or (METRICS[key][0] not in enabled and not ('now' in enabled and key in ('outside','indoor','demand'))):
            continue
        try:
            row = json.loads(bounded(base+'/api/states/'+quote(name, safe='.'), 16384, token))
            raw = float(row['state'])
            if not math.isfinite(raw):
                continue
            unit = row.get('attributes',{}).get('unit_of_measurement') or ''
            stamp = datetime.fromisoformat(row['last_reported'] if 'last_reported' in row else row['last_updated'])
            if not 0 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= 900:
                continue
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if key in WEATHER_METRICS:
            label,units,low,high=WEATHER_METRICS[key]
            pressure_ok=key!='weather_pressure' or ((700<=raw<=1100 if unit in ('hPa','mbar') else 70000<=raw<=110000 if unit=='Pa' else 20<=raw<=33 if unit=='inHg' else False))
            if unit in units and low<=raw<=high and pressure_ok:
                cards.setdefault('weather_readings',{})[key]={'label':label,'value':raw,'unit':unit,'source':'Home Assistant sensor','at':stamp.isoformat()}
            continue
        if unit not in ('°F','°C','W','kW','Wh','kWh','s','min','h','%'):
            unit=''
        if key=='outside':
            if unit in ('°F','°C'):
                cards['outside_reading']={'value':raw,'unit':unit,'source':'Home Assistant outside sensor',
                                          'at':stamp.isoformat()}
            continue
        scene, label = METRICS[key]
        entry = [label, f'{raw:g} {unit}'.strip(), 'Home Assistant']
        cards.setdefault(scene, []).append(entry)
        if scene in ('weather', 'comfort', 'power') and key in ('outside','indoor','demand'):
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
            if not self.active and (self.revision != revision or monotonic() - self.started >= 45):
                self.started = monotonic()
                self.active = self.executor.submit(self.refresh, document)
            return self.cards if self.revision == revision and monotonic()-self.started <= 65 else {}

    @staticmethod
    def refresh(document):
        settings, secrets = document['settings'], document['secrets']
        cards = metrics(settings, secrets['ha_token'])
        cards['custom_cards']=custom_cards(settings,secrets['ha_token'])
        if settings['flags']['allowPrivate']:
            enabled = {row['id'] for row in settings['scenes'] if row['enabled']}
            for scene, key in (('calendar','family_ical'),('work','work_ical')):
                if scene in enabled and secrets[key]:
                    cards[scene] = calendar(secrets[key],work=scene=='work',month=scene=='calendar' and settings['familyLayout']=='month')
        return document['revision'], cards
