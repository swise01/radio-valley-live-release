"""Owner-local fixture: save in the browser, restart both listeners, read the viewer."""
import json
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parent
PASSWORD = secrets.token_urlsafe(24)
FIXTURE = 'https://calendar.example.invalid/fixture-write-only.ics'
HA_FIXTURE='https://ha.example.invalid'
HA_PASSWORD='synthetic-fixture-token'


def response_fixture(url, limit, token=''):
    assert url==HA_FIXTURE+'/api/states/sensor.example_outside' and token==HA_PASSWORD
    return json.dumps({'state':'58.4','last_updated':datetime.now(timezone.utc).isoformat(),
                       'attributes':{'unit_of_measurement':'°F'}}).encode()


def nws_fixture(url, identification):
    assert identification=='installer@example.invalid'
    now=datetime.now(timezone.utc)
    import weather
    origin=weather.ORIGIN
    if url.startswith(origin+'/points/'):
        return {'properties':{'forecast':origin+'/fixture/forecast','observationStations':origin+'/fixture/stations'}}
    if url==origin+'/fixture/forecast':
        return {'properties':{'periods':[{'endTime':(now+timedelta(hours=10)).isoformat(),
                'temperature':64,'temperatureUnit':'F','name':'Today','shortForecast':'Sample weather forecast'}]}}
    if url==origin+'/fixture/stations':
        return {'features':[{'properties':{'stationIdentifier':'TEST'},'geometry':{'type':'Point','coordinates':[-90,39]}}]}
    if url==origin+'/stations/TEST/observations/latest':
        return {'properties':{'timestamp':now.isoformat(),'temperature':{'value':18,'unitCode':'wmoUnit:degC'}}}
    if url.startswith(origin+'/alerts/active?'):
        assert 'point=' in url
        return {'features':[]}
    raise AssertionError('A fixture attempted an unexpected external call')


if '--synthetic-service' in sys.argv:
    sys.argv.remove('--synthetic-service')
    import server
    import sources
    import weather
    sources.bounded=response_fixture
    weather.api=nws_fixture
    server.serve()
    sys.exit()



def start(data, *, synthetic=False):
    command=[sys.executable,str(Path(__file__)),'--synthetic-service'] if synthetic else [sys.executable,str(ROOT/'server.py')]
    child = subprocess.Popen(
        command+['--data', data, '--viewer-port', '0', '--admin-port', '0'],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={**os.environ,'RVL_ADMIN_PASSWORD':PASSWORD},
    )
    status = child.stdout.readline().split()
    assert status, child.stderr.read()
    return child, 'http://127.0.0.1:'+status[2].rstrip(';'), 'http://'+status[-1]


def read(url):
    with urlopen(url, timeout=4) as response:
        return response.read().decode()


def denied(url, code):
    try:
        read(url)
    except HTTPError as error:
        assert error.code == code, (url,error.code)
    else:
        raise AssertionError('Private route was served')


