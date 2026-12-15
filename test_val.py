import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from server import App
from settings import DEFAULT, Store
from val import SCENE_EVENTS, captions, evidence

ORDINARY={'now','power','comfort','weather'}

class ValTests(unittest.TestCase):
    def setUp(self):
        self.settings=deepcopy(DEFAULT['settings'])
        self.weather={'enabled':True,'coverage':'verified','alerts':{'status':'live','value':[]},
                      'forecast':{'status':'live','value':[{'source':'NWS point forecast','value':68,'unit':'°F'}]}}

    def test_bank(self):
        bank=json.loads(Path('val-bank.json').read_text())['events']
        self.assertEqual(set(bank),set(SCENE_EVENTS.values()))
        self.assertEqual(sum(map(len,bank.values())),65)
        self.assertEqual(len({r['id'] for rows in bank.values() for r in rows}),65)
        self.assertTrue(all(len(r['text'])<=95 for rows in bank.values() for r in rows))

    def test_no_mapping_and_sample(self):
        self.assertEqual(set(evidence(self.settings,{},{})),ORDINARY|{'backup'})
        self.settings['flags']['sampleReadings']=False
        self.assertEqual(evidence(self.settings,{},{}),dict.fromkeys(ORDINARY,'neutral'))
        self.settings['useHomeAssistant']=True
        for payload in ({},{'power':[['Demand','unknown','Home Assistant']]},{'power':[['Demand','1 kW','Home Assistant']]},None):
            self.assertEqual(evidence(self.settings,payload,{}),dict.fromkeys(ORDINARY,'neutral'))
        self.assertEqual(set(evidence(self.settings,{}, {},sample=True)),ORDINARY|{'backup'})

    def test_alert_and_forecast(self):
        self.settings['weather']['enabled']=True
        self.settings['useHomeAssistant']=True
        self.assertEqual(set(evidence(self.settings,{},self.weather)),ORDINARY)
        for changes in ({'alerts':{'status':'live','value':[{'tier':'watch'}]}}, {'alerts':{'status':'stale','value':[]}}, {'coverage':'unknown'}):
            self.assertEqual(evidence(self.settings,{},self.weather|changes),{})
        for bad in ({'status':'stale','value':[]},{'status':'live','value':[{'value':'rain'}]},{}):
            self.assertEqual(set(evidence(self.settings,{},self.weather|{'forecast':bad})),ORDINARY-{'weather'})

    def test_switches(self):
        ready=evidence(self.settings,{},{}); self.settings['val']['scenes']['weather']=False
        self.assertEqual(set(captions(self.settings,SCENE_EVENTS,ready)),(ORDINARY|{'backup'})-{'weather'})
        self.settings['val']['enabled']=False
        self.assertEqual(captions(self.settings,SCENE_EVENTS,ready),{})

    def test_upgrade_restart(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);root.chmod(0o700);old=deepcopy(DEFAULT);del old['settings']['val']['scenes']['backup'];old['settings']['val']['scenes']['weather']=False
            path=root/'settings.json';path.write_text(json.dumps(old));path.chmod(0o600)
            store=Store(root);settings=store.snapshot()['settings'];self.assertTrue(settings['val']['scenes']['backup']);self.assertFalse(settings['val']['scenes']['weather'])
            self.assertTrue(store.update(0,settings,{}));self.assertFalse(Store(root).snapshot()['settings']['val']['scenes']['weather'])

    def test_shared_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);root.chmod(0o700);app=App(root,'','',None,False)
            self.assertEqual(set(app.report(True)['val']),ORDINARY|{'backup'})
            app.stage('warning');self.assertEqual(app.report(True)['val'],{});app.stage('normal')
            settings=app.store.snapshot()['settings'];settings['useHomeAssistant']=True;settings['flags']['sampleReadings']=False
            self.assertTrue(app.store.update(0,settings,{}));app.sources.read=lambda _: {};app.weather.poll=lambda _: {'enabled':False}
            self.assertEqual(set(app.report(True)['val']),ORDINARY)
            self.assertNotIn('calendar',app.report(True)['val'])
            self.assertEqual(set(app.report(True,sample=True)['val']),ORDINARY|{'backup'})

if __name__=='__main__':unittest.main()
