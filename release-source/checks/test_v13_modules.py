"""Exercise v1.3 settings migration and private module projection on every platform."""
import os
import pathlib
import subprocess
import sys
import unittest

TREE=pathlib.Path(__file__).resolve().parents[1]/'tree'
PLATFORMS=('windows','linux','pi','radio_valley_live/app')
FIXTURE=r"""
import copy,json,tempfile
from pathlib import Path
from settings import DEFAULT,Store,cleaned,layout_document,import_layout
from server import App
ids={'domestic':'a'*32,'printer':'b'*32,'infrastructure':'c'*32}
with tempfile.TemporaryDirectory() as tmp:
    old=copy.deepcopy(DEFAULT);old['revision']=7
    for key in ('displayMotion','seasonalTheme','printerVisibility','printerActivityCard'):
        old['settings'].pop(key)
    old['settings']['scenes']=[x for x in old['settings']['scenes'] if x['id'] not in ids]
    for key in ids:old['settings']['pageCopy'].pop(key)
    path=Path(tmp)/'settings.json';path.write_text(json.dumps(old));path.chmod(0o600)
    store=Store(tmp);d=store.snapshot();s=d['settings']
    assert d['revision']==7 and s['displayMotion']=='system' and s['seasonalTheme']=='off'
    assert all(not x['enabled'] for x in s['scenes'] if x['id'] in ids)
    for key in ('displayMotion','seasonalTheme','printerVisibility','printerActivityCard'):
        invalid=copy.deepcopy(s);invalid[key]=42
        try:cleaned(invalid,d['secrets'])
        except ValueError:pass
        else:raise AssertionError(key)
    oldlayout=layout_document(s)
    for key in ('displayMotion','seasonalTheme'):oldlayout['layout'].pop(key)
    oldlayout['layout']['scenes']=old['settings']['scenes']
    oldlayout['layout']['pageCopy']=old['settings']['pageCopy']
    assert import_layout(oldlayout,s,d['secrets'])['seasonalTheme']=='off'
    s['flags']['allowPrivate']=True;s['useHomeAssistant']=True;s['ha_url']='https://example.invalid'
    s['displayMotion']='reduced';s['seasonalTheme']='auto'
    s['printerActivityCard']=ids['printer']
    for row in s['scenes']:row['enabled']=row['id'] in (*ids,'now')
    for name,cid in ids.items():
        s['customCards'].append(dict(id=cid,scene=name,title='Fixture '+name,entity='sensor.fixture_'+name,
            mode='status',width='normal',enabled=True,guest=True))
    assert store.update(d['revision'],s,{'ha_token':'fictional-token'})
    assert not any(row['guest'] for row in store.snapshot()['settings']['customCards'])
    app=App(tmp,'fixture-owner-password','fixture-viewer-password',None,False,owned_relay_allowed=False)
    # No real upstream connections. Fixture results are sanitized as the normal source adapter would output.
    raw={cid:dict(id=cid,label='Fixture '+name,value='Printing' if name=='printer' else 'Ready',status='Live reading',source='Home Assistant') for name,cid in ids.items()}
    app.sources.read=lambda _: {'custom_cards':copy.deepcopy(raw)}
    app.weather.poll=lambda _: {'enabled':False}
    def get(**kwargs):
        return app.report(kwargs.pop('guest',False),**kwargs)
    def scene_ids(report):return {row['id'] for row in report['scenes']}
    def absent(report):
        assert not (scene_ids(report)&set(ids)),report['scenes']
        assert not(set(report['customCards'])&set(ids)),report['customCards']
        assert 'fictional-token' not in json.dumps(report)
    normal=get(single=True,scoped=True,private_view=True)
    assert set(ids)<=scene_ids(normal),normal
    assert set(ids)<=set(normal['customCards'])
    assert normal['displayMotion']=='reduced' and normal['seasonalTheme']=='auto'
    raw[ids['printer']]['value']='Idle'
    assert 'printer' not in scene_ids(get(single=True,scoped=True,private_view=True))
    raw[ids['printer']]['value']='Printing';raw[ids['printer']]['status']='No fresh reading'
    assert 'printer' not in scene_ids(get(single=True,scoped=True,private_view=True))
    raw[ids['printer']]['status']='Live reading'
    for options in (dict(guest=True),dict(single=True,scoped=False,private_view=False),dict(sample=True,preview=True),dict(display=True)):
        absent(get(**options))
    snap=app.store.snapshot();s=snap['settings'];s['printerVisibility']='configured'
    raw[ids['printer']]['value']='Idle'
    assert app.store.update(snap['revision'],s,{})
    assert 'printer' in scene_ids(get(single=True,scoped=True,private_view=True))
    snap=app.store.snapshot();s=snap['settings'];s['flags']['guestMode']=True
    assert app.store.update(snap['revision'],s,{})
    absent(get(single=True,scoped=True,private_view=True))
    app.close_camera_relay()
print('module migration, validation, status gate, and privacy passed')
"""
class Modules(unittest.TestCase):
    def test_platforms(self):
        for platform in PLATFORMS:
            with self.subTest(platform=platform):
                r=subprocess.run([sys.executable,'-c',FIXTURE],cwd=TREE/platform,capture_output=True,text=True,timeout=20)
                self.assertEqual(r.returncode,0,r.stderr+r.stdout)
if __name__=='__main__':unittest.main()
