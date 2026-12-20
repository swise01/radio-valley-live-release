import hashlib, io, json, os, pathlib, sys, tempfile, unittest
p=pathlib.Path(__file__).resolve().parents[1]/'tree/windows/scripts';sys.path.insert(0,str(p));import install_windows_update as u
base='https://github.com/swise01/radio-valley-live-release/releases'; payload=b'MZsynthetic offline executable bytes'
def asset(name,data):return {'name':name,'state':'uploaded','size':len(data),'digest':'sha256:'+hashlib.sha256(data).hexdigest(),'browser_download_url':f'{base}/download/v1.2.1/{name}'}
current={'architecture':'x64','channel':'stable','version':'1.2.0'}
name='Radio-Valley-Live-1.2.1-Windows-x64-Offline-Setup.exe';zipname='Radio-Valley-Live-1.2.1-Windows-x64.zip'
def release():return {'draft':False,'prerelease':False,'tag_name':'v1.2.1','html_url':f'{base}/tag/v1.2.1','assets':[asset(name,payload),asset(zipname,b'zip')]}
class Body(io.BytesIO):
 status=200
 def __init__(self,b=payload,where='https://release-assets.githubusercontent.com/test',size=None):super().__init__(b);self.where=where;self.headers={'Content-Length':str(len(b) if size is None else size)}
 def geturl(self):return self.where
class Opener:
 def __init__(self,b):self.b=b
 def open(self,*a,**k):return self.b
class Test(unittest.TestCase):
 def setUp(self):self.directory=tempfile.TemporaryDirectory();self.target=pathlib.Path(self.directory.name)/name
 def tearDown(self):self.directory.cleanup()
 def selection(self):return u.select_setup(current,release())[1]
 def test_select(self):self.assertEqual(u.select_setup(current,release())[0],'newer');self.assertEqual(self.selection()[0],name)
 def test_prerelease(self):x=release();x['prerelease']=True;self.assertRaises(ValueError,u.select_setup,current,x)
 def test_existing_version(self):self.assertEqual(u.select_setup({**current,'version':'1.2.1'},release()),('not_newer',None))
 def test_wrong_arch(self):self.assertRaises(ValueError,u.select_setup,{**current,'architecture':'arm64'},release())
 def test_no_setup(self):x=release();x['assets'].pop(0);self.assertEqual(u.select_setup(current,x),('no_matching_asset',None))
 def test_duplicate(self):x=release();x['assets'].append(x['assets'][0]);self.assertEqual(u.select_setup(current,x),('no_matching_asset',None))
 def test_bad_digest(self):x=release();x['assets'][0]['digest']='sha256:bad';self.assertEqual(u.select_setup(current,x),('no_matching_asset',None))
 def test_wrong_url(self):x=release();x['assets'][0]['browser_download_url']='https://example.invalid/a.exe';self.assertEqual(u.select_setup(current,x),('no_matching_asset',None))
 def test_download(self):u.download_setup(self.selection(),self.target,Opener(Body()));self.assertEqual(self.target.read_bytes(),payload)
 def test_corruption(self):self.assertRaises(ValueError,u.download_setup,self.selection(),self.target,Opener(Body(b'X'+payload[1:])));self.assertFalse(self.target.exists())
 def test_truncated(self):self.assertRaises(ValueError,u.download_setup,self.selection(),self.target,Opener(Body(payload[:-1],size=len(payload))));self.assertFalse(self.target.exists())
 def test_external(self):self.assertRaises(ValueError,u.download_setup,self.selection(),self.target,Opener(Body(where='https://example.invalid/download')));self.assertFalse(self.target.exists())
 def test_existing_file(self):self.target.write_bytes(b'keep');self.assertRaises(FileExistsError,u.download_setup,self.selection(),self.target,Opener(Body()));self.assertEqual(self.target.read_bytes(),b'keep')
 def test_redirect_validation(self):
  for bad in ('http://github.com/a','https://github.com.evil/a','https://x@github.com/a','https://github.com:123/a','https://github.com/a#x'):self.assertFalse(u.safe_url(bad))
  self.assertTrue(u.safe_url('https://release-assets.githubusercontent.com/a?example=1'))
if __name__=='__main__':unittest.main(verbosity=2)
