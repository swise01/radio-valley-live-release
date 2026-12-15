"""Loopback owner preview of the HAOS app. No Supervisor or real source connection."""
from argparse import ArgumentParser
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import sys

ROOT=Path(__file__).resolve().parent
shared=ROOT/'radio_valley_live'/'app'
sys.path.insert(0,str(shared if shared.is_dir() else ROOT))
from server import App, Handler  # noqa: E402

PREFIX='/api/hassio_ingress/localpreview01'


class LoopbackGateway(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def proxy(self):
        if self.path=='/' and self.command=='GET':
            body=(f'<!doctype html><title>Local HAOS ingress preview</title><body style="margin:0">'
                  f'<header style="padding:10px;background:#142b47;color:white;font:16px system-ui">'
                  f'LOCAL PREVIEW · Simulated Supervisor ingress</header>'
                  f'<iframe src="{PREFIX}/" title="Radio Valley Live app" '
                  f'style="display:block;width:100%;height:calc(100vh - 42px);border:0"></iframe></body>').encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if not self.path.startswith(PREFIX+'/'):
            self.send_error(404)
            return
        length=int(self.headers.get('Content-Length','0'))
        if length>65536:
            self.send_error(413)
            return
        headers={'X-Ingress-Path':PREFIX}
        for key in ('Content-Type','X-RVL-CSRF','Origin'):
            if key in self.headers:
                headers[key]=self.headers[key]
        payload=self.rfile.read(length) if length else None
        conn=HTTPConnection('127.0.0.1',self.server.backend,timeout=5)
        try:
            conn.request(self.command,self.path.removeprefix(PREFIX),body=payload,headers=headers)
            with conn.getresponse() as upstream:
                body=upstream.read()
                self.send_response(upstream.status)
                for key,value in upstream.getheaders():
                    if key.lower() not in ('server','date','connection'):
                        self.send_header(key,value)
                self.end_headers()
                self.wfile.write(body)
        finally:
            conn.close()

    do_GET=proxy
    do_POST=proxy


def main():
    parser=ArgumentParser()
    parser.add_argument('--device-preview',action='store_true')
    parser.add_argument('--port',type=int,default=8791)
    args=parser.parse_args()
    with TemporaryDirectory(prefix='rvl-local-ingress-') as folder:
        app=App(Path(folder),'','',None,False)
        if args.device_preview:
            from device_profiles import PreviewStore
            app.device_preview=PreviewStore(app.store.directory/'device-preview.json')
        config=app.store.snapshot()['settings']
        config['customCards']=[
            {'id':'a'*32,'title':'Solar export','entity':'sensor.example_export','scene':'now',
             'mode':'number','width':'wide','enabled':True,'guest':False},
            {'id':'b'*32,'title':'Pump mode','entity':'binary_sensor.example_pump','scene':'now',
             'mode':'status','width':'normal','enabled':True,'guest':False},
        ]
        app.store.update(0,config,{})
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as backend, ThreadingHTTPServer(('127.0.0.1',args.port),LoopbackGateway) as gateway:
            backend.role='ingress'
            backend.gateway='127.0.0.1'
            backend.app=app
            gateway.backend=backend.server_port
            Thread(target=backend.serve_forever,daemon=True).start()
            try:
                gateway.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                backend.shutdown()
                app.sources.executor.shutdown(wait=False,cancel_futures=True)
                app.weather.work.shutdown(wait=False,cancel_futures=True)


if __name__=='__main__':
    main()
