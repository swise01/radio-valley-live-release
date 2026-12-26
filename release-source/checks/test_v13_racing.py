"""Synthetic packets only. No game, external network, HA or real console needed."""
from pathlib import Path
import subprocess,sys,unittest
TREE=Path(__file__).resolve().parents[1]/'tree'
FIXTURE=r"""
import struct, time, socket
from racing_receiver import parse_packet, RacingReceiver, snapshot_view, DEFAULT_PORT, GAME_NAME_BY_KEY
def packet(size=324,position=1,active=1,stamp=1000):
    p=bytearray(size)
    struct.pack_into('<iIfff',p,0,active,stamp,9000,850,5300)
    struct.pack_into('<iiiii',p,212,123,4,912,2,6)
    if size!=232:
        o=244 if size in (323,324) else 232
        struct.pack_into('<fff',p,o,1,2,3)
        struct.pack_into('<fff',p,o+12,40,120000,310)
        struct.pack_into('<f',p,o+44,.55)
        struct.pack_into('<HBBBBBBbbb',p,o+68,2,position,120,30,0,0,3,0,25,0)
    return bytes(p)
for size,profile,layout in [(232,'fm8','motorsport_sled'),(311,'fm8','motorsport_legacy_dash'),
    (331,'fm8','motorsport_dash'),(323,'fh4','horizon_legacy_dash'),(324,'fh5','horizon_legacy_dash'),
    (324,'fh6','fh6_dash'),(324,'auto','horizon_shared_dash')]:
    d=parse_packet(packet(size),profile)
    assert d['fresh'] and d['layout']==layout and d['car_ordinal']==123
    assert 'source_ip' not in d and not d['car_known']
    if size!=232:assert d['speed_mph']==89.5 and d['race_fields_valid']
    else:assert d['gear'] is None
    stale=snapshot_view(d,1,4,6)
    assert not stale['fresh'] and stale['hold_remaining_seconds']==3 and 'speed_mph' not in stale
off=parse_packet(packet(active=0),'fh6')
assert snapshot_view(off,10,13,6)['hold_remaining_seconds']==3
assert not off['fresh']
for v in (b'',b'\0'*50,b'\0'*330):
    try:parse_packet(v)
    except ValueError:pass
    else:raise AssertionError('bad datagram accepted')
r=RacingReceiver()
assert not r.snapshot()['enabled']
# Allocate a free loopback port. This fixture never binds a LAN interface.
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
    probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
r.start('127.0.0.1',port,'fh6',6,bind='127.0.0.1')
try:
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as tx:
        tx.sendto(packet(),('127.0.0.1',port))
        for _ in range(50):
            if r.snapshot()['latest'].get('fresh'):break
            time.sleep(.01)
        sample=r.snapshot(); assert sample['valid_packets']==1 and sample['latest']['fresh'],sample
        time.sleep(.02);tx.sendto(packet(active=0),('127.0.0.1',port))
        for _ in range(50):
            if r.snapshot()['latest'].get('mode')=='inactive':break
            time.sleep(.01)
        inactive=r.snapshot()['latest']
        assert inactive['mode']=='inactive' and inactive['hold_remaining_seconds']>0 and 'speed_mph' not in inactive
finally:r.stop()
assert not r.snapshot()['enabled']
print('7 layouts, stale/inactive hold, rejection, no source address, and local UDP lifecycle passed')
"""
class Racing(unittest.TestCase):
    def test_platforms(self):
        for platform in ('windows','linux','pi','radio_valley_live/app'):
            with self.subTest(platform=platform):
                r=subprocess.run([sys.executable,'-c',FIXTURE],cwd=TREE/platform,capture_output=True,text=True,timeout=20)
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
if __name__=='__main__':unittest.main()
