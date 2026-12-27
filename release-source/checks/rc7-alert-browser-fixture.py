import sys,os,time,struct,socket,json,tempfile,threading
from pathlib import Path
from datetime import datetime,timezone,timedelta
platform=os.environ.get('RVL_FIXTURE_PLATFORM','windows')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tree'/platform))
from server import App,Handler
from http.server import ThreadingHTTPServer
from racing_receiver import parse_packet
tmp=tempfile.TemporaryDirectory()
app=App(tmp.name,'fixture-owner-password-long','',None,False,owned_relay_allowed=False)
app.sources.read=lambda _: {}
weather_state={'mode':'normal'}
def weather(point):
    mode=weather_state['mode']
    now=datetime.now(timezone.utc)
    alerts=[]
    if mode in ('advisory','watch','warning'):
        event={'advisory':'Dense Fog Advisory','watch':'Tornado Watch','warning':'Tornado Warning'}[mode]
        alerts=[dict(event=event,tier=mode,presentation=mode,
            expires=(now+timedelta(hours=1)).isoformat(),sent=(now-timedelta(minutes=5)).isoformat(),area='Fictional District',
            headline='Fictional demonstration for Valley District',instruction='Simulation only. No action is required.',description='This is a fictional alert to demonstrate how the wallboard presents official warnings.')]
    forecast=[dict(label='Today',value='Rain',status='Synthetic fixture')]
    days=[dict(label='Today' if i==0 else 'Day '+str(i+1),high=61+i,low=42-i,dayText=('Rain','Cloudy','Sunny','Mostly sunny','Showers','Partly cloudy','Sunny')[i],nightText='Cloudy',rain=40-5*i,date=(now+timedelta(days=i)).date().isoformat()) for i in range(7)]
    observation=dict(value=10.5555555556,unit='°C',source='Synthetic fixture',at=now.isoformat(),condition='Rain',metrics={key:dict(label=label,value=v,unit=u,source='Fictional sample',at=now.isoformat()) for key,label,v,u in [('weather_humidity','Humidity',82,'%'),('weather_wind','Wind',12,'mph'),('weather_gust','Gust',22,'mph'),('weather_direction','Direction',240,'°'),('weather_pressure','Pressure',1001,'hPa'),('weather_dew','Dew point',45,'°F'),('weather_feels','Feels like',48,'°F')]})
    return dict(enabled=True,coverage='verified',alerts=dict(status='live' if mode!='unknown' else 'unknown',value=alerts),
        forecast=dict(status='live',value=forecast),daily=days,observation=dict(status='live',value=observation))

app.weather.poll=weather
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
    probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
d=app.store.snapshot();s=d['settings'];s['flags']['allowPrivate']=True
s['racing'].update(enabled=True,source='127.0.0.1',port=port,game='fh6')
s['weatherGraphics']='animated'
s['weather'].update(enabled=True,latitude=35.0,longitude=-95.0,identification='Synthetic fixture')
for row in s['scenes']:row['enabled']=row['id'] in ('now','weather');row['seconds']=60
assert app.store.update(d['revision'],s,{})
app.racing.start('127.0.0.1',port,'fh6',6,bind='127.0.0.1')
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.app=app;server.role='viewer';server.single_wallboard=True;server.standard_tv=platform=="windows";server.open_tv=platform=="windows";server.addon_tv=False;server.wallboard_tls=False;server.private_tv_subnet=None
server.wallboard_authority='127.0.0.1:'+str(server.server_port)
threading.Thread(target=server.serve_forever,daemon=True).start()
stop=threading.Event();active=True
def transmit():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as tx:
        n=0
        while not stop.is_set():
            p=bytearray(324)
            struct.pack_into('<iIfff',p,0,int(active),n*17,9000,850,5300)
            struct.pack_into('<iiiii',p,212,123,4,912,2,6)
            struct.pack_into('<fff',p,244,1,2,3)
            struct.pack_into('<fff',p,256,40,120000,310)
            struct.pack_into('<f',p,288,.55)
            struct.pack_into('<HBBBBBBbbb',p,312,2,0,120,30,0,0,3,0,25,0)
            tx.sendto(p,('127.0.0.1',port));n+=1;stop.wait(.017)
threading.Thread(target=transmit,daemon=True).start()
print(server.server_port,flush=True)
try:
    for line in sys.stdin:
        cmd=line.strip()
        if cmd in ('normal','advisory','watch','warning','unknown'):weather_state['mode']=cmd
        elif cmd in ('unit-f','unit-c'):
            d=app.store.snapshot();s=d['settings'];s['temperatureUnit']='C' if cmd=='unit-c' else 'F';app.store.update(d['revision'],s,{})
        elif cmd=='idle':active=False
        elif cmd=='racing-off':app.racing.stop()
        elif cmd=='drive':active=True
        elif cmd=='guest':
            d=app.store.snapshot();s=d['settings'];s['flags']['guestMode']=True;app.store.update(d['revision'],s,{})
        elif cmd=='quit':break
finally:
    stop.set();app.racing.stop();app.fast_feed.close();server.shutdown();server.server_close();app.close_camera_relay();tmp.cleanup()
