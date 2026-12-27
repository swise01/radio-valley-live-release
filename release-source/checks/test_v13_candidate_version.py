import importlib.util,pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tree/windows/scripts'))
import check_windows_updates as updates
import install_windows_update as install
class CandidateVersion(unittest.TestCase):
 def test_ordering_and_gate(self):
  self.assertLess(updates.version('1.2.1'),updates.version('1.3.0-rc.2'))
  self.assertLess(updates.version('1.3.0-rc.1'),updates.version('1.3.0-rc.2'))
  self.assertLess(updates.version('1.3.0-rc.2'),updates.version('1.3.0-rc.3'))
  self.assertLess(updates.version('1.3.0-rc.3'),updates.version('1.3.0-rc.4'))
  self.assertLess(updates.version('1.3.0-rc.4'),updates.version('1.3.0-rc.5'))
  self.assertLess(updates.version('1.3.0-rc.5'),updates.version('1.3.0-rc.6'))
  self.assertLess(updates.version('1.3.0-rc.6'),updates.version('1.3.0'))
  self.assertLess(updates.version('1.3.0'),updates.version('1.3.1'))
  for bad in ('v1.3.0-rc.2','v1.3.0-beta.2','v1.3.0-rc.02'):
   with self.assertRaises(ValueError):updates.version(bad,tagged=True)
 def test_candidate_only_updates_to_verified_stable(self):
  root=updates.RELEASE_ROOT;tag='v1.3.0'
  def asset(name):return {'name':name,'state':'uploaded','browser_download_url':root+'/download/'+tag+'/'+name,'size':50,'digest':'sha256:'+'a'*64}
  release={'draft':False,'prerelease':False,'tag_name':tag,'html_url':root+'/tag/'+tag,'assets':[asset('Radio-Valley-Live-1.3.0-Windows-x64.zip'),asset('Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe')]}
  current={'architecture':'x64','channel':'candidate','version':'1.3.0-rc.6'}
  self.assertEqual(install.select_setup(current,release)[0],'newer')
  with self.assertRaises(ValueError):install.select_setup(current,{**release,'prerelease':True})
  with self.assertRaises(ValueError):install.select_setup({**current,'channel':'stable'},release)
if __name__=='__main__':unittest.main()
