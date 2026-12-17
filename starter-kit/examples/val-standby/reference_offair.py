"""Offline/synthetic-only reference. No clock, I/O, network, sleeps or board control."""
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
PRE='technical_difficulties.pre_takeover'
ROT='technical_difficulties.displayed'
REC='technical_difficulties.recovered'
TRUE=('local_state_verified','local_state_fresh','scene_verified','signals_coherent',
      'priority_state_verified','priority_state_fresh','private_view','caption_space_available',
      'mapping_confirmed','publication_approved','policy_approved','ledger_continuity_verified')
FALSE=('guest','official_warning','emergency_alert','household_overlay','higher_priority_notice',
       'warning_test','test','replay','privacy_block','other_attention')
# Review-time proposed values, not asserted board timings. All configuration defaults OFF.
DWELL_MS=20000
COOLDOWN_MS=12000
RECOVERY_MIN_MS=30000
MAX_AGE_MS=5000
MAX_EPISODES=256
CATEGORIES=('newsroom','fiction','dad_jokes','facts')


def load():
    c=json.loads((HERE/'offair-cues.proposed.v5.2.json').read_text())
    rows=[]
    for p in sorted((HERE/'banks').glob('*.json')):
        rows.extend(json.loads(p.read_text())['rows'])
    assert len({r['id'] for r in rows})==len(rows)
    return c,rows


def new_ledger():
    return dict(version=1,last_ms=-1,last_seq=-1,episodes={},closed=[],used={},last_id={},
                category_index=0,current=None,not_before_ms=0,loss_tokens=[],recovery_tokens=[])


def int_ok(v):
    return type(v) is int and v>=0


def token(v):
    return isinstance(v,str) and 0<len(v)<=128 and v==v.strip()


def exact(v,b):
    return type(v) is bool and v is b


def trusted(f):
    return isinstance(f,dict) and all(exact(f.get(k),True) for k in
        ('local_state_verified','local_state_fresh','scene_verified','signals_coherent','ledger_continuity_verified')) and \
        all(int_ok(f.get(k)) for k in ('now_ms','snapshot_ms','seq')) and \
        0<=f['now_ms']-f['snapshot_ms']<=MAX_AGE_MS and token(f.get('episode_id'))


def safe(f):
    return trusted(f) and all(exact(f.get(k),True) for k in TRUE) and all(exact(f.get(k),False) for k in FALSE) and \
        int_ok(f.get('priority_snapshot_ms')) and 0<=f['now_ms']-f['priority_snapshot_ms']<=MAX_AGE_MS


def status(f):
    # Use explicit semantic values from board adapter, NOT entity IDs or API health inference.
    if f.get('feed_state') not in ('confirmed_loss','unconfirmed','recovering','stable_recovered'):
        return None
    if f.get('scene') not in ('normal','technical_difficulties','other'):
        return None
    if not exact(f.get('technical_difficulties_visible'), f['scene']=='technical_difficulties'):
        return None
    return f['feed_state']


def enabled(config,k):
    return isinstance(config,dict) and config.get('master') is True and config.get(k) is True


def choose(rows, cue, category, ledger, seed, *, reset=True):
    pool=sorted((r for r in rows if r['cue']==cue and r['category']==category),key=lambda r:r['id'])
    if not pool:return None
    k=cue+'|'+category
    used=ledger['used'].setdefault(k,[])
    last=ledger['last_id'].get(k)
    available=[r for r in pool if r['id'] not in used]
    if not available:
        if not reset:return None
        # No immediate repeat across rotations, even with a persistent ledger after restart.
        used.clear();available=[r for r in pool if r['id']!=last]
        if not available:return None
    if cue==ROT and len(available)>1:
        available=[r for r in available if r['id']!=ledger.get('last_displayed_id')] or available
    if cue==ROT and len(available)==1 and available[0]['id']==ledger.get('last_displayed_id'):
        other=any(r['cue']==ROT and r['category'] in ledger.get('rotation_categories',[]) and
                  r['id']!=available[0]['id'] and r['id'] not in ledger['used'].get(ROT+'|'+r['category'],[]) for r in rows)
        if other:return None
    idx=int.from_bytes(sha256((k+'|'+seed+'|'+str(len(used))).encode()).digest()[:8],'big')%len(available)
    r=available[idx];used.append(r['id']);ledger['last_id'][k]=r['id']
    if cue==ROT:ledger['last_displayed_id']=r['id']
    return dict(r)


def clear(ledger,now):
    if ledger['current'] is not None:
        ledger['current']=None
        ledger['not_before_ms']=max(ledger['not_before_ms'],now+COOLDOWN_MS)


