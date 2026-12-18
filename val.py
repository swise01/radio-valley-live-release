"""Bind reviewed public scene captions to fresh or fictional starter data."""
import hashlib
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from settings import IDENTITY_TOKENS

SCENE_EVENTS = {'now': 'scene_now', 'power': 'scene_power',
                'comfort': 'scene_climate', 'weather': 'scene_weather'}
METRIC_UNITS = {'now': {'Indoor': ('°F', '°C'), 'Demand': ('W', 'kW')},
                'power': {'Demand': ('W', 'kW'), 'Energy today': ('Wh', 'kWh')},
                'comfort': {'Indoor': ('°F', '°C')}}


def evidence(settings, data, weather, *, outside=None, sample=False):
    if not isinstance(data, dict) or not isinstance(weather, dict):
        return {}
    if settings['weather']['enabled'] and not sample:
        alerts = weather.get('alerts')
        if (not isinstance(alerts, dict) or alerts.get('status') != 'live' or
                not isinstance(alerts.get('value'), list) or alerts['value']):
            return {}
    if sample or (not settings['useHomeAssistant'] and settings['flags']['sampleReadings']):
        return {scene: 'sample' for scene in SCENE_EVENTS
                if sample or scene != 'weather' or not settings['weather']['enabled']}

    def live_cards(scene):
        rows = data.get(scene)
        if not isinstance(rows, list) or not rows:
            return False
        for row in rows:
            if (not isinstance(row, (list, tuple)) or len(row) != 3 or
                    not all(isinstance(value, str) and value for value in row) or
                    row[2] != 'Home Assistant'):
                return False
            try:
                value, unit = row[1].rsplit(' ', 1)
                if unit not in METRIC_UNITS[scene].get(row[0], ()) or not math.isfinite(float(value)):
                    return False
            except (KeyError, ValueError):
                return False
        return True

    ready = {scene: 'live' for scene in ('now', 'power', 'comfort') if live_cards(scene)}
    if isinstance(outside, dict):
        try:
            stamp = datetime.fromisoformat(outside['at'])
            source = outside['source']
            age = (datetime.now(timezone.utc) - stamp).total_seconds()
            limit = 900 if source.startswith('Home Assistant outside sensor') else 5400 if source.startswith('Nearby NWS station ') else -1
            if (stamp.tzinfo and 0 <= age <= limit and outside['unit'] in ('°F', '°C') and
                    type(outside['value']) in (int, float) and math.isfinite(outside['value'])):
                ready['now'] = 'live'
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
    forecast = weather.get('forecast')
    if (settings['weather']['enabled'] and weather.get('coverage') == 'verified' and
            isinstance(forecast, dict) and
            forecast.get('status') == 'live' and isinstance(forecast.get('value'), list) and
            forecast['value'] and all(isinstance(row, dict) and
            row.get('source') == 'NWS point forecast' and
            row.get('unit') in ('°F', '°C') and
            type(row.get('value')) in (int, float) and math.isfinite(row['value'])
            for row in forecast['value'])):
        ready['weather'] = 'live'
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
        if ready.get(scene) not in ('live', 'sample') or not settings['val']['scenes'].get(scene):
            continue
        key = SCENE_EVENTS.get(scene)
        lines = bank.get(key)
        if not key or not isinstance(lines, list) or not lines:
            continue
        prefixes = (key + '-', 'val16.single_' + key + '.', 'val20.single_' + key + '.')
        valid = [row for row in lines if isinstance(row, dict) and
                 isinstance(row.get('id'), str) and row['id'].startswith(prefixes) and
                 isinstance(row.get('text'), str) and 0 < len(row['text']) <= 95]
        if len(valid) != len(lines) or len({row['id'] for row in valid}) != len(valid):
            continue
        chosen = max(valid, key=lambda row: hashlib.sha256(
            f"{key}:{day}:{row['id']}".encode('utf-8')).digest())
        template = settings.get('valIdentityTemplate','') if scene == 'now' and ready[scene] == 'live' else ''
        keys = IDENTITY_TOKENS.findall(template)
        if keys and all(settings.get(token) for token in keys):
            line = IDENTITY_TOKENS.sub(lambda match: settings[match.group(1)], template)
            if len(line) <= 95:
                chosen = {'id': 'scene_now-custom-identity', 'text': line}
        result[scene] = {'id': chosen['id'], 'text': chosen['text'],
                         'sample': ready[scene] == 'sample'}
    return result
