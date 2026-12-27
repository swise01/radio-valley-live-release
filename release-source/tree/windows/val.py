"""Offline public page commentary, independent of household entity mappings."""
import hashlib
import json
import math
import re
import unicodedata
import time
from datetime import date, datetime
from pathlib import Path

SCENE_EVENTS = {'now': 'scene_now', 'power': 'scene_power',
                'comfort': 'scene_climate', 'weather': 'scene_weather', 'backup': 'scene_ups'}


def evidence(settings, data, weather, *, outside=None, sample=False, reviewed_context=False):
    if not isinstance(weather, dict):
        return {}
    if settings['weather']['enabled'] and not sample:
        alerts = weather.get('alerts')
        if (weather.get('coverage') != 'verified' or not isinstance(alerts, dict) or
                alerts.get('status') != 'live' or alerts.get('value') != []):
            return {}
    fictional = sample or (not settings['useHomeAssistant'] and settings['flags']['sampleReadings'])
    ready = {scene: 'sample' if fictional else 'neutral' for scene in SCENE_EVENTS if scene != 'backup'}
    if settings['weather']['enabled'] and not sample:
        forecast = weather.get('forecast')
        if (not isinstance(forecast, dict) or forecast.get('status') != 'live' or
                not isinstance(forecast.get('value'), list) or not forecast['value'] or
                not all(isinstance(row, dict) and row.get('source') == 'NWS point forecast' and
                        row.get('unit') in ('°F', '°C') and type(row.get('value')) in (int,float) and
                        math.isfinite(row['value']) for row in forecast['value'])):
            ready.pop('weather', None)
        else:
            ready['weather'] = 'neutral'
    # A live backup page cannot establish all-unit normal status from the starter's readings.
    if fictional:
        ready['backup'] = 'sample'
    if reviewed_context is True and not fictional and settings['flags'].get('guestMode') is not True and settings['weather']['enabled']:
        ready['_reviewed_v55'] = reviewed_evidence(data, outside, time.time())
    return ready



def _stamp(row):
    if not isinstance(row, dict):
        return None
    try:
        dt = datetime.fromisoformat(row['at'])
        return dt.timestamp() if dt.tzinfo else None
    except (TypeError, KeyError, ValueError, OverflowError, AttributeError):
        return None


def _fresh_temperature(row, now, limit=120):
    stamp = _stamp(row)
    return (stamp is not None and 0 <= now-stamp <= limit and
            row.get('unit') in ('°F', '°C') and type(row.get('value')) in (int, float) and
            math.isfinite(row['value']))


def _measured_demand(row):
    if not isinstance(row,(list,tuple)) or len(row)<3 or row[0]!='Demand' or row[2]!='Home Assistant' or not isinstance(row[1],str):
        return False
    match=re.fullmatch(r'((?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:e[+-]?[0-9]+)?) (W|kW)',row[1],re.I)
    if not match:return False
    value=float(match[1])*(1000 if match[2].lower()=='kw' else 1)
    return math.isfinite(value) and 0<=value<=100000


def reviewed_evidence(data, outside, now):
    """Use only the already-projected, timestamped stock readings. No local mapping or raw values leave this routine."""
    if not isinstance(data, dict):
        return []
    valid = []
    demand_time = data.get('_demand_time')
    power_rows = data.get('power')
    demand = (type(demand_time) in (int, float) and math.isfinite(demand_time) and
              0 <= now-demand_time <= 30 and isinstance(power_rows, list) and
              sum(_measured_demand(r) for r in power_rows) == 1 and
              sum(isinstance(r,(list,tuple)) and len(r)>0 and r[0]=='Demand' for r in power_rows)==1)
    if demand:
        valid.append('scene_power')
    if demand and _fresh_temperature(outside, now, 60):
        valid.append('scene_now')
    comfort_rows = data.get('comfort')
    if _fresh_temperature(outside, now) and isinstance(comfort_rows, list):
        indoors = [r[3] for r in comfort_rows if isinstance(r, (list,tuple)) and len(r) >= 4 and
                   r[0] == 'Indoor' and r[2] == 'Home Assistant' and _fresh_temperature(r[3], now)]
        if len(indoors) == 1 and abs(_stamp(indoors[0])-_stamp(outside)) <= 60:
            valid.append('scene_climate')
    return valid


