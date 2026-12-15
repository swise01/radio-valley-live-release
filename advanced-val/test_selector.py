import json
from pathlib import Path
import unittest
from selector import BANK, GUARDS, load_config, pick, climate_action_frame

class AdvancedTests(unittest.TestCase):
    def test_every_cue_and_guards(self):
        for key,contract in BANK.items():
            conf={'enabled':True,'approved_cues':[key]}
            facts=dict.fromkeys(('fresh','verified','eligible','mapping_confirmed','publication_approved','scene_eligible',*contract['required_true']),True)
            facts.update(dict.fromkeys(GUARDS,False));facts.update(event=contract['target'],observed_at=1000,max_age_seconds=60)
            self.assertIn(pick(conf,contract['scene'],key,facts,1020,'v1'),contract['lines'])
            for guard in GUARDS:
                self.assertIsNone(pick(conf,contract['scene'],key,facts|{guard:True},1020,'v1'))
                missing=facts.copy();missing.pop(guard);self.assertIsNone(pick(conf,contract['scene'],key,missing,1020,'v1'))
            self.assertIsNone(pick(conf,contract['scene'],key,facts,1061,'v1'))
            self.assertIsNone(pick(conf,contract['scene'],key,facts|{'event':'unknown'},1020,'v1'))
            self.assertIsNone(pick(conf,'wrong',key,facts,1020,'v1'))
    def test_opt_in(self):
        row=json.loads(Path('fixture.example.json').read_text());off=load_config('config.example.json')
        self.assertIsNone(pick(off,**row)); self.assertIsNotNone(pick({'enabled':True,'approved_cues':[row['cue']]},**row))

    def test_ha_shaped_action(self):
        import datetime
        t=1000
        state={'state':'cool','attributes':{'hvac_action':'cooling'},'last_reported':datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()}
        row=json.loads(Path('fixture.example.json').read_text()); cfg={'enabled':True,'approved_cues':[row['cue']]}
        gates=row['facts']; frame=climate_action_frame(state,gates,now=1030,max_age_seconds=60)
        self.assertIsNotNone(pick(cfg,'comfort',row['cue'],frame,1030,'visit'))
        for bad in (state|{'state':'unavailable'},state|{'attributes':{'hvac_action':'idle'}},state|{'attributes':{'hvac_action':'cool'}}):
            self.assertIsNone(climate_action_frame(bad,gates,now=1030,max_age_seconds=60))
        self.assertIsNone(climate_action_frame(state,gates,now=1061,max_age_seconds=60))

if __name__=='__main__':unittest.main()
