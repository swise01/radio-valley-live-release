import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen, Request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PASS='fictional-preview-only-password'

def read(url, *, auth=False, data=None, csrf=None, origin=None):
    headers={}
    if auth: headers['Authorization']='Basic '+base64.b64encode(('admin:'+PASS).encode()).decode()
    if data is not None:
        headers['Content-Type']='application/json'
        if csrf: headers['X-RVL-CSRF']=csrf
        if origin: headers['Origin']=origin
    try:
        with urlopen(Request(url, data=json.dumps(data).encode() if data is not None else None,headers=headers),timeout=6) as response:
            return response.status,json.loads(response.read())
    except HTTPError as e:
        code=e.code;e.close();return code,None

class PreviewHTTP(unittest.TestCase):
    def start(self,data,preview):
        args=[sys.executable,str(ROOT/'server.py'),'--data',data,'--viewer-port','0','--admin-port','0']
        if preview: args.append('--device-preview')
        child=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env={**os.environ,'RVL_ADMIN_PASSWORD':PASS})
        line=child.stdout.readline().split()
        if not line:
            child.terminate()
            raise AssertionError(child.stderr.read())
        return child,'http://'+line[-1],'http://127.0.0.1:'+line[2].rstrip(';')

    def test_actual_standalone_flag_auth_and_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            child,admin,viewer=self.start(folder,False)
            try:
                self.assertFalse(read(admin+'/api/settings',auth=True)[1]['devicePreview'])
                self.assertEqual(read(admin+'/api/device-preview',auth=True,data={},csrf=read(admin+'/api/settings',auth=True)[1]['csrf'],origin=admin)[0],404)
            finally: child.terminate();child.wait(); child.stdout and child.stdout.close(); child.stderr and child.stderr.close()
            child,admin,viewer=self.start(folder,True)
            try:
                self.assertEqual(read(admin+'/api/settings')[0],401)
                _,settings=read(admin+'/api/settings',auth=True)
                self.assertTrue(settings['devicePreview'])
                self.assertNotIn('secrets',settings)
                from copy import deepcopy
                candidate=deepcopy(settings['settings'])
                candidate.update(useHomeAssistant=True,ha_url='https://fixture.invalid')
                attempted={'revision':settings['revision'],'settings':candidate,'secrets':{'ha_token':'fictional-token'}}
                self.assertEqual(read(admin+'/api/settings',auth=True,data=attempted,csrf=settings['csrf'],origin=admin)[0],403)
                self.assertEqual(read(admin+'/api/geocode-address',auth=True,data={'address':'Fictional'},csrf=settings['csrf'],origin=admin)[0],403)

                req={'action':'discover','profile':'roborock','scenario':'single'}
                self.assertEqual(read(admin+'/api/device-preview',auth=True,data=req,origin=admin)[0],403)
                self.assertEqual(read(admin+'/api/device-preview',auth=True,data=req,csrf=settings['csrf'],origin='https://evil.invalid')[0],403)
                self.assertEqual(read(viewer+'/api/device-preview',data=req,csrf=settings['csrf'],origin=viewer)[0],405)
                self.assertEqual(read(viewer+'/api/device-preview')[0],404)
                status,d=read(admin+'/api/device-preview',auth=True,data=req,csrf=settings['csrf'],origin=admin)
                self.assertEqual(status,200);self.assertEqual(len(d['devices']),1)
                req.update(action='save',selection=d['devices'][0],overrides={'battery':'skip'})
                status,result=read(admin+'/api/device-preview',auth=True,data=req,csrf=settings['csrf'],origin=admin)
                self.assertEqual(status,200)
                self.assertNotIn('bindings',result)
                report=read(viewer+'/api/viewer')[1]
                self.assertNotIn('device-preview',str(report));self.assertNotIn('robot_a',str(report));self.assertNotIn('Sample room',str(report))
                self.assertFalse((Path(folder)/'settings.json').exists())
                self.assertTrue((Path(folder)/'device-preview.json').exists())
            finally: child.terminate();child.wait(); child.stdout and child.stdout.close(); child.stderr and child.stderr.close()
            child,admin,viewer=self.start(folder,True)
            try:
                _,settings=read(admin+'/api/settings',auth=True)
                req.update(action='plan',overrides={})
                status,result=read(admin+'/api/device-preview',auth=True,data=req,csrf=settings['csrf'],origin=admin)
                self.assertEqual(status,200)
                self.assertEqual(next(x for x in result['fields'] if x['key']=='battery')['selected'],'skip')
            finally: child.terminate();child.wait(); child.stdout and child.stdout.close(); child.stderr and child.stderr.close()

    def test_actual_ingress_fixture_route(self):
        # Use the shipping local gateway and simulated ingress header, never a live Supervisor.
        import socket
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        child=subprocess.Popen([sys.executable,str(ROOT/'preview_gateway.py'),'--device-preview','--port',str(port)])
        base=f'http://127.0.0.1:{port}/api/hassio_ingress/localpreview01'
        try:
            from time import sleep
            for _ in range(30):
                try: status,settings=read(base+'/api/settings');break
                except OSError: sleep(.1)
            else: self.fail('Ingress preview never started')
            self.assertEqual(status,200); self.assertTrue(settings['devicePreview'])
            self.assertIsNone(settings['haSignIn'])
            req={'action':'discover','profile':'tempest','scenario':'mixed'}
            self.assertEqual(read(base+'/api/device-preview',data=req)[0],403)
            status,found=read(base+'/api/device-preview',data=req,csrf=settings['csrf'])
            self.assertEqual(status,200);self.assertEqual(len(found['devices']),3)
            req.update(action='save',selection=found['devices'][1])
            status,result=read(base+'/api/device-preview',data=req,csrf=settings['csrf'])
            self.assertEqual(status,200);self.assertEqual(result['profile'],'tempest')
            before=read(base+'/api/settings')[1]
            self.assertEqual(before['settings'],settings['settings'])
            report=read(base+'/preview/api/viewer?sample=1')[1]
            self.assertNotIn('tempest_a',str(report));self.assertNotIn('devicePreview',report)
            req.update(action='discover',scenario='denied')
            self.assertEqual(read(base+'/api/device-preview',data=req,csrf=settings['csrf'])[0],403)
        finally: child.terminate();child.wait(); child.stdout and child.stdout.close(); child.stderr and child.stderr.close()

if __name__=='__main__':unittest.main()
