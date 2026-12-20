using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using Microsoft.Win32.SafeHandles;
[assembly: AssemblyTitle("Radio Valley Live TV verification")]
[assembly: AssemblyFileVersion("1.2.0.5")]
internal static class TvPolicy {
 const int Exact=40, Absent=41, Needed=42, Policy=43, Unknown=44, Mismatch=45, Changed=46, Cancelled=47;
 [StructLayout(LayoutKind.Sequential)]
 struct SecurityAttributes {internal int length;internal IntPtr descriptor;internal int inherit;}
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true,ExactSpelling=true)]
 static extern SafePipeHandle CreateNamedPipeW(string path,uint access,uint mode,uint instances,uint outgoing,uint incoming,uint timeout,ref SecurityAttributes attributes);
 static NamedPipeServerStream LocalPipe(string name,PipeSecurity security){
  // Reject remote clients in the kernel. A network logon SID can also belong to a local child.
  const uint Duplex=3,First=0x80000,Overlapped=0x40000000,RejectRemote=8;
  var pin=GCHandle.Alloc(security.GetSecurityDescriptorBinaryForm(),GCHandleType.Pinned);
  try{
   var attrs=new SecurityAttributes{length=Marshal.SizeOf(typeof(SecurityAttributes)),descriptor=pin.AddrOfPinnedObject()};
   var handle=CreateNamedPipeW(@"\\.\pipe\"+name,Duplex|First|Overlapped,RejectRemote,1,64,64,0,ref attrs);
   if(handle.IsInvalid)throw new Win32Exception(Marshal.GetLastWin32Error());
   try{return new NamedPipeServerStream(PipeDirection.InOut,true,false,handle);}
   catch{handle.Dispose();throw;}
  }finally{pin.Free();}
 }
 [DllImport("kernel32.dll",SetLastError=true)]
 static extern bool GetNamedPipeClientProcessId(SafePipeHandle pipe,out uint pid);
 static readonly JavaScriptSerializer Json=new JavaScriptSerializer {MaxJsonLength=4096,RecursionLimit=3};
 static string Hash(string s) {
  using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(s))).Replace("-","").ToLowerInvariant();
 }
 static string Address(uint n) {
  return new IPAddress(new[]{(byte)(n>>24),(byte)(n>>16),(byte)(n>>8),(byte)n}).ToString();
 }
 static Dictionary<string,object> Scope(string raw,bool admin=false) {
  var obj=Json.Deserialize<Dictionary<string,object>>(raw);
  if(obj.Count!=4)throw new InvalidDataException();
  string ip=(string)obj["ip"],cidr=(string)obj["cidr"],adapter=(string)obj["interface"];
  int port=(int)obj["port"];
  if(port<1024||port>65535||(port==8781)!=admin||String.IsNullOrWhiteSpace(adapter)||adapter.Length>128||adapter.IndexOfAny("*?[]".ToCharArray())>=0)throw new InvalidDataException();
  foreach(char c in adapter)if(Char.IsControl(c))throw new InvalidDataException();
  var address=IPAddress.Parse(ip);
  byte[] b=address.GetAddressBytes();
  if(b.Length!=4||address.ToString()!=ip||!(b[0]==10||b[0]==172&&b[1]>=16&&b[1]<=31||b[0]==192&&b[1]==168))throw new InvalidDataException();
  int prefix=Int32.Parse(cidr.Split('/')[1]);
  if(prefix<16||prefix>30)throw new InvalidDataException();
  uint n=((uint)b[0]<<24)|((uint)b[1]<<16)|((uint)b[2]<<8)|b[3],mask=uint.MaxValue<<(32-prefix);
  string net=Address(n&mask);
  if(cidr!=net+"/"+prefix||n==(n&mask)||n==(n|~mask))throw new InvalidDataException();
  string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Radio Valley Live");
  string program=Path.Combine(root,"runtime","python.exe");
  if(!String.Equals(Path.GetFullPath(Application.ExecutablePath),Path.Combine(root,"RadioValleyTvPolicy.exe"),StringComparison.OrdinalIgnoreCase)||!File.Exists(program)||!File.Exists(Path.Combine(root,".rvl-program-owner")))throw new InvalidDataException();
  for(string p=program;p!=null;p=Path.GetDirectoryName(p))
   if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)throw new InvalidDataException();
  string name=(admin?"RadioValleyLive-Windows-Admin-":"RadioValleyLive-Windows-TV-")+Hash(ip+"|"+cidr+"|"+program+(port==8780?"":"|"+port)).Substring(0,16)+"-"+Hash(adapter).Substring(0,10);
  return new Dictionary<string,object>{{"program",program},{"ip",ip},{"cidr",cidr},{"masked",net+"/"+Address(mask)},{"adapter",adapter},{"name",name},{"port",port},{"prefix",prefix},{"pipe",null},{"display",admin?"Radio Valley Live Admin HTTPS (Private LAN only)":"Radio Valley Live TV (Private LAN only)"}};
 }
 static Process Start(Dictionary<string,object> scope,bool elevated) {
  string body;
  using(var src=Assembly.GetExecutingAssembly().GetManifestResourceStream("RadioValleyLive.TvPolicy"))
  using(var reader=new StreamReader(src))body=reader.ReadToEnd();
  string data=Convert.ToBase64String(Encoding.UTF8.GetBytes(Json.Serialize(scope)));
  string encoded=Convert.ToBase64String(Encoding.Unicode.GetBytes(body.Replace("SCOPE64",data)));
  string exe=Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe");
  var start=new ProcessStartInfo(exe,"-NoLogo -NoProfile -NonInteractive -EncodedCommand "+encoded){
    UseShellExecute=elevated,WorkingDirectory=Environment.SystemDirectory,CreateNoWindow=!elevated,WindowStyle=ProcessWindowStyle.Minimized};
  if(elevated)start.Verb="runas";
  return Process.Start(start);
 }
 static int Inspect(Dictionary<string,object> scope,bool diagnostic=false) {
  Action<string> trace=step=>{if(diagnostic)Console.Error.WriteLine(step);};
  try {
   using(var p=Start(scope,false)){
    trace("reader-started");
    if(!p.WaitForExit(35000)){trace("reader-timeout");try{p.Kill();}catch{}return Unknown;}
    int code=p.ExitCode;trace("reader-exit "+code);
    return code>=Exact && code<=Changed?code:Unknown;
   }
  }catch(Win32Exception e){trace("reader-start-win32 "+e.NativeErrorCode);return e.NativeErrorCode==1260?Policy:Unknown;}
 }
 static int Query(NamedPipeServerStream channel,Process p) {
  if(p.HasExited)return Unknown;
  channel.WriteByte(63);channel.Flush();
  byte[] reply=new byte[1];
  var pending=channel.ReadAsync(reply,0,1);
  if(!pending.Wait(55000)||pending.Result!=1||(reply[0]==Exact&&p.HasExited))return Unknown;
  return reply[0]>=Exact&&reply[0]<=Changed?reply[0]:Unknown;
 }
 static void Reply(int result){Console.Out.WriteLine(result);Console.Out.Flush();}
 static int Elevated(Dictionary<string,object> scope) {
  var security=new PipeSecurity();
  security.SetAccessRuleProtection(true,false);
  security.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,PipeAccessRights.FullControl,AccessControlType.Allow));
  security.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null),PipeAccessRights.ReadWrite,AccessControlType.Allow));
  string name="RadioValleyTV-"+Guid.NewGuid().ToString("N");
  scope["pipe"]=name;
  using(var pipe=LocalPipe(name,security)){
   var connected=pipe.WaitForConnectionAsync();
   using(var p=Start(scope,true)){
    if(p==null)return Unknown;
    var elapsed=Stopwatch.StartNew();
    while(!connected.Wait(100))if(p.HasExited||elapsed.ElapsedMilliseconds>15000)return Unknown;
    if(p.HasExited)return Unknown;
    uint pid;
    if(!GetNamedPipeClientProcessId(pipe.SafePipeHandle,out pid)||pid!=p.Id||p.HasExited)return Unknown;
    if((int)scope["port"]!=8781){
     int verified=Query(pipe,p);
     if(verified!=Exact)return verified;
     pipe.WriteByte(0);pipe.Flush();
     return p.WaitForExit(8000)&&p.ExitCode==0?Exact:Unknown;
    }
    do {
     int result=Query(pipe,p);
     if(result!=Exact)return result;
     Reply(Exact);
    }while(Console.ReadLine()=="check");
    return -1;
   }
  }
 }
 static int Tv(string mode){
  var scope=Scope(Console.ReadLine());
  if(mode=="--monitor"){
   scope["monitor"]=true;
   return Inspect(scope);
  }
  if(mode=="--remove-tv")scope["remove"]=true;
  int status=Inspect(scope);
  if(mode=="--check")return status==Unknown?Needed:status;
  if(mode=="--remove-tv"){
   if(status==Absent)return Exact;
   if(status!=Exact&&status!=Unknown)return status;
  }else{
   if(status!=Absent&&status!=Unknown)return status;
  }
  Reply(49);
  return Elevated(scope);
 }
 static int Run(bool approve,bool admin=false){
  var scope=Scope(Console.ReadLine(),admin);
  return PolicyDecision.Run(approve,()=>Inspect(scope),()=>{Reply(49);return Elevated(scope);},
        ()=>{Reply(Exact);return Console.ReadLine()=="check";});
 }
 static int Main(string[] args){
  int result=Unknown;
  try{
   Console.SetIn(new StreamReader(Console.OpenStandardInput(),Encoding.UTF8));
   Console.SetOut(new StreamWriter(Console.OpenStandardOutput(),new UTF8Encoding(false)));
   if(args.Length==1&&args[0]=="--diagnose")result=Inspect(Scope(Console.ReadLine()),true);
   else if(args.Length==1&&(args[0]=="--admin-check"||args[0]=="--admin-approve"))result=Run(args[0]=="--admin-approve",true);
   else if(args.Length==1&&(args[0]=="--check"||args[0]=="--approve"||args[0]=="--monitor"||args[0]=="--remove-tv"))result=Tv(args[0]);
  }catch(Win32Exception e){result=PolicyDecision.WindowsError(e.NativeErrorCode);}
  catch(Exception){result=Unknown;}
  if(result>=0)try{Reply(result);}catch{}
  return result<0?0:result;
 }
}