with tempfile.TemporaryDirectory(prefix='rvl-connected-fixture-') as data, sync_playwright() as p:
    cache = Path.home()/'.cache/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-linux64/chrome-headless-shell'
    browser = p.chromium.launch(executable_path=os.environ.get('RVL_TEST_CHROMIUM') or
                             (str(cache) if cache.is_file() else None), args=['--no-sandbox'])
    child, viewer, admin = start(data)
    try:
        denied(admin+'/api/settings',401)
        static=browser.new_page()
        outside_requests=[]
        static.on('request',lambda request: outside_requests.append(request.url) if request.url.startswith(('http:','https:')) else None)
        static.goto((ROOT/'viewer/demo.html').as_uri())
        static.locator('#scene').select_option('calendar')
        expect(static.get_by_text('All day',exact=True)).to_be_visible()
        expect(static.get_by_text('Sample calendar',exact=True)).to_be_visible()
        static.get_by_label('Scenario').select_option('offline')
        expect(static.get_by_text('Please stand by',exact=True)).to_be_visible()
        assert not outside_requests
        static.close()
        denied(viewer+'/api/settings',404)
        context=browser.new_context(http_credentials={'username':'admin','password':PASSWORD})
        page=context.new_page()
        page.goto(admin)
        expect(page.get_by_role('button',name='Save settings')).to_be_enabled()
        page.get_by_label('Station name').fill('Fictional Valley Dispatch')
        page.get_by_role('button',name='Move Weather up').click()
        page.locator('#weather-headline').fill('Valley Futurecast')
        page.get_by_label('Welcome wording').fill('A fictional hometown broadcast.')
        page.get_by_role('button',name='Preview changes').click()
        expect(page.locator('#preview-station')).to_contain_text('fictional hometown')
        page.locator('#weather-seconds').fill('24')
        page.get_by_label('Family iCal or webcal URL',exact=True).fill(FIXTURE)
        page.get_by_role('button',name='Save settings').click()
        expect(page.locator('#status')).to_have_text('Settings saved.')
        expect(page.get_by_label('Family iCal or webcal URL',exact=True)).to_have_value('')
        assert FIXTURE not in page.evaluate("fetch('/api/settings').then(r=>r.text())")
        context.close()
    finally:
        child.terminate()
        child.wait(timeout=5)
    child, viewer, admin = start(data,synthetic=True)
    try:
        page=browser.new_page()
        page.goto(viewer)
        expect(page.locator('#station')).to_have_text('Fictional Valley Dispatch')
        expect(page.locator('#scene-title')).to_have_text('Valley Futurecast')
        snapshot=json.loads(read(viewer+'/api/viewer'))
        assert snapshot['scenes'][0]==dict(id='weather',title='Weather',headline='Valley Futurecast',seconds=24,enabled=True)
        assert not snapshot['privateAllowed'] and not snapshot['cameras']
        assert FIXTURE not in json.dumps(snapshot) and 'ha_url' not in snapshot and 'mapping' not in snapshot
        assert not (Path(data)/'settings.json').stat().st_mode & 0o077
        control=browser.new_context(http_credentials={'username':'admin','password':PASSWORD}).new_page()
        control.goto(admin)
        control.get_by_role('button',name='Test warning').click()
        expect(page.locator('#notice-title')).to_have_text('Sample weather warning')
        expect(page.locator('#notice-text')).to_contain_text('TEST ONLY')
        control.get_by_role('button',name='Stop test').click()
        expect(page.locator('#notice')).to_be_hidden()
        expect(page.locator('#scene-title')).to_have_text('Valley Futurecast')
        control.get_by_label('Data setup').select_option('ha')
        control.get_by_label('HTTPS origin').fill(HA_FIXTURE)
        control.get_by_label('Access token',exact=True).fill(HA_PASSWORD)
        control.locator('#outside').fill('sensor.example_outside')
        control.get_by_label('Latitude',exact=True).fill('39')
        control.get_by_label('Longitude',exact=True).fill('-90')
        control.get_by_role('button',name='Confirm point').click()
        control.get_by_label('NWS API contact').fill('installer@example.invalid')
        control.get_by_label('Enable NWS point forecasts and official alerts').check()
        control.get_by_role('button',name='Save settings').click()
        expect(control.locator('#status')).to_have_text('Settings saved.')
        expect(page.get_by_text('Home Assistant outside sensor',exact=True)).to_be_visible(timeout=12000)
        expect(page.get_by_text('Sample weather forecast',exact=True)).to_be_visible()
        control.locator('#tempSource').select_option('nws')
        control.get_by_role('button',name='Save settings').click()
        expect(page.get_by_text('Nearby NWS station TEST',exact=True)).to_be_visible(timeout=12000)
        assert 'installer@example.invalid' not in read(viewer+'/api/viewer')
    finally:
        child.terminate()
        child.wait(timeout=5)
        browser.close()
print('Standalone and offline sample, saved restart, NWS/HA fixture selection and redaction passed.')
