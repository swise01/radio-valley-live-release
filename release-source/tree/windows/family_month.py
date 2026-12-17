"""Bounded Family Month projection. Calendar URLs and raw events never leave the server."""
from collections import defaultdict
from datetime import date, datetime, timedelta
import re

DAY = timedelta(days=1)
LIMIT = 320
_TIME_EXPANSION = re.compile(r'^RRULE[^:\r\n]*:[^\r\n]*(?:FREQ=(?:SECONDLY|MINUTELY|HOURLY)|BY(?:SECOND|MINUTE|HOUR)=)', re.I | re.M)


def month_range(today):
    first = today.replace(day=1)
    following = (first.replace(day=28)+timedelta(days=4)).replace(day=1)
    return first, following


def in_zone(value, zone):
    if value.tzinfo is not None:
        return value.astimezone(zone)
    return value.replace(tzinfo=zone) if zone is not None else value.astimezone()


def project(now, rows, zone=None):
    """Rows contain only start/end values and already-sanitized event titles."""
    now = in_zone(now, zone)
    today = now.date()
    first, end = month_range(today)
    bins = defaultdict(list)
    upcoming = []
    for count, (origin, finish, title) in enumerate(rows, 1):
        if count > LIMIT:
            return None
        if isinstance(origin, datetime):
            start = in_zone(origin, zone)
            if finish is not None and not isinstance(finish, datetime):
                return None
            stop = in_zone(finish, zone) if isinstance(finish, datetime) else None
            initial = start.date()
            final = (stop-timedelta(microseconds=1)).date() if stop and stop>start else initial
            if first<=initial<end and start>=now:
                upcoming.append((initial, start.strftime('%H:%M'), title, start.isoformat()))
        else:
            if not isinstance(origin,date) or (finish is not None and
                    (not isinstance(finish,date) or isinstance(finish,datetime))):
                return None
            initial = origin
            final = finish-DAY if finish and finish>origin else origin
            if today<initial<end:
                upcoming.append((initial, 'All day', title, initial.isoformat()))
        day = max(first,initial)
        while day < end and day <= final:
            bins[day].append(title)
            day += DAY
    return {'month':first.isoformat(), 'today':today.isoformat(),
            'days':{day.isoformat():{'count':len(titles),'title':titles[0] if len(titles)==1 else ''}
                    for day,titles in bins.items()},
            'next':[{'day':day.isoformat(),'time':clock,'title':title}
                    for day,clock,title,_ in sorted(upcoming,key=lambda event:(event[0], event[3],event[2]))[:3]]}


def expanded_month(body, now, zone=None, *, mask='Private event'):
    """Use the existing optional iCalendar recurrence engine, with explicit bounds."""
    from icalendar import Calendar
    import recurring_ical_events

    text = re.sub(r'\r?\n[ \t]','',body.decode('utf-8') if isinstance(body,bytes) else body)
    if _TIME_EXPANSION.search(text) or len(re.findall(r'^BEGIN:VEVENT\s*$',text,re.I | re.M))>LIMIT:
        return None
    first, end = month_range(in_zone(now,zone).date())
    start = in_zone(datetime.combine(first,datetime.min.time()),zone)
    stop = in_zone(datetime.combine(end,datetime.min.time()),zone)
    calendar = Calendar.from_ical(body)
    rows=[]
    for event in recurring_ical_events.of(calendar).between(start,stop):
        if event.name!='VEVENT' or str(event.get('STATUS','')).upper()=='CANCELLED':
            continue
        if len(rows)>=LIMIT:
            return None
        if not (begin:=event.get('DTSTART')) or getattr(event,'errors',[]):
            return None
        title=mask if str(event.get('CLASS','')).upper() in ('PRIVATE','CONFIDENTIAL') else str(event.get('SUMMARY') or 'Family event')
        title=re.sub(r'[\x00-\x1f\x7f]+',' ',title).strip()[:100] or 'Family event'
        finish=event.get('DTEND')
        duration=event.get('DURATION')
        ends=finish.dt if finish is not None else begin.dt+duration.dt if duration is not None else None
        rows.append((begin.dt,ends,title))
    return project(now,rows,zone)
