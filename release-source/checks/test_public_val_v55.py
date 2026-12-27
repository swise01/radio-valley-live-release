import copy, hashlib, json, time, unittest
from datetime import datetime, timezone
from pathlib import Path
import val
D=json.loads(Path(val.__file__).with_name('val-bank.json').read_text())
B=D['events'];O=D['editorial_v55']
def settings():
 return {'weather':{'enabled':True},'useHomeAssistant':True,'flags':{'sampleReadings':False,'guestMode':False},'val':{'enabled':True,'scenes':dict.fromkeys(val.SCENE_EVENTS, True)}}
def frame():
 now=time.time();stamp=datetime.fromtimestamp(now-2,timezone.utc).isoformat()
 temp={'value':65,'unit':'°F','at':stamp}
 return {'power':[['Demand','1 kW','Home Assistant']], '_demand_time':now-2,'comfort':[['Indoor','70 °F','Home Assistant',{**temp,'value':70}]]},temp
def weather():
 return {'coverage':'verified','alerts':{'status':'live','value':[]},'forecast':{'status':'live','value':[{'source':'NWS point forecast','unit':'°F','value':68}]}}
class PublicVal(unittest.TestCase):
 def test_bank(self):
  oldp=Path('val-bank.original.json')
  if oldp.exists():self.assertEqual(B,json.loads(oldp.read_text())['events'])
  self.assertEqual(sum(map(len,B.values())),203)
  self.assertEqual(len(O['overrides']),21)
  self.assertEqual(sum(map(len,O['additions'].values())),32)
  self.assertEqual(set(O['additions']),{'scene_now','scene_power','scene_climate'})
  identities={r['id']:(e,r) for e,rs in B.items() for r in rs}
  for i,r in O['overrides'].items():
   e,old=identities[i];self.assertEqual(e,r['event']);self.assertEqual(hashlib.sha256(old['text'].encode()).hexdigest(),r['original_sha256'])
   self.assertTrue(val._valid_text(r['replacement_text']))
  for k,rows in O['additions'].items():
   self.assertTrue(all(r['id'] not in identities and val._valid_text(r['text']) for r in rows))
   self.assertEqual(len(val.reviewed_lines(D,k,B[k],True)),len(B[k])+len(rows))
 def test_proof_and_priority(self):
  s=settings();data,out=frame();w=weather();kwargs={'outside':out,'reviewed_context':True}
  self.assertEqual(set(val.evidence(s,data,w,**kwargs)['_reviewed_v55']),{'scene_now','scene_power','scene_climate'})
  for alert in ('watch','advisory','warning','test'):
   self.assertFalse(val.evidence(s,data,{**w,'alerts':{'status':'live','value':[{'tier':alert}]}},**kwargs))
  self.assertFalse(val.evidence(s,data,{**w,'coverage':'unknown'},**kwargs))
  self.assertFalse(val.evidence(s,data,{**w,'alerts':{'status':'stale','value':[]}},**kwargs))
  self.assertNotIn('_reviewed_v55',val.evidence(s,data,w,outside=out))
  self.assertNotIn('_reviewed_v55',val.evidence(s,data,w,sample=True,**kwargs))
  s['flags']['guestMode']=True;self.assertFalse(val.captions(s,list(val.SCENE_EVENTS),{'now':'neutral'}))
 def test_stale_and_bad_values(self):
  now=time.time();d,out=frame()
  d['_demand_time']=now-31;self.assertEqual(val.reviewed_evidence(d,out,now),['scene_climate'])
  d,out=frame();out['at']=datetime.fromtimestamp(now-121,timezone.utc).isoformat();self.assertEqual(val.reviewed_evidence(d,out,now),['scene_power'])
  for text in ('unknown','1 kWh','1e999 W','9000000 W'):
   d,out=frame();d['power'][0][1]=text;self.assertEqual(val.reviewed_evidence(d,out,time.time()),['scene_climate'])
  d,out=frame();d['power'].append(d['power'][0]);self.assertEqual(val.reviewed_evidence(d,out,time.time()),['scene_climate'])
 def test_exact_id_hash_and_rollback(self):
  r=copy.deepcopy(D);i=next(iter(r['editorial_v55']['overrides']))
  entry=r['editorial_v55']['overrides'][i];key=entry['event'];entry['original_sha256']='0'*64
  out=val.reviewed_lines(r,key,B[key],False)
  self.assertEqual(next(x for x in out if x['id']==i),next(x for x in B[key] if x['id']==i))
  self.assertEqual(val.reviewed_lines({'events':B},key,B[key],True),B[key])
  r=copy.deepcopy(D);r['editorial_v55']['additions']['scene_now'].append(r['editorial_v55']['additions']['scene_now'][0])
  self.assertEqual(len(val.reviewed_lines(r,'scene_now',B['scene_now'],True)),len(B['scene_now']))
 def test_caption_selection_ordinary_and_sample(self):
  s=settings();data,out=frame();w=weather()
  ready=val.evidence(s,data,w,outside=out,reviewed_context=True)
  seen=set()
  for day in range(1,366):
   z=val.captions(s,list(val.SCENE_EVENTS),ready,f'day-{day}')
   seen.update(r['id'] for r in z.values())
  self.assertTrue({r['id'] for rows in O['additions'].values() for r in rows}<=seen)
  ready=val.evidence(s,data,w,sample=True,reviewed_context=True)
  for day in range(1,31):
   z=val.captions(s,list(val.SCENE_EVENTS),ready,f'day-{day}')
   self.assertFalse(any(r['id'].startswith('val54.') for r in z.values()))
  s['val']['enabled']=False;self.assertFalse(val.captions(s,list(val.SCENE_EVENTS),ready))
if __name__=='__main__':unittest.main(verbosity=2)