def _valid_text(text):
    return (isinstance(text, str) and 0 < len(text) <= 95 and text == text.strip() and
            all(c not in '<>{}' and unicodedata.category(c)[0] != 'C' for c in text))


def reviewed_lines(document, key, baseline, allow_additions):
    """Preserve IDs/original rows; accept only exact hash-bound replacement text; ignore bad overlay."""
    overlay = document.get('editorial_v55')
    if not isinstance(overlay, dict) or overlay.get('version') != '5.5' or overlay.get('scope') != 'public_generic_ordinary_only':
        return baseline
    overrides = overlay.get('overrides')
    additions = overlay.get('additions')
    if not isinstance(overrides, dict) or not isinstance(additions, dict):
        return baseline
    result = []
    for row in baseline:
        edit = overrides.get(row['id'])
        if (isinstance(edit, dict) and edit.get('event') == key and
                edit.get('original_sha256') == hashlib.sha256(row['text'].encode('utf-8')).hexdigest() and
                _valid_text(edit.get('replacement_text'))):
            row = {**row, 'text': edit['replacement_text']}
        result.append(row)
    allowed_prefix = {'scene_now': ('val54.now.neutral.', 'val54.fact.clock.'),
                      'scene_power': ('val54.power.neutral.',),
                      'scene_climate': ('val54.climate.neutral.',)}
    if not allow_additions or key not in allowed_prefix:
        return result
    rows = additions.get(key)
    if not isinstance(rows, list):
        return result
    valid = [r for r in rows if isinstance(r, dict) and isinstance(r.get('id'), str) and
             r['id'].startswith(allowed_prefix[key]) and re.fullmatch(r'val54\.[a-z.]+\.[0-9]{3}', r['id']) and
             _valid_text(r.get('text')) and re.fullmatch(r'[0-9a-f]{64}', str(r.get('original_sha256')))]
    if (len(valid) != len(rows) or len({r['id'] for r in valid}) != len(valid) or
            {r['id'] for r in valid} & {r['id'] for r in result}):
        return result
    return result+[{'id':r['id'], 'text':r['text']} for r in valid]


def captions(settings, scenes, ready, today=None):
    if not settings['val']['enabled'] or settings.get('flags',{}).get('guestMode') is True or not isinstance(ready, dict):
        return {}
    try:
        document = json.loads((Path(__file__).with_name('val-bank.json')).read_text(encoding='utf-8'))
        bank = document['events']
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    day = today or date.today().isoformat()
    result = {}
    for scene in scenes:
        if ready.get(scene) not in ('neutral', 'sample') or not settings['val']['scenes'].get(scene):
            continue
        key = SCENE_EVENTS.get(scene)
        if not key:
            continue
        lines = bank.get(key)
        if not isinstance(lines, list) or not lines:
            continue
        prefixes = (key + '-', 'val16.single_' + key + '.', 'val20.single_' + key + '.')
        valid = [row for row in lines if isinstance(row, dict) and
                 isinstance(row.get('id'), str) and row['id'].startswith(prefixes) and
                 isinstance(row.get('text'), str) and 0 < len(row['text']) <= 95]
        if len(valid) != len(lines) or len({row['id'] for row in valid}) != len(valid):
            continue
        eligible_reviewed = ready.get('_reviewed_v55')
        valid = reviewed_lines(document, key, valid, ready[scene] == 'neutral' and
                               isinstance(eligible_reviewed, list) and key in eligible_reviewed)
        chosen = max(valid, key=lambda row: hashlib.sha256(
            f"{key}:{day}:{row['id']}".encode('utf-8')).digest())
        result[scene] = {'id': chosen['id'], 'text': chosen['text'],
                         'sample': ready[scene] == 'sample'}
    return result
