"""Authenticated Admin-to-viewer identity integration through server.py."""
from base64 import b64encode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from settings import DEFAULT
from val import captions

PASSWORD = 'sandbox-fixture-password'
HOUSEHOLD_PASSWORD = 'sandbox-household-password'


@contextmanager
def server(root, data):
    cmd = [sys.executable, str(Path(root) / 'server.py'), '--data', data,
           '--viewer-port', '0', '--admin-port', '0', '--disable-ha-sign-in']
    env = os.environ | {'RVL_ADMIN_PASSWORD': PASSWORD, 'RVL_HOUSEHOLD_PASSWORD': HOUSEHOLD_PASSWORD}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env) as process:
        try:
            line = process.stdout.readline()
            ports = re.search(r'Viewer port (\d+); admin (127\.0\.0\.1:\d+)', line)
            if not ports:
                raise RuntimeError('Server did not report its loopback listeners')
            yield 'http://' + ports[2], 'http://127.0.0.1:' + ports[1]
        finally:
            process.terminate()
            process.wait(timeout=5)


def request(base, route, payload=None, csrf=None, authenticated=False, cookie=None):
    headers = {}
    if cookie:
        headers['Cookie'] = cookie
    if authenticated:
        headers['Authorization'] = 'Basic ' + b64encode(('admin:' + PASSWORD).encode()).decode()
    if payload is not None:
        headers.update({'Content-Type': 'application/json', 'X-RVL-CSRF': csrf, 'Origin': base})
    req = Request(base + route, json.dumps(payload).encode() if payload is not None else None, headers)
    with urlopen(req, timeout=5) as response:
        return json.load(response)


class StationIdentityTests(unittest.TestCase):
    def test_admin_to_viewer_with_fallback_and_rehearsal(self):
        root = Path(__file__).parent.resolve()
        with TemporaryDirectory() as data, server(root, data) as (admin, viewer):
            current = request(admin, '/api/settings', authenticated=True)
            csrf = current['csrf']
            settings = current['settings']
            payload = dict(revision=current['revision'], settings=settings, secrets={})
            initial = request(viewer, '/api/viewer')
            self.assertEqual((initial['brand'], initial['stationID'], initial['homeName']),
                             ('Radio Valley Live', '', ''))
            settings.update(stationID='WXYZ', homeName='Sample House',
                            valIdentityTemplate='<b>{stationID}</b>')
            with self.assertRaises(HTTPError) as error:
                request(admin, '/api/settings', payload, csrf, True)
            self.assertEqual(error.exception.code, 400)
            error.exception.close()
            settings['valIdentityTemplate'] = 'From {homeName}, you’re tuned to {stationID}.'
            request(admin, '/api/settings', payload, csrf, True)
            auth = 'Basic ' + b64encode(('household:' + HOUSEHOLD_PASSWORD).encode()).decode()
            with urlopen(Request(viewer+'/household/', headers={'Authorization':auth}), timeout=5) as response:
                cookie = response.headers['Set-Cookie'].split(';', 1)[0]
            guest = request(viewer, '/api/viewer')
            self.assertEqual((guest['stationID'], guest['homeName']), ('WXYZ', ''))
            self.assertNotEqual(guest['val']['now']['id'], 'scene_now-custom-identity')
            now = request(viewer, '/household/api/viewer', cookie=cookie)
            self.assertEqual((now['stationID'], now['homeName']), ('WXYZ', 'Sample House'))
            self.assertNotEqual(now['val']['now']['id'], 'scene_now-custom-identity')
            self.assertNotIn('valIdentityTemplate', now)
            exported = request(admin, '/api/layout', authenticated=True)
            self.assertTrue({'homeName', 'stationID', 'valIdentityTemplate'}.isdisjoint(exported['layout']))
            request(admin, '/api/rehearsal', {'kind': 'warning'}, csrf, True)
            self.assertEqual(request(viewer, '/household/api/viewer', cookie=cookie)['val'], {})
            request(admin, '/api/rehearsal', {'kind': 'normal'}, csrf, True)
            settings['homeName'] = ''
            payload['revision'] += 1
            request(admin, '/api/settings', payload, csrf, True)
            self.assertNotEqual(request(viewer, '/household/api/viewer', cookie=cookie)['val']['now']['id'], 'scene_now-custom-identity')
            # Exercise the preserved build only in an explicitly named scratch checkout.
            if rollback := os.environ.get('RVL_IDENTITY_TEST_ROLLBACK_DIR'):
                with server(rollback, data) as (_, old_viewer):
                    old = request(old_viewer, '/api/viewer')
                    self.assertEqual(old['brand'], 'Radio Valley Live')
                    self.assertNotIn('stationID', old)

    def test_custom_val_is_live_only_and_missing_values_fall_back(self):
        settings = DEFAULT['settings'] | dict(stationID='WXYZ', homeName='Sample House',
            valIdentityTemplate='From {homeName}, you’re tuned to {stationID}.')
        live = captions(settings, ['now'], {'now': 'live'})
        self.assertEqual(live['now']['text'], 'From Sample House, you’re tuned to WXYZ.')
        for change, state in (({}, 'sample'), ({'homeName': ''}, 'live'),
                              ({'valIdentityTemplate': '{homeName}' * 9}, 'live')):
            self.assertNotEqual(captions(settings | change, ['now'], {'now': state})['now']['id'],
                                'scene_now-custom-identity')
