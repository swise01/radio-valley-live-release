"""Setting migration and public weather data for optional graphics."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from settings import DEFAULT, Store, cleaned, import_layout, layout_document
from weather import forecast, nearby_observation


class WeatherGraphicsTests(unittest.TestCase):
    def test_default_and_existing_file_and_roundtrip(self):
        original = deepcopy(DEFAULT)
        self.assertEqual(original['settings'].pop('weatherGraphics'), 'static')
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'settings.json'
            path.write_text(json.dumps(original))
            path.chmod(0o600)
            store = Store(temp)
            data = store.snapshot()
            self.assertEqual(data['settings']['weatherGraphics'], 'static')
            data['settings']['weatherGraphics'] = 'animated'
            self.assertTrue(store.update(0, data['settings'], {}))
            settings = Store(temp).snapshot()['settings']
            layout = layout_document(settings)
            self.assertEqual(layout['layout'].pop('weatherGraphics'), 'animated')
            self.assertEqual(import_layout(layout, settings, data['secrets'])['weatherGraphics'], 'animated')
            with self.assertRaises(ValueError):
                cleaned(settings | {'weatherGraphics': 'unexpected'}, data['secrets'])

    def test_forecast_type_and_expiry_are_provider_metadata(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        expires = (now + timedelta(hours=5)).isoformat()
        rows = forecast({'properties': {'periods': [
            {'endTime': expires, 'temperatureUnit': 'F', 'temperature': 24,
             'name': 'Tonight', 'shortForecast': 'Freezing Rain', 'isDaytime': False},
            {'endTime': expires, 'temperatureUnit': 'F', 'temperature': 38,
             'name': 'Tomorrow', 'shortForecast': 'Cloudy'},
        ]}}, now)
        self.assertEqual([row['daytime'] for row in rows], [False, None])
        self.assertEqual(rows[0]['status'], 'Freezing Rain')
        self.assertEqual(rows[0]['validUntil'], expires)

    def test_station_condition_stays_with_its_actual_observation(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        def read(url):
            if url == 'stations':
                return {'features': [{'properties': {'stationIdentifier': 'TEST'},
                    'geometry': {'type': 'Point', 'coordinates': [-90, 39]}}]}
            return {'properties': {'timestamp': now.isoformat(), 'temperature': {
                'value': 18, 'unitCode': 'wmoUnit:degC'}, 'textDescription': 'Light Rain'}}
        row = nearby_observation({'longitude': -90, 'latitude': 39},
                                 {'observationStations': 'stations'}, read, now)
        self.assertEqual((row['condition'], row['at'], row['source']),
                         ('Light Rain', now.isoformat(), 'Nearby NWS station TEST'))


if __name__ == '__main__':
    unittest.main()
