import json
import os
from pathlib import Path
import tempfile
from copy import deepcopy
import unittest
from unittest.mock import patch

import ha_discovery as ha
from settings import DEFAULT, STATION_METRICS, Store

NOW_STATES={'outside':('air_temperature','Air Temperature','temperature','°F','66.4'),
            'weather_humidity':('humidity','Humidity','humidity','%','56'),
            'weather_wind':('wind_speed','Wind Speed','wind_speed','mph','7.5'),
            'weather_gust':('wind_gust','Wind Gust','wind_speed','mph','13'),
            'weather_rain_today':('rain_today','Rain Today','precipitation','in','0.2'),
            'weather_pressure':('barometric_pressure','Barometric Pressure','atmospheric_pressure','hPa','1009'),
            'weather_uv':('uv_index','UV Index','','','3')}


def make_inventory():
    rows=[];entries=[]
    for slot,(slug,name,klass,unit,value) in NOW_STATES.items():
        entity='sensor.tempest_'+slug
        rows.append({'entity_id':entity,'attributes':{'friendly_name':name,'device_class':klass,'unit_of_measurement':unit,
                     'secret_ignored':'fixture private marker'},'state':value})
        entries.append({'ei':entity,'di':'d1','pl':'weatherflow','ai':None})
    rows.extend([
        {'entity_id':'sensor.cloud_temperature','attributes':{'friendly_name':'Temperature','device_class':'temperature','unit_of_measurement':'°F'},'state':'80'},
        {'entity_id':'sensor.unrelated_dummy','attributes':{'friendly_name':'Unrelated endpoint'},'state':'SHOULD NOT LEAK'},
        {'entity_id':'person.someone','state':'PRIVATE PERSON'},
    ])
    entries.extend([{'ei':'sensor.cloud_temperature','di':'d1','pl':'weatherflow_cloud'},
                    {'ei':'sensor.registry_only','di':'d2','pl':'weatherflow'}])
    return rows,{'entities':entries},[{'id':'d1','name':'Tempest Station','area_id':'a1'},{'id':'d2','name':'Private registry orphan'}],[{'area_id':'a1','name':'Outside'}]


class FakeSocket:
    def __init__(self,views):self.views=iter(views);self.sent=[]
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def recv(self,timeout):return json.dumps(next(self.views))
    def send(self,data):self.sent.append(json.loads(data))


class DiscoveryTests(unittest.TestCase):
    def test_seven_suggestions_separate_local_and_cloud(self):
        result=ha._group_inventory(*make_inventory(),{'indoor':'sensor.renamed'})
        self.assertEqual(result['status'],'ready')
        self.assertEqual([g['provider'] for g in result['groups']],['weatherflow','weatherflow_cloud'])
        local=result['groups'][0]
        self.assertEqual(local['room'],'Outside')
        self.assertEqual(set(local['suggestions']),set(STATION_METRICS))
        self.assertEqual(result['missing'],['indoor'])
        serialized=json.dumps(result)
        for private in ('SHOULD NOT LEAK','PRIVATE PERSON','fixture private marker','Private registry orphan','registry_only'):
            self.assertNotIn(private,serialized)
    def test_unavailable_ambiguous_and_lifetime_rain_not_guessed(self):
        rows,registry,de,ar=make_inventory()
        rows[0]['state']='unavailable'
        old=deepcopy(rows[3]);old['entity_id']='sensor.maximum_wind_gust';rows.append(old)
        registry['entities'].append({'ei':old['entity_id'],'di':'d1','pl':'weatherflow'})
        rows[4]['attributes']['friendly_name']='Lifetime Rain';rows[4]['entity_id']='sensor.lifetime_rain'
        registry['entities'][4]['ei']=rows[4]['entity_id']
        local=ha._group_inventory(rows,registry,de,ar,{})['groups'][0]
        for slot in ('outside','weather_gust','weather_rain_today'):
            self.assertNotIn(slot,local['suggestions'])
        self.assertTrue(any(x['id']==rows[0]['entity_id'] and not x['available'] for x in local['entities']))
    def test_states_only_and_connection_error_are_distinct(self):
        rows,*_=make_inventory()
        s={'useHomeAssistant':True,'ha_url':'https://fixture.invalid','mapping':{}}
        with patch.object(ha,'_websocket_inventory',side_effect=PermissionError):
            result=ha.discover(s,'dummy',fallback=lambda *_:rows)
            self.assertEqual(result['status'],'states_only')
            self.assertEqual(result['groups'][0]['suggestions'],{})
            def fail(*_):raise OSError()
            self.assertEqual(ha.discover(s,'dummy',fallback=fail)['status'],'unavailable')
        self.assertEqual(ha.discover(s,'',fallback=lambda *_:self.fail())['status'],'not_connected')
    def test_only_read_commands_and_strict_origin(self):
        def response(id,result):return {'type':'result','id':id,'success':True,'result':result}
        rows,reg,dev,areas=make_inventory()
        sock=FakeSocket([{'type':'auth_required'},{'type':'auth_ok'},response(1,rows),response(2,reg),response(3,dev),response(4,areas)])
        def transport(url,**options):
            self.assertEqual(url,'wss://ha.example.invalid:8123/api/websocket')
            self.assertIsNone(options['proxy'])
            return sock
        self.assertEqual(ha._websocket_inventory('https://ha.example.invalid:8123','only-fixture',connector=transport),(rows,reg,dev,areas))
        self.assertEqual([x['type'] for x in sock.sent],['auth','get_states','config/entity_registry/list_for_display','config/device_registry/list','config/area_registry/list'])
        for origin in ('http://ha.example.invalid','https://name@ha.example.invalid','https://ha.example.invalid/other'):
            with self.assertRaises(ValueError):ha._websocket_inventory(origin,'x',connector=transport)
    def test_denied_registry_preserves_readable_states(self):
        rows,*_=make_inventory()
        sock=FakeSocket([{'type':'auth_required'},{'type':'auth_ok'},{'type':'result','id':1,'success':True,'result':rows},
                         {'type':'result','id':2,'success':False,'error':{'code':'unauthorized'}}])
        self.assertEqual(ha._websocket_inventory('https://ha.example.invalid','x',connector=lambda *_,**kw:sock),(rows,None,None,None))
    def test_existing_mapping_loads_without_erasing_values(self):
        before=deepcopy(DEFAULT)
        for key in STATION_METRICS[1:]:before['settings']['mapping'].pop(key)
        before['settings']['mapping']['outside']='sensor.keep_me'
        before['settings']['weatherGraphics']='animated'
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            path.write_text(json.dumps(before),encoding='utf-8');os.chmod(path,0o600)
            state=Store(directory).snapshot()
            self.assertEqual(state['settings']['mapping']['outside'],'sensor.keep_me')
            self.assertEqual(state['settings']['weatherGraphics'],'animated')
            self.assertTrue(all(state['settings']['mapping'][k]=='' for k in STATION_METRICS[1:]))
            settings=state['settings'];settings['mapping']['weather_wind']='sensor.wind'
            self.assertTrue(Store(directory).update(0,settings,{}))
            raw=json.loads(path.read_text())
            self.assertEqual(set(raw['settings']['mapping']),{'outside','indoor','demand','energy','runtime','charge'})
            self.assertEqual(raw['stationMapping']['weather_wind'],'sensor.wind')
            self.assertEqual(Store(directory).snapshot()['settings']['mapping']['weather_wind'],'sensor.wind')



if __name__=='__main__':unittest.main()
