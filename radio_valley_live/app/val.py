"""Offline public page commentary, independent of household entity mappings."""
import hashlib
import json
import math
from datetime import date
from pathlib import Path

SCENE_EVENTS = {'now': 'scene_now', 'power': 'scene_power',
                'comfort': 'scene_climate', 'weather': 'scene_weather', 'backup': 'scene_ups'}


def evidence(settings, data, weather, *, outside=None, sample=False):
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
    return ready


def captions(settings, scenes, ready, today=None):
    if not settings['val']['enabled'] or not isinstance(ready, dict):
        return {}
    try:
        bank = json.loads((Path(__file__).with_name('val-bank.json')).read_text(encoding='utf-8'))['events']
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
        chosen = max(valid, key=lambda row: hashlib.sha256(
            f"{key}:{day}:{row['id']}".encode('utf-8')).digest())
        result[scene] = {'id': chosen['id'], 'text': chosen['text'],
                         'sample': ready[scene] == 'sample'}
    return result
