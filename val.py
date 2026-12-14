"""Select reviewed, offline Val captions for confirmed public page entries."""
import hashlib
import json
from datetime import date
from pathlib import Path

SCENE_EVENTS = {'now': 'scene_now', 'power': 'scene_power',
                'comfort': 'scene_climate', 'weather': 'scene_weather'}


def captions(settings, scenes, today=None):
    if not settings['val']['enabled']:
        return {}
    try:
        bank = json.loads((Path(__file__).with_name('val-bank.json')).read_text(encoding='utf-8'))['events']
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    day = today or date.today().isoformat()
    result = {}
    for scene in scenes:
        if not settings['val']['scenes'].get(scene):
            continue
        key = SCENE_EVENTS.get(scene)
        lines = bank.get(key)
        if not key or not isinstance(lines, list) or not lines:
            continue
        valid = [row for row in lines if isinstance(row, dict) and
                 isinstance(row.get('id'), str) and row['id'].startswith(key + '-') and
                 isinstance(row.get('text'), str) and 0 < len(row['text']) <= 95]
        if len(valid) != len(lines):
            continue
        chosen = max(valid, key=lambda row: hashlib.sha256(
            f"{key}:{day}:{row['id']}".encode('utf-8')).digest())
        result[scene] = {'id': chosen['id'], 'text': chosen['text']}
    return result