def step(f,rows,ledger,config=None,*,synthetic=False):
    """Return optional row, or None. Caller owns screen & immediate clearing.

    The trusted host must serialize calls and persist ledger atomically. A return value
    never authorizes delaying fallback, alerts or recovery. Every valid frame rechecks
    gates; one-shots may be rendered in this frame only, never latched into new scenes.
    """
    if synthetic is not True or not isinstance(ledger,dict) or ledger.get('version')!=1:
        return None
    if not trusted(f):
        clear(ledger,max(ledger['last_ms'],0));return None
    now=f['now_ms'];seq=f['seq'];eid=f['episode_id'];s=status(f)
    if seq<ledger['last_seq'] or now<ledger['last_ms'] or s is None:
        clear(ledger,max(ledger['last_ms'],0));return None
    duplicate=seq==ledger['last_seq']
    if duplicate and now!=ledger['last_ms']:
        clear(ledger,max(ledger['last_ms'],0));return None
    ledger['last_seq']=seq;ledger['last_ms']=now
    if eid in ledger['closed']:
        clear(ledger,now);return None
    ep=ledger['episodes'].get(eid)
    # An episode can be established only by the existing trusted loss transition
    # or by the actual rendered technical-difficulties scene with its approved reason.
    td=f['scene']=='technical_difficulties' and f.get('fallback_reason') in ('ha_feed_loss','ha_feed_unconfirmed')
    coherent_td=td and ((s=='confirmed_loss' and f.get('fallback_reason')=='ha_feed_loss') or
                        (s=='unconfirmed' and f.get('fallback_reason')=='ha_feed_unconfirmed'))
    # Never create episode from mere offline flag, or from a late recovery message.
    loss_transition=(s=='confirmed_loss' and f.get('confirmed_loss_transition') is True and token(f.get('loss_event_id')) and
                     int_ok(f.get('loss_transition_seq')) and f['loss_transition_seq']==seq and
                     f['loss_event_id'] not in ledger['loss_tokens'])
    if ep is None and not duplicate and (loss_transition or coherent_td):
        # Flapping must reuse original episode until stable recovery. Reject a new episode
        # while any old one is open; no pre/recovery rearming from a changed ID.
        if ledger['episodes'] or len(ledger['closed'])>=MAX_EPISODES:
            clear(ledger,now);return None
        ep=dict(pre_consumed=False,recovery_consumed=False,seen_loss=bool(loss_transition),seen_td=False)
        ledger['episodes'][eid]=ep
    if ep is None:
        clear(ledger,now);return None
    gate=safe(f)
    if loss_transition:
        if len(ledger['loss_tokens'])>=MAX_EPISODES:
            clear(ledger,now);return None
        ledger['loss_tokens'].append(f['loss_event_id']);ep['seen_loss']=True
    # A pre-aside is a one-frame best-effort opportunity, consumed even if suppressed.
    if loss_transition and not ep['pre_consumed']:
        ep['pre_consumed']=True
        if not duplicate and not ep['seen_td'] and gate and enabled(config,PRE) and f['scene']=='normal' and \
           f.get('fallback_committed') is True and f.get('immediate_frame_slot') is True and f.get('no_fallback_delay') is True:
            clear(ledger,now)
            return choose(rows,PRE,'pre_takeover',ledger,eid+'|'+f['loss_event_id'])
    if f['scene']=='technical_difficulties':
        ep['pre_consumed']=True
        if coherent_td:ep['seen_td']=True
    # Any recovery evidence/scene exit immediately invalidates old rotation. An official
    # confirmed stable recovery can close the episode even when the caption is suppressed.
    if s=='stable_recovered':
        clear(ledger,now)
        stable=(f.get('stable_recovery_verified') is True and f.get('same_episode_recovery') is True and
                int_ok(f.get('stable_recovery_ms')) and f['stable_recovery_ms']>=RECOVERY_MIN_MS and
                token(f.get('recovery_event_id')) and int_ok(f.get('recovery_transition_seq')) and
                f['recovery_transition_seq']==seq and f['recovery_event_id'] not in ledger['recovery_tokens'])
        if stable and not duplicate:
            if len(ledger['recovery_tokens'])>=MAX_EPISODES:return None
            ledger['recovery_tokens'].append(f['recovery_event_id'])
            ep['recovery_consumed']=True;ledger['closed'].append(eid);del ledger['episodes'][eid]
            if gate and enabled(config,REC) and ep['seen_td'] and f['scene']=='normal' and \
               f.get('normal_scene_restored') is True and f.get('recovery_transition') is True:
                return choose(rows,REC,'recovery',ledger,eid+'|'+f['recovery_event_id'])
        return None
    if not (coherent_td and gate and enabled(config,ROT)):
        clear(ledger,now);return None
    approved=config.get('approved_categories',[]) if isinstance(config,dict) else []
    if not isinstance(approved,(list,tuple)) or any(c not in CATEGORIES for c in approved):
        clear(ledger,now);return None
    current=ledger['current']
    if current and current['row']['category'] not in approved:
        clear(ledger,now);return None
    if current and current['episode']==eid and now<current['until_ms']:
        return dict(current['row'])
    # A duplicate render never advances rotation or starts a previously unseen line.
    if duplicate or now<ledger['not_before_ms']:
        return None
    ledger['current']=None
    ledger['rotation_categories']=list(approved)
    # Four content categories take turns; separate history for each, persistent across episodes.
    # If a category isn't approved, skip it; never substitute another scene's caption.
    # Reset only after every currently approved displayed shard has been exhausted.
    available=[r for r in rows if r['cue']==ROT and r['category'] in approved and
               r['id'] not in ledger['used'].get(ROT+'|'+r['category'],[])]
    if not available and approved:
        for cat in approved:ledger['used'][ROT+'|'+cat]=[]
    for _ in CATEGORIES:
        cat=CATEGORIES[ledger['category_index']%len(CATEGORIES)]
        ledger['category_index']=(ledger['category_index']+1)%len(CATEGORIES)
        if cat not in approved:continue
        r=choose(rows,ROT,cat,ledger,eid+'|'+str(seq),reset=False)
        if r is not None:
            ledger['current']=dict(episode=eid,until_ms=now+DWELL_MS,row=r)
            return r
    return None
