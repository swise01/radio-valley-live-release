import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from copy import deepcopy
from unittest.mock import patch
from device_profiles import FixtureAdapter, Registry, PreviewStore, offer, public_plan, preview_val_evidence, value, ROBOT, TEMP_FIELDS
from device_fixtures import fixture, handle_preview
from settings import Store
from ha_signin import SignIn

def reg(scenario='mixed'):
    return Registry(FixtureAdapter(fixture(scenario)))

def selection(r, profile, device=None):
    return next((c for c in r.choices(profile) if device is None or c['device']==device))

def field(plan,key):
    return next(f for f in plan['fields'] if f['key']==key)

class ProfileTests(unittest.TestCase):
    def test_single_and_multiple_exact_identity(self):
        r=reg('single')
        self.assertEqual(len(r.choices('roborock')),1)
        p=offer(r,'roborock',selection(r,'roborock'))
        self.assertEqual(p['dock'],'dock_a')
        self.assertEqual(field(p,'progress')['reading']['value'],38)
        self.assertIs(field(p,'charging')['reading']['value'],False)
        r=reg()
        self.assertEqual(len(r.choices('roborock')),2)
        self.assertEqual(len(set(d['label'] for d in r.choices('roborock'))),2)
        p=offer(r,'roborock',selection(r,'roborock','robot_b'))
        self.assertEqual(p['dock'],'dock_b')
        self.assertIsNone(r.by_device['dock_b']['via_device_id'])
        self.assertTrue(r.dock_link('robot_b','dock_b'))
        self.assertNotIn('dock_a',str(p['docks']))
        self.assertNotIn('robot_a',str(p['fields']))
        with self.assertRaises(ValueError):
            offer(r,'roborock',selection(r,'roborock','robot_b'),'dock_a')

    def test_unlinked_dock_choice_no_dock(self):
        r=reg('ambiguous_dock')
        s=selection(r,'roborock','robot_a')
        p=offer(r,'roborock',s)
        self.assertEqual(p['dockStatus'],'Needs choice')
        self.assertIsNone(field(p,'drying')['reading'])
        self.assertEqual({d['id'] for d in p['docks']},{'dock_a','dock_c'})
        q=offer(r,'roborock',s,'dock_c')
        self.assertEqual(q['dock'],'dock_c')
        r=reg('no_dock')
        p=offer(r,'roborock',selection(r,'roborock'))
        self.assertEqual(p['dockStatus'],'Optional not available')
        self.assertIsNone(field(p,'clean_empty')['reading'])

    def test_rename_stable_and_manual_skip(self):
        r=reg()
        s=selection(r,'roborock','robot_a')
        p=offer(r,'roborock',s,overrides={'battery':'skip','progress':'robot_a:sensor:clean_percent'})
        renamed=reg('renamed')
        q=offer(renamed,'roborock',selection(renamed,'roborock','robot_a'),previous=p)
        self.assertIsNone(field(q,'battery')['reading'])
        self.assertEqual(field(q,'progress')['entity'],'sensor.fixture_new_progress_name')
        self.assertTrue(q['bindings']['progress']['locked'])
        self.assertEqual(q['bindings']['progress']['identity'],p['bindings']['progress']['identity'])
        with self.assertRaises(ValueError):
            offer(r,'roborock',s,overrides={'progress':'robot_b:sensor:clean_percent'})
        d=fixture()
        next(e for e in d['config/entity_registry/list'] if e['id']=='robot_a:sensor:clean_percent')['disabled_by']='user'
        disabled=Registry(FixtureAdapter(d))
        q=offer(disabled,'roborock',selection(disabled,'roborock','robot_a'),previous=p)
        self.assertIsNone(field(q,'progress')['reading'])
        self.assertEqual(q['bindings']['progress']['identity'],p['bindings']['progress']['identity'])

    def test_tempest_scope_and_mapping(self):
        r=reg()
        self.assertEqual(len(r.choices('tempest')),3)
        self.assertEqual(len(set(x['label'] for x in r.choices('tempest'))),3)
        a=offer(r,'tempest',selection(r,'tempest','tempest_a_local'))
        b=offer(r,'tempest',selection(r,'tempest','tempest_b_local'))
        c=offer(r,'tempest',selection(r,'tempest','tempest_a_cloud'))
        self.assertEqual(field(a,'temperature')['reading']['value'],63)
        self.assertEqual(field(b,'temperature')['reading']['value'],76)
        self.assertEqual(field(c,'temperature')['reading']['value'],64)
        self.assertEqual(field(a,'rain_minute')['reading']['value'],0)
        self.assertIsNone(field(a,'rain_day')['reading'])
        self.assertIsNone(field(c,'station_pressure')['reading'])
        self.assertEqual(field(c,'rain_day')['reading']['value'],.25)
        self.assertEqual(field(a,'solar')['reading']['unit'],'W/m²')
        self.assertIsNone(field(a,'feels')['reading'])
        q=offer(r,'tempest',selection(r,'tempest','tempest_a_local'),manual={'outside':'sensor.existing_manual'})
        self.assertTrue(field(q,'temperature')['manualKept'])
        self.assertIsNone(field(q,'temperature')['reading'])
        self.assertNotIn('existing_manual',str(public_plan(q)))
        with self.assertRaises(ValueError):
            offer(r,'tempest',selection(r,'tempest','tempest_a_local'),overrides={'humidity':'tempest_a_cloud:sensor:relative_humidity'})

    def test_duplicate_entities_no_name_heuristic(self):
        d=fixture()
        e=deepcopy(next(e for e in d['config/entity_registry/list'] if e['id']=='robot_a:sensor:clean_percent'))
        e['entity_id']='sensor.fixture_another_progress';e['id']='fixture_progress2';e['unique_id']='fixture_unique_progress2'
        d['config/entity_registry/list'].append(e)
        r=Registry(FixtureAdapter(d))
        p=offer(r,'roborock',selection(r,'roborock','robot_a'))
        self.assertEqual(field(p,'progress')['status'],'Needs choice')
        self.assertIsNone(field(p,'progress')['reading'])
        q=offer(r,'roborock',selection(r,'roborock','robot_a'),overrides={'progress':'robot_a:sensor:clean_percent'})
        self.assertEqual(field(q,'progress')['reading']['value'],38)
        # A friendly-name collision without the integration platform is irrelevant.
        d['config/entity_registry/list'].append(deepcopy(e))
        with self.assertRaises(ValueError): Registry(FixtureAdapter(d))

    def test_read_allowlist_and_denial_no_fallback(self):
        for s in ('denied','disconnected'):
            a=FixtureAdapter(fixture(s))
            with self.assertRaises(PermissionError): Registry(a)
            self.assertEqual(a.calls,['config/device_registry/list'])
        with self.assertRaises(ValueError): FixtureAdapter(fixture()).read('call_service')
        r=reg()
        p=offer(r,'roborock',selection(r,'roborock','robot_a'))
        other=reg('other_account')
        with self.assertRaises(ValueError):
            offer(other,'roborock',selection(other,'roborock','robot_a'),previous=p)

    def test_units_and_freshness_and_no_map(self):
        r=reg();p=offer(r,'roborock',selection(r,'roborock','robot_a'))
        for key in ('solution_empty','error','filter','map'):
            self.assertIsNone(field(p,key)['reading'])
        self.assertNotIn('entity_picture',str(public_plan(p)))
        now=datetime.now(timezone.utc)
        row={'state':'0','attributes':{'unit_of_measurement':'%'},'last_updated':now.isoformat()}
        self.assertEqual(value(ROBOT['progress'],row,now)['value'],0)
        for raw in ('nan','inf','101','unknown','unavailable'):
            row['state']=raw
            self.assertIsNone(value(ROBOT['progress'],row,now))
        row['state']='30';row['attributes']['unit_of_measurement']='kg'
        self.assertIsNone(value(ROBOT['progress'],row,now))
        row['attributes']['unit_of_measurement']='%';row['last_updated']=(now-timedelta(hours=1)).isoformat()
        self.assertIsNone(value(ROBOT['progress'],row,now))
        facts=preview_val_evidence(p,enabled=True,guest=False,alert=False)
        self.assertEqual(set(facts),{'activity','battery','charging','progress'})
        for enabled,guest,alert in [(False,False,False),(True,True,False),(True,False,True)]:
            self.assertEqual(preview_val_evidence(p,enabled=enabled,guest=guest,alert=alert),{})
        self.assertEqual(preview_val_evidence(p,enabled=True,guest=False,alert=False,now=now+timedelta(hours=1)),{})

    def test_persistent_preview_plan_and_exact_existing_config(self):
        with tempfile.TemporaryDirectory() as d:
            real=Store(d);s=real.snapshot()['settings'];s['mapping']['outside']='sensor.existing_manual';s['val']['enabled']=False
            s['weather']['firstPointAutoEnable']=False
            self.assertTrue(real.update(0,s,{}))
            before=real.path.read_bytes()
            p=PreviewStore(Path(d)/'device-preview.json')
            r=reg(); selected=selection(r,'tempest','tempest_a_local')
            payload={'profile':'tempest','scenario':'mixed','selection':selected,'action':'save','overrides':{'humidity':'skip'}}
            handle_preview(p,payload,s['mapping'])
            restart=PreviewStore(Path(d)/'device-preview.json')
            self.assertEqual(restart.path.stat().st_mode & 0o777,0o600)
            result=handle_preview(restart,{'profile':'tempest','action':'plan','scenario':'renamed','selection':selected},s['mapping'])
            self.assertTrue(field(result,'temperature')['manualKept'])
            self.assertIsNone(field(result,'humidity')['reading'])
            self.assertEqual(real.path.read_bytes(),before)
            self.assertEqual(Store(d).snapshot(),real.snapshot())
            other=handle_preview(restart,{'profile':'tempest','action':'discover','scenario':'other_account'},s['mapping'])
            self.assertIsNone(other['saved']);self.assertFalse(other['savedAccountMatches'])
            for scenario in ('denied','disconnected'):
                with self.assertRaises(PermissionError):
                    handle_preview(restart,{'profile':'tempest','action':'discover','scenario':scenario},s['mapping'])
            self.assertEqual(real.path.read_bytes(),before)

    def test_existing_auth_rejects_forged_state_and_revision(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d);s=store.snapshot()['settings'];s['useHomeAssistant']=True;s['ha_url']='https://ha.example.invalid';store.update(0,s,{})
            sign=SignIn(store)
            cookie,target=sign.begin(s['ha_url'])
            from urllib.parse import urlsplit,parse_qs
            query=parse_qs(urlsplit(target).query)
            self.assertEqual(query['client_id'],['http://127.0.0.1:8781/'])
            self.assertEqual(query['code_challenge_method'],['S256'])
            with patch('ha_signin.post',side_effect=AssertionError('Unexpected network call')):
                self.assertFalse(sign.finish('A'*43,query['state'][0],'fixture_code'))
                self.assertFalse(sign.finish(cookie,'A'*43,'fixture_code'))
                s['brand']='Changed';store.update(1,s,{})
                self.assertFalse(sign.finish(cookie,query['state'][0],'fixture_code'))
            self.assertFalse(sign.connection)

    def test_existing_signin_stub_refresh_revoke_origin_binding(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d);s=store.snapshot()['settings'];s['useHomeAssistant']=True;s['ha_url']='https://ha.example.invalid';store.update(0,s,{})
            sign=SignIn(store);cookie,target=sign.begin(s['ha_url'])
            from urllib.parse import urlsplit,parse_qs
            q=parse_qs(urlsplit(target).query)
            calls=[]
            def exchange(origin,path,**fields):
                self.assertEqual(origin,'https://ha.example.invalid')
                calls.append((path,fields.get('grant_type')))
                if path=='/auth/revoke': return None
                if fields['grant_type']=='authorization_code':
                    self.assertTrue(fields['code_verifier'])
                    return dict(access_token='fixture_access',refresh_token='fixture_refresh',token_type='Bearer',expires_in=60)
                return dict(access_token='fixture_refreshed',token_type='Bearer',expires_in=60)
            with patch('ha_signin.post',side_effect=exchange):
                self.assertTrue(sign.finish(cookie,q['state'][0],'fixture_code'))
                self.assertFalse(sign.finish(cookie,q['state'][0],'fixture_code'))
                self.assertEqual(sign.file.stat().st_mode & 0o777,0o600)
                self.assertEqual(sign.token(s)[0],'fixture_access')
                other={**s,'ha_url':'https://other.example.invalid'}
                self.assertEqual(sign.status(other['ha_url']),'origin-changed')
                self.assertEqual(sign.token(other)[0],'')
                sign.expires=0
                self.assertEqual(sign.token(s)[0],'fixture_refreshed')
                self.assertTrue(sign.disconnect())
                self.assertEqual(sign.token(s)[0],'')
                self.assertEqual(calls,[('/auth/token','authorization_code'),('/auth/token','refresh_token'),('/auth/revoke',None)])

if __name__=='__main__': unittest.main()
