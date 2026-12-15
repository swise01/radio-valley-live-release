"""Local opt-in reference selector. Does not contact HA or modify the public app."""
import hashlib
import json
import math
from pathlib import Path

BANK = json.loads(Path(__file__).with_name('bank.json').read_text())['cues']
GUARDS = ('guest','alert_active','test_active','stale_or_unknown','offline','privacy_block','urgent_action','replay')


def load_config(path):
    config = json.loads(Path(path).read_text())
    if (type(config.get('enabled')) is not bool or not isinstance(config.get('approved_cues'), list) or
            any(type(x) is not str or x not in BANK for x in config['approved_cues'])):
        raise ValueError('Unknown cue or invalid opt-in configuration')
    return config


def eligible(config, scene, cue, facts, now):
    if config.get('enabled') is not True or cue not in config.get('approved_cues', []):
        return False
    contract = BANK.get(cue)
    if not contract or contract['scene'] != scene or not isinstance(facts, dict):
        return False
    if any(facts.get(x) is not True for x in ('fresh','verified','eligible','mapping_confirmed','publication_approved','scene_eligible')):
        return False
    if any(facts.get(x) is not False for x in GUARDS):
        return False
    observed = facts.get('observed_at')
    max_age = facts.get('max_age_seconds')
    if (type(observed) not in (int,float) or type(max_age) not in (int,float) or
            not math.isfinite(observed) or not math.isfinite(max_age) or not 0 < max_age <= 900 or
            not 0 <= now-observed <= max_age):
        return False
    if facts.get('event') != contract['target']:
        return False
    return all(facts.get(key) is True for key in contract['required_true'])


def pick(config, scene, cue, facts, now, occurrence):
    if not eligible(config, scene, cue, facts, now) or not isinstance(occurrence,str) or not occurrence:
        return None
    lines = BANK[cue]['lines']
    return max(lines,key=lambda line:hashlib.sha256((occurrence+'|'+line['id']).encode()).digest())


def climate_action_frame(state, gates, *, now, max_age_seconds):
    """Example HA-shaped conversion; the caller must verify the local source identity."""
    from datetime import datetime
    if not isinstance(state,dict) or state.get('state') in ('unknown','unavailable',None):
        return None
    try:
        action=state['attributes']['hvac_action']
        if action not in ('cooling','heating','fan'):
            return None
        stamped=datetime.fromisoformat(state.get('last_reported') or state['last_updated'])
        if stamped.tzinfo is None:
            return None
        observed=stamped.timestamp()
        if type(max_age_seconds) not in (int,float) or not 0 < max_age_seconds <= 900 or not 0 <= now-observed <= max_age_seconds:
            return None
    except (KeyError,TypeError,ValueError,AttributeError):
        return None
    target='climate_action_'+action
    return {**gates,'observed_at':observed,'max_age_seconds':max_age_seconds,'event':target,'event_'+target:True}
