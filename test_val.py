"""Public Val binding and switch tests."""
import json
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server import App
from settings import DEFAULT, Store
from val import SCENE_EVENTS, captions, evidence


class ValTests(unittest.TestCase):
    def setUp(self):
        self.settings = deepcopy(DEFAULT['settings'])
        self.live = {'now': [['Indoor', '70 °F', 'Home Assistant']],
                     'power': [['Demand', '1.8 kW', 'Home Assistant']],
                     'comfort': [['Indoor', '70 °F', 'Home Assistant']]}
        self.weather = {'enabled': True, 'coverage': 'verified',
                        'alerts': {'status': 'live', 'value': []},
                        'forecast': {'status': 'live', 'value': [
                            {'label': 'Today', 'value': 72, 'unit': '°F',
                             'source': 'NWS point forecast', 'status': 'Clear'}]}}

    def test_reviewed_bank_schema(self):
        bank = json.loads(Path('val-bank.json').read_text())['events']
        self.assertEqual(set(bank), set(SCENE_EVENTS.values()))
        self.assertEqual(sum(map(len, bank.values())), 40)
        self.assertEqual(len({row['id'] for rows in bank.values() for row in rows}), 40)
        self.assertTrue(all(len(row['text']) <= 95 for rows in bank.values() for row in rows))

    def test_standalone_sample_and_ha_quiet_without_data(self):
        ready = evidence(self.settings, {}, {'enabled': False})
        self.assertEqual(set(ready), set(SCENE_EVENTS))
        self.assertTrue(all(value == 'sample' for value in ready.values()))
        self.settings['useHomeAssistant'] = True
        self.assertEqual(evidence(self.settings, {}, {'enabled': False}), {})
        self.assertEqual(evidence(self.settings, {}, {'enabled': False}, sample=True), ready)

    def test_live_scene_bindings_and_bad_cards(self):
        self.settings['useHomeAssistant'] = True
        self.assertEqual(set(evidence(self.settings, self.live, {'enabled': False})),
                         {'now', 'power', 'comfort'})
        broken = deepcopy(self.live)
        broken['power'] = [['Demand', 'unavailable', 'Sample data']]
        self.assertNotIn('power', evidence(self.settings, broken, {'enabled': False}))
        broken['power'] = [['Demand', 'unavailable', 'Home Assistant']]
        self.assertNotIn('power', evidence(self.settings, broken, {'enabled': False}))
        broken['power'] = [['Demand', '1.8 °F', 'Home Assistant']]
        self.assertNotIn('power', evidence(self.settings, broken, {'enabled': False}))
        broken['comfort'] = []
        self.assertNotIn('comfort', evidence(self.settings, broken, {'enabled': False}))

    def test_outside_only_now_requires_fresh_valid_reading(self):
        self.settings['useHomeAssistant'] = True
        row = {'value': 68.2, 'unit': '°F', 'source': 'Home Assistant outside sensor',
               'at': datetime.now(timezone.utc).isoformat()}
        self.assertEqual(evidence(self.settings, {}, {'enabled': False}, outside=row), {'now': 'live'})
        row['at'] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        self.assertEqual(evidence(self.settings, {}, {'enabled': False}, outside=row), {})
        row['at'] = datetime.now(timezone.utc).isoformat()
        row['source'] = 'Unknown source'
        self.assertEqual(evidence(self.settings, {}, {'enabled': False}, outside=row), {})

    def test_weather_requires_live_complete_official_context(self):
        self.settings['weather']['enabled'] = True
        self.settings['useHomeAssistant'] = True
        self.assertIn('weather', evidence(self.settings, self.live, self.weather))
        for change in ({'alerts': {'status': 'stale', 'value': []}},
                       {'alerts': {'status': 'live', 'value': [{'tier': 'watch'}]}},
                       {'coverage': 'unknown'},
                       {'forecast': {'status': 'stale', 'value': self.weather['forecast']['value']}},
                       {'forecast': {'status': 'live', 'value': [{'value': 'unknown'}]}}):
            weather = self.weather | change
            if 'alerts' in change:
                self.assertEqual(evidence(self.settings, self.live, weather), {})
            else:
                self.assertNotIn('weather', evidence(self.settings, self.live, weather))

    def test_switches_and_scene_isolation(self):
        ready = evidence(self.settings, {}, {'enabled': False})
        lines = captions(self.settings, SCENE_EVENTS, ready, '2026-12-14')
        self.assertEqual(set(lines), set(SCENE_EVENTS))
        self.assertEqual(lines, captions(self.settings, SCENE_EVENTS, ready, '2026-12-14'))
        self.settings['val']['scenes']['weather'] = False
        self.assertEqual(set(captions(self.settings, SCENE_EVENTS, ready)),
                         {'now', 'power', 'comfort'})
        self.settings['val']['enabled'] = False
        self.assertEqual(captions(self.settings, SCENE_EVENTS, ready), {})
        self.assertEqual(captions(self.settings, ['unknown'], {'unknown': 'live'}), {})

    def test_store_upgrade_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            old = deepcopy(DEFAULT)
            del old['settings']['val']
            path = root / 'settings.json'
            path.write_text(json.dumps(old))
            path.chmod(0o600)
            store = Store(root)
            self.assertTrue(store.snapshot()['settings']['val']['enabled'])
            settings = store.snapshot()['settings']
            settings['val']['scenes']['weather'] = False
            self.assertTrue(store.update(0, settings, {}))
            self.assertFalse(Store(root).snapshot()['settings']['val']['scenes']['weather'])

    def test_shared_report_standalone_and_ha(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            app = App(root, '', '', None, False)
            self.assertEqual(set(app.report(True)['val']), set(SCENE_EVENTS))
            self.assertNotIn('work', app.report(True)['val'])
            app.stage('warning')
            self.assertEqual(app.report(True)['val'], {})
            app.stage('normal')
            settings = app.store.snapshot()['settings']
            settings['useHomeAssistant'] = True
            self.assertTrue(app.store.update(0, settings, {}))
            app.sources.read = lambda _: self.live
            app.weather.poll = lambda _: {'enabled': False}
            self.assertEqual(set(app.report(True)['val']), {'now', 'power', 'comfort'})
            settings = app.store.snapshot()['settings']
            settings['weather'].update(enabled=True, latitude=39.0, longitude=-90.0)
            self.assertTrue(app.store.update(1, settings, {}))
            app.weather.poll = lambda _: self.weather | {'alerts': {'status': 'live', 'value': [
                {'event': 'Sample watch', 'tier': 'watch', 'expires': '2099-01-01T00:00:00+00:00'}]}}
            self.assertEqual(app.report(True)['val'], {})
            app.weather.poll = lambda _: self.weather
            self.assertEqual(set(app.report(True)['val']), {'now', 'power', 'comfort', 'weather'})
            app.sources.read = lambda _: {}
            self.assertEqual(set(app.report(True)['val']), {'weather'})
            app.weather.poll = lambda _: self.weather | {'forecast': {'status': 'stale', 'value': []}}
            self.assertEqual(app.report(True)['val'], {})
            self.assertEqual(set(app.report(True, sample=True)['val']), set(SCENE_EVENTS))


if __name__ == '__main__':
    unittest.main()
