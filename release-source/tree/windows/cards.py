"""Normalize selected Home Assistant readings for customizable viewer cards."""
import re
from datetime import datetime, timezone
from math import isfinite

ENTITY_ID = re.compile(r'[a-z][a-z0-9_]{0,39}\.[a-z0-9_]{1,100}')
CARD_ID = re.compile(r'[a-f0-9]{32}')
MODES = ('number', 'status')
CARD_LIMIT = 24
SCENE_LIMIT = 8
STATUSES = frozenset({
    'on', 'off', 'open', 'closed', 'opening', 'closing', 'locked', 'unlocked',
    'running', 'idle', 'paused', 'playing', 'standby', 'cooling', 'heating',
    'charging', 'discharging', 'error', 'docked', 'cleaning', 'returning', 'home',
    'not_home', 'wet', 'dry', 'clear', 'detected', 'active', 'inactive',
    'connected', 'disconnected', 'ready', 'normal', 'printing', 'preparing', 'feeding', 'fermenting', 'discard', 'complete', 'completed', 'finished', 'warming', 'preheating', 'armed_away', 'armed_home',
    'armed_night', 'disarmed', 'triggered', 'full', 'empty',
})
UNIT = re.compile(r'[A-Za-z0-9 °%µμ·²³/._-]{1,18}')


def validate_card(row, scenes):
    fields = {'id','scene','title','entity','mode','width','enabled','guest'}
    if (not isinstance(row,dict) or not fields<=row.keys() or row.keys()-fields-{'hideUnavailable','powerCircuit'}
            or ('hideUnavailable' in row and type(row['hideUnavailable']) is not bool)):
        raise ValueError('Invalid card')
    if not all(isinstance(row[key],str) for key in fields-{'enabled','guest'}):
        raise ValueError('Invalid card text')
    if 'powerCircuit' in row and (type(row['powerCircuit']) is not bool or
        (row['powerCircuit'] and (row['scene']!='power' or row['mode']!='number'))):
        raise ValueError('Circuit icons require a numeric Power card')
    title=row['title'].strip()
    if (not 1<=len(title)<=55 or any(ord(char)<32 or ord(char)==127 for char in title)
            or not CARD_ID.fullmatch(row['id']) or row['scene'] not in scenes
            or not ENTITY_ID.fullmatch(row['entity']) or row['mode'] not in MODES
            or row['width'] not in ('normal','wide') or type(row['enabled']) is not bool
            or type(row['guest']) is not bool):
        raise ValueError('Check the card title, entity ID, and choices.')
    return {**row,'title':title}


def render_card(card, row=None, *, sample=False):
    data={'id':card['id'],'label':card['title'],'layout':card['width'],
          'value':'Unavailable','status':'No fresh reading','unit':'',
          'source':'Sample data' if sample else 'Home Assistant'}
    if card.get('powerCircuit'):
        data['powerCircuit']=True
    if sample:
        return {**data,'value':'0' if card['mode']=='number' else 'Idle','status':'Fictional example'}
    if not isinstance(row,dict):
        return data
    if card.get('hideUnavailable') and isinstance(row.get('attributes'),dict) and row['attributes'].get('restored') is True:
        return data
    raw=row.get('state')
    if not isinstance(raw,str) or raw in ('','unknown','unavailable'):
        return data
    try:
        stamp=datetime.fromisoformat(row.get('last_reported') or row.get('last_updated') or '')
        if not stamp.tzinfo or not -30<=(datetime.now(timezone.utc)-stamp).total_seconds()<=900:
            return data
    except (ValueError,TypeError):
        return data
    if card['mode']=='status':
        if raw.lower() in STATUSES:
            return {**data,'value':raw.replace('_',' ').title(),'status':'Live reading'}
    else:
        try:
            value=float(raw)
        except (ValueError,OverflowError):
            value=None
        if value is not None and isfinite(value):
            attrs=row.get('attributes')
            unit=attrs.get('unit_of_measurement','') if isinstance(attrs,dict) else ''
            if card.get('powerCircuit') and unit not in ('W','kW'):
                return data
            if not isinstance(unit,str) or not UNIT.fullmatch(unit):
                unit=''
            return {**data,'value':format(value,'.8g'),'unit':unit,'status':'Live reading'}
    return {**data,'value':'Unsupported','status':'This reading does not match the selected card format'}
