"""Local synthetic HA event endpoint and public projection regression, all four targets."""
import pathlib,subprocess,sys,unittest
TREE=pathlib.Path(__file__).resolve().parents[1]/'tree'
PLATFORMS=('windows','linux','pi','radio_valley_live/app')
FIXTURE=r"""
import base64,copy,hashlib,json,socket,struct,tempfile,threading,time
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from settings import DEFAULT
from fast_events import FastFeed,configured_fields,overlay,connect_socket,websocket_module
from server import App
now=lambda:datetime.now(timezone.utc).isoformat()
doc=copy.deepcopy(DEFAULT);doc['revision']=42
settings=doc['settings'];settings['useHomeAssistant']=True;settings['flags']['allowPrivate']=True
for s in settings['scenes']:s['enabled']=s['id'] in ('now','power')
settings['mapping']['demand']='sensor.fixture_demand';settings['mapping']['current']='sensor.fixture_current'
cid='a'*32
settings['customCards']=[dict(id=cid,scene='power',title='Fixture circuit',entity='sensor.fixture_circuit',mode='number',width='normal',enabled=True,guest=False,powerCircuit=True)]
assert configured_fields(settings)=={'demand':'sensor.fixture_demand','current':'sensor.fixture_current','card:'+cid:'sensor.fixture_circuit'}
assert websocket_module().__version__=='1.9.0'
def row(e,v,u,t=None):
 return {'entity_id':e,'state':str(v),'attributes':{'unit_of_measurement':u,'friendly_name':'never public'},'last_reported':t or now()}
def evt(e,r,t=None):
 return {'type':'event','id':1,'event':{'event_type':'state_changed','time_fired':t or now(),'data':{'entity_id':e,'new_state':r}}}
def readn(c,n):
 b=b''
 while len(b)<n:
  q=c.recv(n-len(b))
  if not q:raise EOFError()
  b+=q
 return b
def read_frame(c):
 a,b=readn(c,2);n=b&127
 if n==126:n=struct.unpack('!H',readn(c,2))[0]
 elif n==127:n=struct.unpack('!Q',readn(c,8))[0]
 mask=readn(c,4) if b&128 else None
 p=readn(c,n)
 if mask:p=bytes(x^mask[i%4] for i,x in enumerate(p))
 return json.loads(p)
def send_frame(c,value):
 p=json.dumps(value,separators=(',',':')).encode()
 c.sendall(bytes([0x81,len(p)])+p if len(p)<126 else bytes([0x81,126])+struct.pack('!H',len(p))+p)
def handshake(c):
 r=b''
 while not r.endswith(b'\r\n\r\n'):r+=readn(c,1)
 h={k.split(b':',1)[0].lower():k.split(b':',1)[1].strip() for k in r.split(b'\r\n')[1:] if b':' in k}
 assert b'/api/websocket' in r and b'authorization:' not in r.lower()
 accept=base64.b64encode(hashlib.sha1(h[b'sec-websocket-key']+b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest())
 c.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+accept+b'\r\n\r\n')
listen=socket.socket();listen.bind(('127.0.0.1',0));listen.listen(1)
settings['ha_url']='http://127.0.0.1:'+str(listen.getsockname()[1]);doc['secrets']['ha_token']='fixture-token'
ready=threading.Event();go=threading.Event();done=threading.Event();fail=[]
def fixture():
 try:
  c,_=listen.accept();c.settimeout(6)
  with c:
   handshake(c);send_frame(c,{'type':'auth_required'})
   assert read_frame(c)=={'type':'auth','access_token':'fixture-token'}
   send_frame(c,{'type':'auth_ok'})
   assert read_frame(c)=={'id':1,'type':'subscribe_events','event_type':'state_changed'}
   send_frame(c,{'type':'result','id':1,'success':True,'result':None});ready.set();assert go.wait(5)
   send_frame(c,evt('sensor.unmapped',row('sensor.unmapped',123,'W')))
   send_frame(c,evt('sensor.fixture_demand',row('sensor.fixture_demand',0,'W')))
   send_frame(c,evt('sensor.fixture_current',row('sensor.fixture_current',1500,'mA')))
   send_frame(c,evt('sensor.fixture_circuit',row('sensor.fixture_circuit',432,'W')))
   done.wait(5)
 except Exception as e:fail.append(type(e).__name__)
 finally:listen.close()
threading.Thread(target=fixture,daemon=True).start()
feed=FastFeed()
feed.configure(42,42,settings,'fixture-token')
assert ready.wait(5)
deadline=time.monotonic()+2
while feed.cursor(42) is None and time.monotonic()<deadline:time.sleep(.01)
cursor=feed.cursor(42);assert cursor
go.set();started=time.monotonic()
changed=feed.wait(42,cursor['boot'],cursor['sequence'],timeout=2)
assert changed['sequence']>cursor['sequence'] and time.monotonic()-started<1
deadline=time.monotonic()+2
while time.monotonic()<deadline:
 snapshot=feed.current(42,42)
 if snapshot and len(snapshot[1])==3:break
 time.sleep(.01)
assert snapshot and set(snapshot[1])=={'sensor.fixture_demand','sensor.fixture_current','sensor.fixture_circuit'}
assert 'friendly_name' not in repr(snapshot)
base={'power':[['Demand','100 W','Home Assistant'],['Measured current (A sensor)','99 A','Home Assistant']],
      'now':[['Demand','100 W','Home Assistant']],'_instant_at':{'demand':time.time()-5,'current':time.time()-5},
      'custom_cards':{}}
projected,c=overlay(doc,base,snapshot)
assert ['Demand','0 W','Home Assistant'] in projected['power']
assert ['Demand','0 W','Home Assistant'] in projected['now']
assert ['Measured current (A sensor)','1.5 A','Home Assistant'] in projected['power']
assert projected['custom_cards'][cid]['value']=='432'
assert base['power'][0][1]=='100 W'
# An older event must not replace a newer ordinary REST observation.
newbase=copy.deepcopy(base);newbase['_instant_at']['demand']=time.time()+1
assert overlay(doc,newbase,snapshot)[0]['power'][0][1]=='100 W'
# Explicit unavailable transition removes the stale card, not zero-filling.
g=feed.generation
feed.event(g,evt('sensor.fixture_demand',row('sensor.fixture_demand','unavailable','W')))
projected,_=overlay(doc,base,feed.current(42,42))
assert not any(x[0]=='Demand' for x in projected['power'])
feed.reset();assert feed.cursor(42) is None and feed.current(42,42) is None
feed.close();done.set();assert not fail,fail
# HTTP DNS answers must all be private, never connect to an unapproved IP.
with patch('fast_events.socket.getaddrinfo',return_value=[(0,0,0,'',('10.1.2.3',8123)),(0,0,0,'',('8.8.8.8',8123))]),patch('fast_events.socket.create_connection') as dial:
 try:connect_socket('ws://fixture.invalid:8123/api/websocket')
 except ValueError:pass
 else:raise AssertionError('public DNS accepted')
 dial.assert_not_called()
# Ordinary guest projection never configures or receives fast metadata.
with tempfile.TemporaryDirectory() as tmp:
 app=App(tmp,'owner-fixture','viewer-fixture',None,False,owned_relay_allowed=False)
 d=app.store.snapshot();d['settings'].update(settings)
 assert app.store.update(d['revision'],d['settings'],{'ha_token':'fixture-token'})
 app.sources.read=lambda _:base
 app.sources.ready=lambda _:True
 app.weather.poll=lambda _: {'enabled':False}
 with patch.object(app.fast_feed,'configure') as config:
  a=app.report(True,single=True,scoped=True)
  assert 'instantPower' not in a and not config.called
  a=app.report(False,sample=True,preview=True)
  assert 'instantPower' not in a and not config.called
  a=app.report(False,display=True)
  assert 'instantPower' not in a and not config.called
 # Real loopback HTTP authorization and after-wait privacy revocation.
 from http.server import ThreadingHTTPServer
 from http.client import HTTPConnection
 from server import Handler
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
 srv.app=app;srv.role='viewer';srv.single_wallboard=False
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 cookie='rvl_household='+app.open_session('')
 endpoint='/household/api/viewer-events?boot='+'a'*32+'&since=0'
 def request(path=endpoint,headers=None):
  c=HTTPConnection('127.0.0.1',srv.server_port,timeout=5)
  try:
   c.request('GET',path,headers=headers or {});res=c.getresponse()
   return res.status,json.loads(res.read())
  finally:c.close()
 try:
  with patch.object(app.fast_feed,'wait',return_value={'boot':'a'*32,'sequence':1}) as wait:
   assert request()[0]==403 and not wait.called
   assert request(headers={'Cookie':cookie,'Sec-Fetch-Site':'cross-site'})[0]==403 and not wait.called
   assert request(path='/household/api/viewer-events?boot=bad&since=0',headers={'Cookie':cookie})[0]==400 and not wait.called
   status,value=request(headers={'Cookie':cookie,'Sec-Fetch-Site':'same-origin'})
   assert status==200 and value=={'boot':'a'*32,'sequence':1}
   assert wait.call_args.kwargs['timeout']==2
  def revoke(*args,**kwargs):
   current=app.store.snapshot();current['settings']['flags']['guestMode']=True
   assert app.store.update(current['revision'],current['settings'],{})
   return {'boot':'a'*32,'sequence':2}
  with patch.object(app.fast_feed,'wait',side_effect=revoke):
   assert request(headers={'Cookie':cookie})[0]==403
 finally:
  srv.shutdown();srv.server_close()
 app.fast_feed.close();app.close_camera_relay()
print('event handshake, immediate bounded wake, projection, zero, freshness, real HTTP authorization/revocation, DNS fail-closed passed')
"""
class FastEvents(unittest.TestCase):
 def test_platforms(self):
  for platform in PLATFORMS:
   with self.subTest(platform=platform):
    result=subprocess.run([sys.executable,'-c',FIXTURE],cwd=TREE/platform,capture_output=True,text=True,timeout=25)
    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
if __name__=='__main__':unittest.main()
