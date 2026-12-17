from unittest import TestCase
from unittest.mock import patch
from example import run
import weather


class NWSTest(TestCase):
    def test_point_and_active_alert_use_pinned_origin_with_no_browser(self):
        meta = {'properties': {'forecast': 'https://api.weather.gov/gridpoints/XYZ/1,2/forecast',
                               'observationStations': 'https://api.weather.gov/gridpoints/XYZ/1,2/stations',
                               'timeZone': 'America/Chicago'}}
        def mock_get(url, identity):
            self.assertTrue(url.startswith('https://api.weather.gov/'))
            self.assertEqual(identity, 'example.invalid')
            if '/points/' in url:
                self.assertTrue(url.endswith('/35.0000,-97.0000'))
                return meta
            if '/alerts/active?' in url:
                self.assertIn('point=35.0000%2C-97.0000', url)
                return {'features': []}
            raise OSError('synthetic data source unavailable')
        with patch.object(weather, 'api', side_effect=mock_get):
            result = run(35, -97, 'example.invalid')
        self.assertEqual(result['alerts'], {'status': 'live', 'value': []})
        self.assertEqual(result['forecast'], {'status': 'unknown', 'value': None})

    def test_bad_point_is_not_sent(self):
        with patch.object(weather, 'api') as api:
            with self.assertRaises(ValueError):
                run(91, -97, 'example.invalid')
            api.assert_not_called()

    def test_request_rejects_off_origin(self):
        with self.assertRaises(ValueError):
            weather.api('https://example.invalid/not-nws', 'example.invalid')
