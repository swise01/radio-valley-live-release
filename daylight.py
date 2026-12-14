"""Date-specific sunrise and sunset estimates from NOAA's published equations."""
from calendar import isleap
from datetime import datetime, time, timedelta, timezone
from functools import lru_cache
from math import acos, cos, isfinite, pi, radians, sin

# https://gml.noaa.gov/grad/solcalc/solareqns.PDF
ZENITH = radians(90.833)


def crossing(utc_day, latitude, longitude, rising):
    fraction = 2*pi/(366 if isleap(utc_day.year) else 365)*(utc_day.timetuple().tm_yday-1)
    equation = 229.18*(0.000075 + 0.001868*cos(fraction) - 0.032077*sin(fraction)
                       - 0.014615*cos(2*fraction) - 0.040849*sin(2*fraction))
    declination = (0.006918 - 0.399912*cos(fraction) + 0.070257*sin(fraction)
                   - 0.006758*cos(2*fraction) + 0.000907*sin(2*fraction)
                   - 0.002697*cos(3*fraction) + 0.00148*sin(3*fraction))
    denominator = cos(latitude)*cos(declination)
    if abs(denominator)<1e-10:
        return None
    cosine = (cos(ZENITH)-sin(latitude)*sin(declination))/denominator
    if not -1<cosine<1:
        return None
    angle_minutes = 720/pi*acos(cosine)
    minutes = 720-4*longitude-equation+(-angle_minutes if rising else angle_minutes)
    return datetime.combine(utc_day,time(),timezone.utc)+timedelta(minutes=round(minutes))


@lru_cache(maxsize=16)
def solar_day(day, latitude, longitude, zone):
    if (type(latitude) not in (int,float) or type(longitude) not in (int,float) or
            not isfinite(latitude) or not isfinite(longitude) or
            not -90<=latitude<=90 or not -180<=longitude<=180):
        return None
    start = datetime.combine(day,time(),zone)
    end = datetime.combine(day+timedelta(days=1),time(),zone)
    origin = start.astimezone(timezone.utc).date()
    pair=[]
    for rising in (True,False):
        candidates=[crossing(origin+timedelta(days=offset),radians(latitude),longitude,rising)
                    for offset in (-1,0,1,2)]
        values=[moment.astimezone(zone) for moment in candidates if moment is not None
                and moment.astimezone(zone).date()==day]
        if len(values)!=1:
            return None
        pair.append(values[0])
    rise, setting=pair
    if rise>=setting:
        return None
    return {'date':day.isoformat(),'rise':rise.isoformat(),'set':setting.isoformat(),
            'riseClock':rise.strftime('%H:%M'),'setClock':setting.strftime('%H:%M'),
            'startsAtMs':round(start.timestamp()*1000),'expiresAtMs':round(end.timestamp()*1000)}
