"""Offline-only release test cases. No device/network access."""
import copy, json, unittest
from collections import Counter
from pathlib import Path
try:
    from . import reference_offair as R
except ImportError:
    import reference_offair as R
HERE=Path(__file__).resolve().parent
C,ROWS=R.load()
ALL={'master':True,R.PRE:True,R.ROT:True,R.REC:True,'approved_categories':list(R.CATEGORIES)}

def frame(seq=1,ms=1000,phase='confirmed_loss',scene='technical_difficulties',eid='episode-A',**changes):
    x={**dict.fromkeys(R.TRUE,True),**dict.fromkeys(R.FALSE,False),
       'now_ms':ms,'snapshot_ms':ms,'priority_snapshot_ms':ms,'seq':seq,'episode_id':eid,
       'feed_state':phase,'scene':scene,'technical_difficulties_visible':scene=='technical_difficulties',
       'fallback_reason':'ha_feed_unconfirmed' if phase=='unconfirmed' else 'ha_feed_loss'}
    x.update(changes);return x

def pre(seq=1,ms=1000,eid='episode-A',**kw):
    x=frame(seq,ms,scene='normal',eid=eid,confirmed_loss_transition=True,loss_event_id='loss-'+eid,
            loss_transition_seq=seq,fallback_committed=True,immediate_frame_slot=True,no_fallback_delay=True)
    x.update(kw);return x

def recovered(seq=2,ms=32000,eid='episode-A',**kw):
    x=frame(seq,ms,phase='stable_recovered',scene='normal',eid=eid,stable_recovery_verified=True,
            same_episode_recovery=True,stable_recovery_ms=R.RECOVERY_MIN_MS,recovery_event_id='return-'+eid,
            recovery_transition_seq=seq,normal_scene_restored=True,recovery_transition=True)
    x.update(kw);return x

def run(f,l,config=ALL,synthetic=True):return R.step(f,ROWS,l,config,synthetic=synthetic)

def cue(row):return None if row is None else row['cue']

def simple_fixtures():
    out=[]
    def add(label,f,expected,config=ALL,synthetic=True):
        out.append(dict(name=label,frame=f,expected_cue=expected,config=config,synthetic=synthetic))
    add('confirmed feed loss, actually displayed',frame(),R.ROT)
    add('feed unconfirmed, actually displayed, local proof fresh',frame(phase='unconfirmed'),R.ROT)
    add('pre-aside in already available frame',pre(),R.PRE)
    add('default disabled',frame(),None,{})
    add('production reference blocked',frame(),None,ALL,False)
    add('unknown feed state',frame(phase='unknown'),None)
    add('no actual display',frame(technical_difficulties_visible=False),None)
    add('normal scene alone',frame(scene='normal'),None)
    add('other screen',frame(scene='other'),None)
    add('unknown fallback reason',frame(fallback_reason='unknown'),None)
    add('contradictory fallback reason',frame(phase='unconfirmed',fallback_reason='ha_feed_loss'),None)
    add('recovering feed, TD still displayed',frame(phase='recovering'),None)
    add('pre requires confirmed loss',pre(feed_state='unconfirmed'),None)
    add('pre requires event token',pre(loss_event_id=''),None)
    add('pre requires fresh transition sequence',pre(loss_transition_seq=0),None)
    add('no recovery without observed episode',recovered(),None)
    for field in ('fallback_committed','immediate_frame_slot','no_fallback_delay','confirmed_loss_transition'):
        add('pre lacks '+field,pre(**{field:False}),None)
        f=pre();f.pop(field);add('pre missing '+field,f,None)
    for field in R.TRUE+R.FALSE:
        good=field in R.TRUE
        for v in (not good,None,1 if good else 0,'true' if good else 'false'):
            add(f'rotation bad {field}={v!r}',frame(**{field:v}),None)
        f=frame();f.pop(field);add('rotation missing '+field,f,None)
        add('pre gate '+field,pre(**{field:not good}),None)
    for field in ('seq','now_ms','snapshot_ms','priority_snapshot_ms','episode_id','scene','feed_state','technical_difficulties_visible','fallback_reason'):
        f=frame();f.pop(field);add('missing '+field,f,None)
    add('stale local state',frame(ms=10000,snapshot_ms=1),None)
    add('stale independent priorities',frame(ms=10000,priority_snapshot_ms=1),None)
    add('future local state',frame(snapshot_ms=1001),None)
    add('future priority state',frame(priority_snapshot_ms=1001),None)
    add('no approved categories',frame(),None,{**ALL,'approved_categories':[]})
    add('no rotation opt-in',frame(),None,{**ALL,R.ROT:False})
    add('no pre opt-in',pre(),None,{**ALL,R.PRE:False})
    return out

