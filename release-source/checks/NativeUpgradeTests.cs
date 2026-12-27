// Run on a disposable Windows environment. Uses only an isolated temp directory
// and two synthetic same-name executables. Never opens installed app settings.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using Microsoft.Win32.SafeHandles;
class NativeUpgradeTests {
 static void Check(bool b,string name){if(!b)throw new Exception(name);Console.WriteLine("PASS "+name);}
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
 static extern SafeFileHandle CreateFile(string path,uint access,uint share,IntPtr sa,uint mode,uint flags,IntPtr template);
 static Process Child(string root,string name){
  string dest=Path.Combine(root,name);Directory.CreateDirectory(Path.GetDirectoryName(dest));File.Copy(Assembly.GetExecutingAssembly().Location,dest);
  return Process.Start(new ProcessStartInfo(dest,"--child"){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true});
 }
 static int Main(string[] args){
  if(args.Length==1&&args[0]=="--child"){Thread.Sleep(60000);return 0;}
  string scratch=Path.Combine(Path.GetTempPath(),"RVL-Native-Upgrade-Test-"+Guid.NewGuid().ToString("N"));
  Directory.CreateDirectory(scratch);
  Process tray=null,python=null,other=null;
  try {
   string root=Path.Combine(scratch,"owned"),different=Path.Combine(scratch,"different");
   Directory.CreateDirectory(root);Directory.CreateDirectory(different);
   tray=Child(root,"RadioValleyTray.exe");python=Child(root,@"runtime\python.exe");other=Child(different,"RadioValleyTray.exe");
   bool prior=false;WindowsInstalledProduct.StopOwnedProcesses(root,()=>prior=true);
   Check(prior&&tray.HasExited&&python.HasExited&&!other.HasExited,"exact owned tray and runtime stopped; unrelated same-name process untouched");
   string active=Path.Combine(scratch,"active"),staged=Path.Combine(scratch,"staged"),previous=Path.Combine(scratch,"previous");
   Directory.CreateDirectory(active);Directory.CreateDirectory(staged);
   File.WriteAllText(Path.Combine(active,"old.txt"),"old");File.WriteAllText(Path.Combine(staged,"new.txt"),"new");
   using(var held=CreateFile(active,0,3,IntPtr.Zero,3,0x02000000,IntPtr.Zero)){
    Check(!held.IsInvalid,"directory handle with delete sharing denied");
    var release=new Thread(()=>{Thread.Sleep(1000);held.Dispose();});release.Start();
    Stopwatch elapsed=Stopwatch.StartNew();
    WindowsInstalledProduct.SwapVerifiedPrograms(active,staged,previous,()=>{},()=>{});
    release.Join();
    Check(elapsed.ElapsedMilliseconds>=750,"transient native directory lock retried");
   }
   Check(File.Exists(Path.Combine(active,"new.txt"))&&File.Exists(Path.Combine(previous,"old.txt")),"atomic replacement retains previous program");
   string a=Path.Combine(scratch,"rollback-active"),b=Path.Combine(scratch,"rollback-staged"),c=Path.Combine(scratch,"rollback-prior");
   Directory.CreateDirectory(a);Directory.CreateDirectory(b);File.WriteAllText(Path.Combine(a,"old.txt"),"old");File.WriteAllText(Path.Combine(b,"new.txt"),"new");
   bool rolled=false;try{WindowsInstalledProduct.SwapVerifiedPrograms(a,b,c,()=>{throw new InvalidOperationException("fixture metadata failure");},()=>rolled=true);throw new Exception("expected failure");}catch(InvalidOperationException){}
   Check(rolled&&File.Exists(Path.Combine(a,"old.txt"))&&File.Exists(Path.Combine(b,"new.txt"))&&!Directory.Exists(c),"rollback restores exact prior files and metadata callback");
   Console.WriteLine("Native upgrade synthetic entry checks complete.");return 0;
  } finally {
   foreach(Process p in new[]{tray,python,other})if(p!=null){try{if(!p.HasExited){p.Kill();p.WaitForExit(3000);}}catch{}finally{p.Dispose();}}
   if(Directory.Exists(scratch))WindowsInstalledProduct.DeleteTree(scratch);
  }
 }
}
