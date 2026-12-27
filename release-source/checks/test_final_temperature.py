"""Schema migration and real source-unit semantics on every distribution."""
import pathlib, subprocess, sys, unittest
root=pathlib.Path(__file__).resolve().parents[1]/'tree'
fixture=r"""
import copy,json,tempfile
from pathlib import Path
from settings import Store,DEFAULT,cleaned
with tempfile.TemporaryDirectory() as d:
 old=copy.deepcopy(DEFAULT);old['settings'].pop('temperatureUnit')
 p=Path(d)/'settings.json';p.write_text(json.dumps(old));p.chmod(0o600)
 store=Store(d);snap=store.snapshot();assert snap['settings']['temperatureUnit']=='F'
 snap['settings']['temperatureUnit']='C';assert store.update(snap['revision'],snap['settings'],{})
 assert Store(d).snapshot()['settings']['temperatureUnit']=='C'
 snap=store.snapshot();snap['settings']['temperatureUnit']='K'
 try:cleaned(snap['settings'],snap['secrets'])
 except ValueError:pass
 else:raise AssertionError('invalid unit')
"""
class Tests(unittest.TestCase):
 def test_platforms(self):
  for name in ('linux','pi','windows','radio_valley_live/app'):
   subprocess.run([sys.executable,'-c',fixture],cwd=root/name,check=True)
if __name__=='__main__':unittest.main()