class OffAirTests(unittest.TestCase):
    def test_fixture_matrix(self):
        for case in simple_fixtures():
            with self.subTest(case=case['name']):
                got=run(case['frame'],R.new_ledger(),case['config'],case['synthetic'])
                self.assertEqual(cue(got),case['expected_cue'])

    def test_bank_and_fact_integrity(self):
        self.assertEqual(len(ROWS),len({r['id'] for r in ROWS}))
        self.assertEqual(len(ROWS),len({r['text'].casefold() for r in ROWS}))
        self.assertTrue(all(0<len(r['text'])<=95 and '\n' not in r['text'] and r['mode']=='WIT' and not r['publication_approved'] for r in ROWS))
        self.assertTrue(all(r['fictional']==(r['category']=='fiction') for r in ROWS))
        self.assertEqual({r['cue'] for r in ROWS},{R.PRE,R.ROT,R.REC})
        self.assertTrue(all(k.startswith('technical_difficulties.') for k in C['cues']))
        self.assertFalse(C['default_enabled']);self.assertFalse(C['publication_approved'])
        led=json.loads((HERE/'facts/source-ledger.json').read_text())['sources']
        self.assertEqual({r['id'] for r in ROWS if r['category']=='facts'},{s['caption_id'] for s in led})
        self.assertTrue(all(s['url'].startswith('https://') and s['evidence_summary'] for s in led))
        self.assertEqual({r['source_id'] for r in ROWS if r['category']=='facts'},{s['source_id'] for s in led})

    def test_pre_one_shot_duplicate_and_flapping(self):
        l=R.new_ledger();self.assertEqual(cue(run(pre(),l)),R.PRE)
        self.assertIsNone(run(pre(),l));self.assertIsNone(run(pre(2,2000),l))
        self.assertEqual(cue(run(frame(3,3000),l)),R.ROT)
        self.assertIsNone(run(frame(4,4000,phase='recovering'),l))
        self.assertIsNone(run(pre(5,5000),l))
        self.assertIsNone(run(pre(6,6000,eid='episode-B'),l))
        self.assertIsNone(run(frame(7,7000,eid='episode-B'),l))
        self.assertEqual(cue(run(frame(8,17000),l)),R.ROT)

    def test_missed_pre_never_replayed(self):
        for changes in ({'immediate_frame_slot':False},{'no_fallback_delay':False},{'official_warning':True},{'guest':True}):
            with self.subTest(changes=changes):
                l=R.new_ledger();self.assertIsNone(run(pre(**changes),l));self.assertIsNone(run(pre(2,2000),l))
        l=R.new_ledger();run(frame(),l);self.assertIsNone(run(pre(2,2000),l))
        l=R.new_ledger();run(pre(),l,{**ALL,R.PRE:False});self.assertIsNone(run(pre(2,2000),l))

    def test_pin_and_dwell(self):
        l=R.new_ledger();a=run(frame(),l)
        self.assertEqual(a,run(frame(),l));self.assertEqual(a,run(frame(2,1000+R.DWELL_MS-1),l))
        b=run(frame(3,1000+R.DWELL_MS),l);self.assertNotEqual(a['id'],b['id'])
        self.assertEqual(b,run(frame(3,1000+R.DWELL_MS),l))

    def test_all_suppressions_clear_pinned_caption(self):
        for field in R.TRUE+R.FALSE:
            l=R.new_ledger();self.assertIsNotNone(run(frame(),l))
            bad=field not in R.TRUE
            self.assertIsNone(run(frame(2,2000,**{field:bad}),l),field)
            self.assertIsNone(l['current'],field)
        for bad in (None,{},frame(2,2000,phase='recovering'),frame(2,2000,scene='normal'),frame(2,2000,phase='stable_recovered')):
            l=R.new_ledger();run(frame(),l);self.assertIsNone(run(bad,l));self.assertIsNone(l['current'])

    def test_alert_preemption_cooldown_and_new_caption(self):
        l=R.new_ledger();a=run(frame(),l)
        self.assertIsNone(run(frame(2,2000,official_warning=True),l))
        self.assertIsNone(run(frame(3,2000+R.COOLDOWN_MS-1),l))
        b=run(frame(4,2000+R.COOLDOWN_MS),l);self.assertNotEqual(a['id'],b['id'])
        self.assertIsNone(run(frame(4,2000+R.COOLDOWN_MS,emergency_alert=True),l))

    def test_stable_recovery_once_and_rearm_new_episode(self):
        l=R.new_ledger();run(pre(),l);run(frame(2,2000),l)
        self.assertEqual(cue(run(recovered(3),l)),R.REC);self.assertIsNone(l['current'])
        self.assertIsNone(run(recovered(3),l));self.assertIsNone(run(recovered(4,33000),l))
        self.assertIsNone(run(frame(5,34000),l))
        self.assertEqual(cue(run(pre(6,35000,eid='episode-B'),l)),R.PRE)

    def test_recovery_missing_evidence_or_not_opted_in(self):
        for field,bad in [('stable_recovery_verified',False),('same_episode_recovery',False),('stable_recovery_ms',R.RECOVERY_MIN_MS-1),('recovery_event_id',''),('recovery_transition_seq',1),('normal_scene_restored',False),('recovery_transition',False)]:
            with self.subTest(field=field):
                l=R.new_ledger();run(frame(),l);self.assertIsNone(run(recovered(**{field:bad}),l));self.assertIsNone(l['current'])
        for cfg,flag in [({**ALL,R.REC:False},{}),(ALL,{'guest':True}),(ALL,{'official_warning':True}),(ALL,{'warning_test':True}),(ALL,{'priority_state_fresh':False})]:
            l=R.new_ledger();run(frame(),l);self.assertIsNone(run(recovered(**flag),l,cfg));self.assertIn('episode-A',l['closed']);self.assertIsNone(run(recovered(3,33000),l))

    def test_recovery_stops_even_when_scene_still_td(self):
        l=R.new_ledger();run(frame(),l)
        f=recovered(scene='technical_difficulties',technical_difficulties_visible=True,normal_scene_restored=False)
        self.assertIsNone(run(f,l));self.assertIsNone(l['current']);self.assertIn('episode-A',l['closed'])

    def test_no_repeat_full_approved_rotation_and_boundary(self):
        l=R.new_ledger();expected={r['id'] for r in ROWS if r['cue']==R.ROT};got=[]
        for i in range(len(expected)+1):
            row=run(frame(i+1,1000+i*R.DWELL_MS),l);self.assertIsNotNone(row);got.append(row['id'])
        self.assertEqual(set(got[:-1]),expected);self.assertEqual(len(set(got[:-1])),len(expected));self.assertNotEqual(got[-1],got[-2])

    def test_persistence_and_category_approval(self):
        l=R.new_ledger();a=run(frame(),l);l=json.loads(json.dumps(l));self.assertEqual(a,run(frame(),l))
        self.assertIsNone(run(frame(2,2000),l,{**ALL,'approved_categories':['facts']}))
        b=run(frame(3,14000),l,{**ALL,'approved_categories':['facts']});self.assertEqual(b['category'],'facts')
        self.assertIsNone(run(frame(4,15000),l,{**ALL,'approved_categories':'facts'}))

    def test_replayed_token_new_episode_and_rollback(self):
        l=R.new_ledger();run(pre(),l);run(frame(2,2000),l);run(recovered(3),l)
        self.assertIsNone(run(pre(4,33000,eid='episode-B',loss_event_id='loss-episode-A'),l))
        self.assertEqual(cue(run(pre(5,34000,eid='episode-B'),l)),R.PRE)
        self.assertIsNone(run(frame(4,33000,eid='episode-B'),l))
        self.assertIsNone(run(frame(6,1000,eid='episode-B'),l))

    def test_ledger_cap_fails_closed(self):
        l=R.new_ledger();l['closed']=['old-'+str(i) for i in range(R.MAX_EPISODES)]
        self.assertIsNone(run(frame(),l));self.assertIsNone(run(pre(),l))

    def test_all_categories_no_repeat_when_individually_enabled(self):
        for cat in R.CATEGORIES:
            l=R.new_ledger();cfg={**ALL,'approved_categories':[cat]};expected={r['id'] for r in ROWS if r['category']==cat};got=[]
            for i in range(len(expected)+1):
                r=run(frame(i+1,1000+i*R.DWELL_MS),l,cfg);self.assertIsNotNone(r);got.append(r['id'])
            self.assertEqual(set(got[:-1]),expected);self.assertNotEqual(got[-1],got[-2])

if __name__=='__main__':unittest.main(verbosity=2)
