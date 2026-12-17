"""Optional, one-shot U.S. Census address lookup; no address persistence."""
from http.client import HTTPSConnection
import json
import math
from urllib.parse import urlencode

HOST='geocoding.geo.census.gov'
PATH='/geocoder/locations/onelineaddress'
MAX_PAYLOAD=256*1024

def parse_matches(result):
    rows=result.get('result',{}).get('addressMatches',[])
    if not isinstance(rows,list):
        raise ValueError('Unexpected address results')
    out=[]
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('coordinates'),dict):
            continue
        label=row.get('matchedAddress')
        ll=row['coordinates']
        lat,lon=ll.get('y'),ll.get('x')
        if not isinstance(label,str) or not label.strip() or len(label)>240:
            continue
        if type(lat) not in (int,float) or type(lon) not in (int,float):
            continue
        if not (math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180):
            continue
        point={'label':label,'latitude':round(lat,4),'longitude':round(lon,4)}
        components=row.get('addressComponents')
        city=components.get('city') if isinstance(components,dict) else None
        if isinstance(city,str):
            city=' '.join(city.split())
            if 1<=len(city)<=48 and any(ch.isalpha() for ch in city) and all(ch.isalpha() or ch in " .-'’" for ch in city):
                point['city']=city.title() if city.isupper() else city
        if point not in out:
            out.append(point)
        if len(out)==5:
            break
    return out

def lookup(address):
    if not isinstance(address,str) or not 5<=len(address.strip())<=200 or any(ord(c)<32 for c in address):
        raise ValueError('Enter a U.S. street address and city, state or ZIP.')
    query=urlencode({'address':address.strip(),'benchmark':'Public_AR_Current','format':'json'})
    connection=HTTPSConnection(HOST,timeout=4)
    try:
        connection.request('GET',PATH+'?'+query,headers={'Accept':'application/json','User-Agent':'Radio-Valley-Live geocoder'})
        response=connection.getresponse()
        if response.status!=200:
            raise OSError('Address provider unavailable')
        raw=response.read(MAX_PAYLOAD+1)
        if len(raw)>MAX_PAYLOAD:
            raise OSError('Address result too large')
        try:
            return parse_matches(json.loads(raw))
        except (AttributeError,ValueError) as error:
            raise OSError('Invalid address result') from error
    finally:
        connection.close()
