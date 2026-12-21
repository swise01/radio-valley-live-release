"""Synthetic LAN peer on a loopback-only HTTP listener; no real LAN or upstream."""
import base64
import http.client
from contextlib import contextmanager
from email.message import Message
from io import BytesIO
import ipaddress
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tree'/'windows'))
from server import App, Handler
from http.server import ThreadingHTTPServer

class FixtureHandler(Handler):
    def setup(self):
        self.client_address=(self.server.fixture_peer,self.client_address[1])
        super().setup()

class OpenWallboardTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=App(self.tmp.name,'fixture-owner-password-long','',None,False,owned_relay_allowed=False)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler)
        self.server.app=self.app; self.server.role='viewer';self.server.single_wallboard=True
        self.server.standard_tv=True;self.server.open_tv=True;self.server.addon_tv=False;self.server.wallboard_tls=False
        self.server.fixture_peer='192.168.253.31';self.server.private_tv_subnet=ipaddress.IPv4Network('192.168.253.0/24')
        self.server.wallboard_authority='192.168.253.10:'+str(self.server.server_port)
        self.runner=Thread(target=self.server.serve_forever,daemon=True);self.runner.start()
        art=Path(self.tmp.name)/'artwork';art.mkdir(exist_ok=True)
        self.art=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j0fkAAAAASUVORK5CYII=')
        (art/'fixture.png').write_bytes(self.art)
        self.app.sources.read=lambda _: {'calendar':{'events':[{'title':'fictional family event'}]},'work':{'events':[{'title':'fictional shift'}]}}
        snapshot=self.app.store.snapshot();s=snapshot['settings'];s['flags']['allowPrivate']=False;s['flags']['guestMode']=False;s['artwork']='fixture.png'
        for row in s['scenes']:
            if row['id'] in ('now','calendar','work'):row['enabled']=True
        self.assertTrue(self.app.store.update(snapshot['revision'],s,{'family_ical':'https://example.invalid/family.ics','work_ical':'https://example.invalid/work.ics'}))
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.runner.join();self.app.close_camera_relay();self.tmp.cleanup()
    def request(self,path,headers=None,method='GET'):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            c.request(method,path,headers={'Host':self.server.wallboard_authority,**(headers or {})});r=c.getresponse();return r.status,r.read(),dict(r.headers)
        finally:c.close()
    def guest(self,on):
        d=self.app.store.snapshot();s=d['settings'];s['flags']['guestMode']=on;self.assertTrue(self.app.store.update(d['revision'],s,{}))
    def test_trusted_scope_home_and_guest(self):
        status,body,headers=self.request('/',{'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'})
        self.assertEqual(status,200);self.assertNotIn('WWW-Authenticate',headers)
        status,body,_=self.request('/api/viewer');self.assertEqual(status,200);home=json.loads(body)
        self.assertFalse(home['wallboardGuest']);self.assertIn('fictional family event',body.decode());self.assertIn('fictional shift',body.decode());self.assertNotIn('example.invalid',body.decode());self.assertEqual(home['artwork'],'/household/artwork');self.assertEqual(self.request('/household/artwork')[1],self.art)
        status,_,headers=self.request('/household/');self.assertEqual(status,303);self.assertEqual(headers['Location'],'/')
        self.guest(True)
        for path in ('/api/viewer?guest=false','/household/api/viewer?mode=household'):
            status,body,_=self.request(path,{'Authorization':'Basic '+base64.b64encode(b'household:legacy').decode()});self.assertEqual(status,200);self.assertTrue(json.loads(body)['wallboardGuest']);self.assertNotIn('fictional family event',body.decode());self.assertNotIn('fictional shift',body.decode());self.assertIsNone(json.loads(body)['artwork'])
        for path in ('/household/artwork','/household/camera/camera_1','/household/roborock/map','/api/settings','/settings.json','/artwork'):
            self.assertEqual(self.request(path)[0],404,path)
        self.assertEqual(self.request('/api/settings',method='POST')[0],405)
        self.guest(False);self.assertEqual(self.request('/household/artwork')[1],self.art)
        self.assertFalse(self.app.store.snapshot()['settings']['flags']['allowPrivate'])
    def test_configured_camera_transport_and_guest_revocation(self):
        snapshot=self.app.store.snapshot();settings=snapshot['settings']
        next(row for row in settings['scenes'] if row['id']=='cameras')['enabled']=True
        self.assertTrue(self.app.store.update(snapshot['revision'],settings,{}))
        calls=[]
        class Video(BytesIO):
            status=200
            headers=Message()
        Video.headers['Content-Type']='video/mp4'
        @contextmanager
        def source(slot):
            calls.append(slot)
            yield Video(b'fictional-mp4')
        self.app.owned_relay.desired=lambda slot:slot==1
        self.app.owned_relay.managed_slots=lambda:{1}
        self.app.owned_relay.video_from_managed=source
        revision=self.app.store.snapshot()['revision']
        self.assertTrue(self.app.camera_client_active(revision,None,True))
        status,body,_=self.request('/household/camera/camera_1')
        self.assertEqual((status,body),(200,b'fictional-mp4'));self.assertEqual(calls,[1])
        self.guest(True)
        self.assertFalse(self.app.camera_client_active(revision,None,True))
        self.assertEqual(self.request('/household/camera/camera_1')[0],404)
        self.assertEqual(calls,[1])

    def test_scope_denies_unsafe_peers_or_headers(self):
        for headers in ({'Host':'untrusted.invalid'},{'Origin':'https://untrusted.invalid'},{'X-Forwarded-For':'192.168.253.31'},{'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'cors','Sec-Fetch-Dest':'empty'}):
            self.assertEqual(self.request('/api/viewer',headers)[0],403)
        self.server.fixture_peer='192.168.254.31';self.assertEqual(self.request('/')[0],403);self.assertEqual(self.request('/api/viewer')[0],403)
    def test_retired_bookmarks_and_read_only_startup(self):
        status,body,headers=self.request('/')
        self.assertEqual(status,200);self.assertIn(b'id="guest" type="checkbox" checked disabled',body)
        for guest in (False,True):
            self.guest(guest)
            for path,target in (('/household','/'),('/household/','/'),('/household/guest','/'),('/household/guest/','/'),('/display','/#'),('/display/','/#')):
                status,_,headers=self.request(path,{'Cookie':'rvl_display=legacy','Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'})
                self.assertEqual(status,303);self.assertEqual(headers['Location'],target);self.assertNotIn('WWW-Authenticate',headers)
            self.assertEqual(json.loads(self.request('/api/viewer')[1])['wallboardGuest'],guest)
            self.assertEqual(self.request('/display/api/viewer')[0],404)
            self.assertEqual(self.request('/display/pair',method='POST')[0],405)
        self.server.fixture_peer='192.168.254.31'
        self.assertEqual(self.request('/display/')[0],403)
    def test_standard_nonopen_listener_remains_guest(self):
        self.server.open_tv=False
        self.assertTrue(json.loads(self.request('/api/viewer')[1])['wallboardGuest'])
        self.assertEqual(self.request('/household/')[0],303)
        self.assertTrue(json.loads(self.request('/household/api/viewer')[1])['wallboardGuest'])
        self.assertEqual(self.request('/household/artwork')[0],404)
    def test_other_listeners_keep_guest_boundary(self):
        self.server.open_tv=False;self.server.standard_tv=False
        self.assertTrue(json.loads(self.request('/api/viewer')[1])['wallboardGuest']);self.assertEqual(self.request('/household/api/viewer')[0],404)

if __name__=='__main__':unittest.main()
