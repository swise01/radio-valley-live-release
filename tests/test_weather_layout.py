import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os
from weather import forecast,daily_forecast,observation_metrics,current_weather,PointWeather,choose_outside,nearby_observation
from sources import metrics
from settings import Store,DEFAULT,WEATHER_METRICS

class WeatherLayout(unittest.TestCase):
 def test_seven_local_days_and_missing(self):
  now=datetime(2026,12,15,12,tzinfo=timezone.utc)
  rows=[]
  for i in range(7):
   for day,hour,temp,rain in [(True,6,65+i,0),(False,18,45+i,None)]:
    start=datetime(2026,12,15,hour,tzinfo=timezone(timedelta(hours=-6)))+timedelta(days=i)
    rows.append(dict(startTime=start.isoformat(),endTime=(start+timedelta(hours=12)).isoformat(),temperature=temp,temperatureUnit='F',isDaytime=day,shortForecast='Clear',probabilityOfPrecipitation={'value':rain}))
  result=daily_forecast(forecast({'properties':{'periods':rows}},now),'America/Chicago',now)
  self.assertEqual(len(result),7);self.assertEqual(result[0]['high'],65);self.assertEqual(result[0]['low'],45);self.assertEqual(result[0]['rain'],0)
  rows.pop(1);result=daily_forecast(forecast({'properties':{'periods':rows}},now),'America/Chicago',now)
  self.assertIsNone(result[0]['low']);self.assertEqual(daily_forecast([],None,now),[])
 def test_observation_fields(self):
  now=datetime.now(timezone.utc)
  f=lambda v,u:dict(value=v,unitCode='wmoUnit:'+u)
  data={'relativeHumidity':f(0,'percent'),'windSpeed':f(0,'km_h-1'),'windGust':f(None,'km_h-1'),'barometricPressure':f(101250,'Pa'),'windDirection':f(360,'degree_(angle)'),'dewpoint':f(0,'degC'),'heatIndex':f(None,'degC'),'windChill':f(0,'degC'),'precipitationLastHour':f(10,'mm')}
  result=observation_metrics(data,now,'SAMPLE')
  self.assertEqual(result['weather_humidity']['value'],0);self.assertEqual(result['weather_wind']['value'],0)
  self.assertEqual(result['weather_pressure']['value'],1012.5);self.assertEqual(result['weather_dew']['value'],32)
  self.assertNotIn('weather_gust',result);self.assertNotIn('weather_rain',result);self.assertNotIn('weather_uv',result)
  data['relativeHumidity']['qualityControl']='X';self.assertNotIn('weather_humidity',observation_metrics(data,now,'SAMPLE'))
  obs={'status':'live','value':{'at':now.isoformat(),'condition':'Clear','source':'NWS','metrics':result}}
  ha={'weather_readings':{'weather_humidity':{'label':'Humidity','value':33,'unit':'%','source':'Home Assistant sensor','at':now.isoformat()}}}
  self.assertEqual(next(x['value'] for x in current_weather({'observation':obs},ha,None)['metrics'] if x['label']=='Humidity'),33)
  obs['value']['at']=(now-timedelta(hours=3)).isoformat();self.assertEqual(len(current_weather({'observation':obs},ha,None)['metrics']),1)
 def test_opt_out_and_upgrade(self):
  with TemporaryDirectory() as td:
   root=Path(td);old=json.loads(json.dumps(DEFAULT));old['settings']['weather'].update(enabled=False,temperatureSource='ha',fallback=False)
   for key in WEATHER_METRICS:old['settings']['mapping'].pop(key)
   file=root/'settings.json';file.write_text(json.dumps(old));os.chmod(file,0o600)
   store=Store(root);new=store.snapshot();self.assertEqual(new['settings']['weather'],old['settings']['weather'])
   self.assertTrue(all(new['settings']['mapping'][k]=='' for k in WEATHER_METRICS));self.assertEqual(json.loads(file.read_text()),old)
   self.assertTrue(store.update(new['revision'],new['settings'],{}));self.assertEqual(Store(root).snapshot()['settings'],new['settings'])
  with patch.object(PointWeather,'fetch',side_effect=AssertionError('network')):
   self.assertFalse(PointWeather().poll(DEFAULT['settings']['weather'])['enabled'])
 def test_prior_saved_weather_preference_migration(self):
  for location in ((None,None),(39.0,-90.0)):
   with self.subTest(location=location), TemporaryDirectory() as td:
    root=Path(td);old=json.loads(json.dumps(DEFAULT))
    weather=old['settings']['weather'];weather.pop('firstPointAutoEnable')
    weather.update(enabled=False,latitude=location[0],longitude=location[1],temperatureSource='ha',fallback=False)
    file=root/'settings.json';file.write_text(json.dumps(old));os.chmod(file,0o600)
    store=Store(root);d=store.snapshot()
    self.assertEqual(d['settings']['weather'],{**weather,'firstPointAutoEnable':location[0] is None})
    self.assertEqual(json.loads(file.read_text()),old)
    d['settings']['weather']['firstPointAutoEnable']=False
    self.assertTrue(store.update(d['revision'],d['settings'],{}))
    self.assertFalse(Store(root).snapshot()['settings']['weather']['firstPointAutoEnable'])
 def test_nearby_station_and_unsupported_point(self):
  now=datetime.now(timezone.utc)
  point={'latitude':39.0,'longitude':-90.0,'identification':'','enabled':True}
  metadata={'observationStations':'https://api.weather.gov/gridpoints/TEST/1,2/stations'}
  def read(url):
   if url==metadata['observationStations']:
    return {'features':[{'geometry':{'type':'Point','coordinates':[-90,39]},'properties':{'stationIdentifier':'TEST'}}]}
   return {'properties':{'timestamp':now.isoformat(),'temperature':{'value':0,'unitCode':'wmoUnit:degC'},'textDescription':'Clear','windSpeed':{'value':0,'unitCode':'wmoUnit:km_h-1'}}}
  obs=nearby_observation(point,metadata,read,now)
  self.assertEqual(obs['value'],32);self.assertEqual(obs['condition'],'Clear');self.assertEqual(obs['metrics']['weather_wind']['value'],0)
  unsupported={'latitude':-40.0,'longitude':150.0,'enabled':True,'identification':''}
  with patch('weather.api',side_effect=ValueError('unsupported location')):
   with self.assertRaises(ValueError):PointWeather.fetch('point',unsupported,None)
  self.assertEqual(daily_forecast([],None,now),[])
 def test_warning_video_is_separate_and_opt_in(self):
  with TemporaryDirectory() as td:
   store=Store(Path(td));d=store.snapshot()
   self.assertEqual(d['settings']['warningVideo'],'')
   d['settings']['video']='fictional11'
   self.assertTrue(store.update(d['revision'],d['settings'],{}))
   self.assertEqual(store.snapshot()['settings']['warningVideo'],'')
   d=store.snapshot();d['settings']['warningVideo']='https://www.youtube.com/watch?v=fictional11'
   self.assertTrue(store.update(d['revision'],d['settings'],{}))
   self.assertEqual(store.snapshot()['settings']['warningVideo'],'fictional11')
   d=store.snapshot();d['settings']['warningVideo']='https://fixture.invalid/video'
   with self.assertRaises(ValueError):store.update(d['revision'],d['settings'],{})
 def test_manual_mapping(self):
  now=datetime.now(timezone.utc)
  settings=json.loads(json.dumps(DEFAULT['settings']));settings.update(useHomeAssistant=True,ha_url='https://fixture.invalid')
  settings['mapping'].update(weather_humidity='sensor.fixture_humidity',weather_rain='sensor.fixture_rain',weather_pressure='sensor.fixture_pressure')
  def fake(url,*args):
   label=url.rsplit('_',1)[1];raw,unit={'humidity':('0','%'),'rain':('0','mm'),'pressure':('0','hPa')}[label]
   return json.dumps({'state':raw,'last_updated':now.isoformat(),'attributes':{'unit_of_measurement':unit}}).encode()
  with patch('sources.bounded',side_effect=fake):
   result=metrics(settings,'fictional')['weather_readings']
  self.assertEqual(result['weather_humidity']['value'],0);self.assertEqual(result['weather_rain']['value'],0);self.assertNotIn('weather_pressure',result)
  ha={'outside_reading':{'value':80,'unit':'°F','source':'HA','at':now.isoformat()}}
  nws={'observation':{'status':'live','value':{'value':65,'unit':'°F','source':'NWS','at':now.isoformat()}}}
  self.assertEqual(choose_outside({'temperatureSource':'ha','fallback':True},nws,ha)['value'],80)
  self.assertEqual(choose_outside({'temperatureSource':'nws','fallback':True},nws,ha)['value'],65)

if __name__=='__main__':unittest.main()
