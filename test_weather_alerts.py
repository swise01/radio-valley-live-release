import unittest
from datetime import datetime, timezone, timedelta
from weather import active_alerts, alert_treatment
now=datetime(2026,12,15,12,tzinfo=timezone.utc)
def item(id,event,*,kind='Alert',status='Actual',refs=(),offset=-1,expires=20,urgency='Immediate',severity='Severe',certainty='Likely'):
 return {'id':id,'properties':{'id':id,'status':status,'messageType':kind,'sent':(now+timedelta(minutes=offset)).isoformat(),'expires':(now+timedelta(minutes=expires)).isoformat(),'event':event,'urgency':urgency,'severity':severity,'certainty':certainty,'references':[{'identifier':x} for x in refs],'headline':'Fictional fixture headline','instruction':'Fictional fixture instructions','areaDesc':'Fictional region'}}
def run(*rows):return active_alerts({'features':list(rows)},now)
class TestAlerts(unittest.TestCase):
 def test_prio(self):
  result=run(item('a','Dense Fog Advisory'),item('b','Flood Watch'),item('c','Tornado Warning'),item('d','Civil Danger Warning'))
  self.assertEqual([r['tier'] for r in result],['warning','warning','watch','advisory']);self.assertEqual({r['presentation'] for r in result[:2]},{'life','civil'});self.assertEqual(result[0]['instruction'],'Fictional fixture instructions')
 def test_unknown(self):
  self.assertEqual(run(item('x','Example Urgent Notice'))[0]['tier'],'warning');self.assertEqual(run(item('x','Example Statement',urgency='Unknown'))[0]['tier'],'advisory')
  self.assertNotEqual(run(item('x','Public Safety Alert',certainty='Unknown'))[0]['presentation'],'civil')
 def test_scope_status_and_updates(self):
  a=item('a','Flood Watch',offset=-5); b=item('b','Flood Warning',kind='Update',refs=['a'],offset=-3);c=item('c','Flood Warning',kind='Cancel',refs=['b','a'],offset=-1)
  self.assertEqual(len(run(a,a)),1);self.assertEqual([r['event'] for r in run(a,b)],['Flood Warning']);self.assertEqual(run(a,b,c),[])
  self.assertEqual(run(item('x','Tornado Warning',status='Test'),item('y','Flood Warning',expires=-1),item('z','Flood Watch',offset=1)),[])
if __name__=='__main__':unittest.main()
