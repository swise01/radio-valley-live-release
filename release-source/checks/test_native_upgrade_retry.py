"""Run exact portable installer retry/swap methods in local .NET 8 (no Windows service access)."""
import pathlib,os,tempfile,subprocess,json,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
# These exact methods are compiled from installer code; test injects Win32 error
# HRESULTs rather than relying on Mac rename semantics.
def method(src,name):
 start=src.index('internal static '+name)
 brace=src.index('{',start)
 depth=1;end=brace+1
 while depth:
  depth+=int(src[end]=='{')-int(src[end]=='}');end+=1
 return src[start:end]
class Retry(unittest.TestCase):
 def test_portable(self):
  sdk=pathlib.Path(os.environ['RVL_TEST_DOTNET_ROOT'])
  compiler=next((sdk/'sdk').glob('*/Roslyn/bincore/csc.dll'))
  refs=next((sdk/'packs/Microsoft.NETCore.App.Ref').glob('*/ref/net8.0'))
  src=(ROOT/'windows-offline/installer/WindowsInstalledProduct.cs').read_text()
  methods='\n'.join(method(src,n) for n in ('bool Exists','void Guard','bool TransientMoveError','void RetryMove','void MoveVerifiedDirectory','void SwapVerifiedPrograms'))
  fixture=r'''
using System;
using System.IO;
using System.Diagnostics;
using System.Threading;
class NativeMethods {
METHODS
class Locked : IOException {public Locked(int code){HResult=unchecked((int)0x80070000)|code;}}
static void Need(bool b,string s){if(!b)throw new Exception(s);Console.WriteLine("PASS "+s);}
static void Main(){
 int n=0;RetryMove(()=>{if(++n<3)throw new Locked(32);},2000);Need(n==3,"sharing violation retry");
 n=0;try{RetryMove(()=>{n++;throw new Locked(33);},120);}catch(IOException e){Need(e.InnerException is Locked&&n>=2,"bounded lock timeout");}
 n=0;try{RetryMove(()=>{n++;throw new Locked(183);},2000);}catch(IOException){Need(n==1,"nontransient destination collision not retried");}
 string root=Path.Combine(Path.GetTempPath(),"rvl-swap-test-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(root);
 try{
 string a=Path.Combine(root,"active"),b=Path.Combine(root,"staged"),c=Path.Combine(root,"prior");
 Directory.CreateDirectory(a);Directory.CreateDirectory(b);File.WriteAllText(Path.Combine(a,"old"),"old");File.WriteAllText(Path.Combine(b,"new"),"new");
 bool rolled=false;try{SwapVerifiedPrograms(a,b,c,()=>{throw new InvalidOperationException("test");},()=>rolled=true);}catch(InvalidOperationException){}
 Need(rolled&&File.Exists(Path.Combine(a,"old"))&&File.Exists(Path.Combine(b,"new"))&&!Directory.Exists(c),"rollback preserves prior and staged");
 SwapVerifiedPrograms(a,b,c,()=>{},()=>{});Need(File.Exists(Path.Combine(a,"new"))&&File.Exists(Path.Combine(c,"old"))&&!Directory.Exists(b),"verified swap retains prior");
 }finally{Directory.Delete(root,true);}
}
}'''.replace('METHODS',methods)
  with tempfile.TemporaryDirectory() as tmp:
   d=pathlib.Path(tmp);(d/'fixture.cs').write_text(fixture)
   subprocess.run([str(sdk/'dotnet'),str(compiler),'-nologo','-noconfig','-nostdlib+','-target:exe','-out:'+str(d/'fixture.dll'),*[f'-r:{p}' for p in refs.glob('*.dll')],str(d/'fixture.cs')],check=True)
   (d/'fixture.runtimeconfig.json').write_text(json.dumps({'runtimeOptions':{'tfm':'net8.0','framework':{'name':'Microsoft.NETCore.App','version':'8.0.0'}}}))
   subprocess.run([str(sdk/'dotnet'),str(d/'fixture.dll')],check=True,env={**os.environ,'TMPDIR':str(d.resolve())})
if __name__=='__main__':unittest.main()
