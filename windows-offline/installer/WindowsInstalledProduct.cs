using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class WindowsInstalledProduct {
 internal const string Product="Radio Valley Live";
 internal const string Helper="RadioValleyUninstall.exe";
 internal const string Tray="RadioValleyTray.exe";
 internal const string Update="Check Radio Valley Updates.cmd";
 internal const string RegistryPath=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\WiseHQ.RadioValleyLive";
 internal const string Marker=".rvl-program-owner";
 internal const string Owner="WiseHQ.RadioValleyLive.Install.v1";
 static readonly StringComparison PathCompare=StringComparison.OrdinalIgnoreCase;
 static string Local {get{return Path.GetFullPath(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData));}}
 internal static string Parent {get{return Path.Combine(Local,"Programs");}}
 internal static string ProgramDirectory {get{return Path.Combine(Parent,Product);}}
 internal static string DataDirectory {get{return Path.Combine(Local,Product);}}

 internal static string Quote(string localPath) {
  if(String.IsNullOrEmpty(localPath)||localPath.IndexOf('"')>=0||localPath.IndexOf('\r')>=0||localPath.IndexOf('\n')>=0)
   throw new IOException("A Windows path was not safe to use.");
  return "\""+localPath+"\"";
 }
 internal static bool Same(string a,string b) {
  return !String.IsNullOrEmpty(a)&&!String.IsNullOrEmpty(b)&&
   String.Equals(Path.GetFullPath(a).TrimEnd(Path.DirectorySeparatorChar),Path.GetFullPath(b).TrimEnd(Path.DirectorySeparatorChar),PathCompare);
 }
 internal static bool Exists(string p) {
  try {File.GetAttributes(p);return true;}
  catch(FileNotFoundException){return false;}
  catch(DirectoryNotFoundException){return false;}
 }
 internal static void Guard(string p) {
  string current=Path.GetFullPath(p);
  while(!String.IsNullOrEmpty(current)) {
   if(Exists(current)&&(File.GetAttributes(current)&FileAttributes.ReparsePoint)!=0)
    throw new IOException("A Radio Valley Live path is a link or junction. Nothing was followed.");
   current=Path.GetDirectoryName(current);
  }
 }
 internal static void CheckTree(string path) {
  Guard(path);
  if(!Directory.Exists(path))return;
  foreach(string p in Directory.EnumerateFileSystemEntries(path)) {
   var attrs=File.GetAttributes(p);
   if((attrs&FileAttributes.ReparsePoint)!=0)throw new IOException("A Radio Valley Live folder contains a link or junction. It was not followed.");
   if((attrs&FileAttributes.Directory)!=0)CheckTree(p);
  }
 }
 internal static void DeleteTree(string path) {
  // Guard before enumeration and again when descending. Never recurse blindly.
  Guard(path);
  if(!Directory.Exists(path))return;
  foreach(string p in Directory.EnumerateFileSystemEntries(path)) {
   var attrs=File.GetAttributes(p);
   if((attrs&FileAttributes.ReparsePoint)!=0)throw new IOException("A linked file was not removed.");
   if((attrs&FileAttributes.Directory)!=0)DeleteTree(p);
   else File.Delete(p);
  }
  Directory.Delete(path,false);
 }
 internal sealed class Gate : IDisposable {
  readonly Mutex mutex;
  internal Gate(Mutex mutex){this.mutex=mutex;}
  public void Dispose(){try{mutex.ReleaseMutex();}finally{mutex.Dispose();}}
 }
 internal static Gate Enter() {
  string user=WindowsIdentity.GetCurrent().User.Value;
  Mutex gate=new Mutex(false,@"Local\WiseHQ.RadioValleyLive.Setup."+user);
  bool owns=false;
  try { try {owns=gate.WaitOne(0);}catch(AbandonedMutexException){owns=true;}
   if(!owns)throw new IOException("Another Radio Valley Live setup or uninstall is running.");
   return new Gate(gate);
  }catch {gate.Dispose();throw;}
 }
 internal static string InspectInstallation() {
  Guard(ProgramDirectory);
  bool program=Exists(ProgramDirectory);
  using(var key=Registry.CurrentUser.OpenSubKey(RegistryPath,false)) {
   if(!program&&key==null)return null;
   if(!program||!Directory.Exists(ProgramDirectory)||!OwnedRegistryKey(key)||
      (string)key.GetValue("UninstallString","")!=Quote(Path.Combine(ProgramDirectory,Helper)))
    throw new IOException("Setup could not verify an owned Windows installation. It did not replace any files.");
   string marker=Path.Combine(ProgramDirectory,Marker);
   string helper=Path.Combine(ProgramDirectory,Helper);
   Guard(marker);Guard(helper);
   if(!File.Exists(marker)||new FileInfo(marker).Length!=Owner.Length||File.ReadAllText(marker,Encoding.ASCII)!=Owner||!File.Exists(helper))
    throw new IOException("Setup could not verify the existing program folder. It was not replaced.");
   string version=key.GetValue("DisplayVersion",null) as string;
   StableVersion(version);
   return version;
  }
 }
 internal static Version StableVersion(string text) {
  if(!Regex.IsMatch(text??"",@"\A(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5}))?\z"))
   throw new IOException("The verified package or installed entry does not have a valid stable version.");
  var parsed=new Version(text);
  return new Version(parsed.Major,parsed.Minor,Math.Max(0,parsed.Build));
 }
 internal static void RequireNewer(string installed,string candidate) {
  var from=StableVersion(installed);
  var to=StableVersion(candidate);
  if(to==from)throw new IOException("This version is already installed. Setup made no changes; same-version reinstall is not supported.");
  if(to<from)throw new IOException("This package is older than the installed version. Setup made no changes.");
 }
 static bool OwnedRegistryKey(RegistryKey key) {
  return key!=null&&(string)key.GetValue("WiseHQOwner","")==Owner&&
   Same((string)key.GetValue("InstallLocation",""),ProgramDirectory);
 }
 static bool RegistrationMatches() {
  using(var key=Registry.CurrentUser.OpenSubKey(RegistryPath,false))return OwnedRegistryKey(key);
 }
 static void RemoveRegistration() {
  if(RegistrationMatches())Registry.CurrentUser.DeleteSubKey(RegistryPath,false);
 }
 static void Register(string version) {
  StableVersion(version);
  using(var existing=Registry.CurrentUser.OpenSubKey(RegistryPath,false))
   if(existing!=null)throw new IOException("A Windows Installed Apps entry already exists.");
  try {
   using(var key=Registry.CurrentUser.CreateSubKey(RegistryPath)) {
    key.SetValue("InstallLocation",ProgramDirectory,RegistryValueKind.String);
    key.SetValue("WiseHQOwner",Owner,RegistryValueKind.String);
    key.SetValue("DisplayName",Product,RegistryValueKind.String);
    key.SetValue("Publisher","Radio Valley Live",RegistryValueKind.String);
    key.SetValue("DisplayVersion",version,RegistryValueKind.String);
    key.SetValue("DisplayIcon",Quote(Path.Combine(ProgramDirectory,"RadioValleyLive.ico")) + ",0",RegistryValueKind.String);
    key.SetValue("UninstallString",Quote(Path.Combine(ProgramDirectory,Helper)),RegistryValueKind.String);
    key.SetValue("NoModify",1,RegistryValueKind.DWord);
    key.SetValue("NoRepair",1,RegistryValueKind.DWord);
   }
  }catch {try{RemoveRegistration();}catch{}throw;}
 }
 struct Link {
  internal readonly string File, Target, Args;
  internal Link(string folder,string name,string file,string args) {
   if(String.IsNullOrEmpty(folder))throw new IOException("Windows did not provide a Start menu folder.");
   File=Path.Combine(folder,name+".lnk");Target=Path.Combine(ProgramDirectory,file);Args=args;
  }
 }
 static Link[] Links() {
  string start=Environment.GetFolderPath(Environment.SpecialFolder.Programs);
  string boot=Environment.GetFolderPath(Environment.SpecialFolder.Startup);
  return new[]{new Link(start,Product,Tray,""),new Link(start,"Check for Radio Valley Updates",Update,""),
   new Link(boot,Product,Tray,"--startup")};
 }
 static dynamic OpenShortcut(string file) {
  dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
  return shell.CreateShortcut(file);
 }
 static bool LinkMatches(Link entry,dynamic link) {
  return Same((string)link.TargetPath,entry.Target)&&String.Equals((string)link.Arguments,entry.Args,StringComparison.Ordinal);
 }
 static void AddLink(Link entry) {
  Guard(entry.File);
  Directory.CreateDirectory(Path.GetDirectoryName(entry.File));
  if(Exists(entry.File))return; // Never replace somebody else’s shortcut.
  dynamic link=OpenShortcut(entry.File);
  link.TargetPath=entry.Target;
  link.Arguments=entry.Args;
  link.WorkingDirectory=ProgramDirectory;
  link.Description=Product;
  link.IconLocation=Path.Combine(ProgramDirectory,"RadioValleyLive.ico")+",0";
  link.Save();
 }
 static void CleanLinks() {
  foreach(var entry in Links()) {
   try {
    Guard(entry.File);
    if(Exists(entry.File)&&LinkMatches(entry,OpenShortcut(entry.File)))File.Delete(entry.File);
   }catch(IOException){}catch(UnauthorizedAccessException){}catch(System.Runtime.InteropServices.COMException){}
  }
 }
 static void WriteNew(string path,byte[] bytes) {
  Guard(path);
  using(var file=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None))file.Write(bytes,0,bytes.Length);
 }
 internal const string PreviousProgram="previous-program";

 static void WalkVerifiedFiles(string root,string path,HashSet<string> remaining) {
  Guard(path);
  foreach(string entry in Directory.EnumerateFileSystemEntries(path)) {
   var attributes=File.GetAttributes(entry);
   if((attributes&FileAttributes.ReparsePoint)!=0)
    throw new IOException("The Windows package contained a linked path.");
   if((attributes&FileAttributes.Directory)!=0)WalkVerifiedFiles(root,entry,remaining);
   else {
    string rel=entry.Substring(root.Length+1).Replace(Path.DirectorySeparatorChar,'/');
    if(rel=="SHA256SUMS.txt")continue;
    if(!remaining.Remove(rel))throw new IOException("The Windows package had unlisted or duplicate files.");
   }
  }
 }
 internal static void VerifyPayloadManifest(string staged) {
  string stagedPath=Path.GetFullPath(staged).TrimEnd(Path.DirectorySeparatorChar);
  string manifest=Path.Combine(stagedPath,"SHA256SUMS.txt");
  Guard(manifest);
  if(!File.Exists(manifest)||new FileInfo(manifest).Length>2*1024*1024)
   throw new IOException("The Windows package integrity manifest is missing or too large.");
  var checkedPaths=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
  using(var hashes=SHA256.Create()) {
   foreach(string line in File.ReadLines(manifest,new UTF8Encoding(false,true))) {
    if(checkedPaths.Count>=7500||line.Length<67||line.Substring(64,2)!="  ")
     throw new IOException("The Windows package integrity manifest is invalid.");
    string expected=line.Substring(0,64);
    string rel=line.Substring(66);
    if(!Regex.IsMatch(expected,@"\A[a-f0-9]{64}\z")||rel=="SHA256SUMS.txt"||rel.IndexOfAny(new[]{'\\',':','?','*','"','<','>','|'})>=0)
     throw new IOException("The Windows package integrity manifest is invalid.");
    foreach(string part in rel.Split('/')){
     if(part.Length==0||part=="."||part==".."||part.EndsWith(".")||part.EndsWith(" "))
      throw new IOException("The Windows package contained an invalid file path.");
     foreach(char b in part)if(char.IsControl(b))throw new IOException("The Windows package contained an invalid file path.");
    }
    string file=Path.GetFullPath(Path.Combine(stagedPath,rel.Replace('/',Path.DirectorySeparatorChar)));
    if(!file.StartsWith(stagedPath+Path.DirectorySeparatorChar,PathCompare)||!checkedPaths.Add(rel))
     throw new IOException("The Windows package had duplicate or invalid paths.");
    Guard(file);
    if(!File.Exists(file))throw new IOException("The Windows package was incomplete.");
    using(var stream=File.OpenRead(file)) {
     string actual=BitConverter.ToString(hashes.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
     if(!String.Equals(actual,expected,StringComparison.Ordinal))
      throw new IOException("The files in the verified Windows package did not match their checksums.");
    }
   }
  }
  if(checkedPaths.Count==0)throw new IOException("The Windows package manifest was empty.");
  WalkVerifiedFiles(stagedPath,stagedPath,checkedPaths);
  if(checkedPaths.Count!=0)throw new IOException("The Windows package was incomplete.");
 }
 static void PrepareProgram(string staged) {
  CheckTree(staged);
  if(!Directory.Exists(staged)||!File.Exists(Path.Combine(staged,Tray))||
     !File.Exists(Path.Combine(staged,"runtime","python.exe")))
   throw new IOException("The verified application payload is incomplete.");
  WriteNew(Path.Combine(staged,Marker),Encoding.ASCII.GetBytes(Owner));
  using(var src=Assembly.GetExecutingAssembly().GetManifestResourceStream("RadioValleyLive.uninstall.exe")) {
   if(src==null||src.Length<1024||src.Length>524288)throw new IOException("The small uninstall component is missing.");
   string helper=Path.Combine(staged,Helper);
   Guard(helper);
   using(var to=new FileStream(helper,FileMode.CreateNew,FileAccess.Write,FileShare.None))src.CopyTo(to);
  }
  CheckTree(staged);
 }
 static void CheckWorkspace(string workspace) {
  Guard(workspace);
  if(!Same(Path.GetDirectoryName(workspace),Parent)||
     !Regex.IsMatch(Path.GetFileName(workspace),@"\A\.RadioValleySetup-[0-9a-f]{32}\z"))
   throw new IOException("Setup staging was not on the application volume.");
 }
 internal static void CleanupWorkspace(string workspace,bool committed) {
  if(workspace==null)return;
  CheckWorkspace(workspace);
  // If rollback was blocked, keep the only known-good program intact.
  if(!committed&&Exists(Path.Combine(workspace,PreviousProgram)))return;
  DeleteTree(workspace);
 }
 static void ChangeRegistryVersion(string expected,string replacement) {
  using(var key=Registry.CurrentUser.OpenSubKey(RegistryPath,true)) {
   if(!OwnedRegistryKey(key)||!String.Equals(key.GetValue("DisplayVersion",null) as string,expected,StringComparison.Ordinal))
    throw new IOException("The Windows Installed Apps entry changed during setup.");
   key.SetValue("DisplayVersion",replacement,RegistryValueKind.String);
  }
 }
 static void RollbackRegistryVersion(string before,string after) {
  using(var key=Registry.CurrentUser.OpenSubKey(RegistryPath,true)) {
   if(!OwnedRegistryKey(key))throw new IOException("The Installed Apps entry could not be restored automatically.");
   var version=key.GetValue("DisplayVersion",null) as string;
   if(version==before)return;
   if(version!=after)throw new IOException("The Installed Apps version changed outside Setup.");
   key.SetValue("DisplayVersion",before,RegistryValueKind.String);
  }
 }
 internal static void SwapVerifiedPrograms(string active,string staged,string prior,Action update,Action rollback) {
  bool movedOld=false,movedNew=false,mayHaveChangedMetadata=false;
  try {
   Guard(active);Guard(staged);Guard(prior);
   Directory.Move(active,prior);movedOld=true;
   Directory.Move(staged,active);movedNew=true;
   mayHaveChangedMetadata=true;
   update();
  }catch {
   // Put the replacement aside before putting back the original directory.
   // Never overwrite a newly appeared path, even during an attempted rollback.
   Exception failure=null;
   try {
    if(movedNew){Guard(active);Guard(staged);Directory.Move(active,staged);}
    if(movedOld){Guard(prior);Guard(active);Directory.Move(prior,active);}
   }catch(Exception e){failure=e;}
   if(mayHaveChangedMetadata&&failure==null)try{rollback();}catch(Exception e){failure=e;}
   if(failure!=null)throw new IOException("Setup could not automatically restore the previous installation. Its files were kept. Contact support.",failure);
   throw;
  }
 }
 internal static bool Complete(string workspace,string staged,string installed,string version,bool startup) {
  StableVersion(version);
  CheckWorkspace(workspace);
  string full=Path.GetFullPath(staged);
  if(!full.StartsWith(Path.GetFullPath(workspace)+Path.DirectorySeparatorChar,PathCompare))
   throw new IOException("Setup did not recognize the staged application folder.");
  if(InspectInstallation()!=installed)throw new IOException("The existing installation changed while Setup was preparing.");
  if(installed!=null)RequireNewer(installed,version);
  PrepareProgram(full);
  if(installed==null) {
   Directory.Move(full,ProgramDirectory);
   try {
    var links=Links();AddLink(links[0]);AddLink(links[1]);if(startup)AddLink(links[2]);
    Register(version);
   }catch {
    try{CleanLinks();}catch{}
    try{RemoveRegistration();}catch{}
    try{CheckTree(ProgramDirectory);DeleteTree(ProgramDirectory);}catch{}
    throw;
   }
   return false;
  }
  // All verification and staging have completed. No code in this branch
  // opens the user-data directory or replaces existing links/preferences.
  CheckTree(ProgramDirectory);
  bool wasRunning=false;
  try {
   StopOwnProcesses(()=>wasRunning=true);
   SwapVerifiedPrograms(ProgramDirectory,full,Path.Combine(workspace,PreviousProgram),
    ()=>ChangeRegistryVersion(installed,version),()=>RollbackRegistryVersion(installed,version));
  }catch {
   // Restart only an earlier running tray, and only if the original path and
   // metadata were restored. Otherwise leave the known-good backup untouched.
   if(wasRunning)try {if(InspectInstallation()==installed&&!Exists(Path.Combine(workspace,PreviousProgram)))LaunchTray();}catch{}
   throw;
  }
  return wasRunning;
 }
 internal static void LaunchTray(bool waitForWindow=false) {
  var tray=Path.Combine(ProgramDirectory,Tray);
  Guard(tray);
  using(var launch=Process.Start(new ProcessStartInfo(tray){WorkingDirectory=ProgramDirectory,UseShellExecute=true})){
   if(waitForWindow&&launch!=null)try{launch.WaitForInputIdle(12000);}catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}
  }
 }
 internal static void SetNewPreferences(bool updates,bool wallboardLan,bool adminLan) {
  Guard(DataDirectory);
  string destination=Path.Combine(DataDirectory,"tray-settings.json");
  Guard(destination);
  Directory.CreateDirectory(DataDirectory);
  string scratch=Path.Combine(DataDirectory,".tray-settings-"+Guid.NewGuid().ToString("N")+".tmp");
  try {
   if(Exists(destination)){
    if(new FileInfo(destination).Length>8192)throw new IOException("Check existing preferences.");
    try {
     var json=new System.Web.Script.Serialization.JavaScriptSerializer {MaxJsonLength=8192,RecursionLimit=8};
     var preferences=json.Deserialize<Dictionary<string,object>>(File.ReadAllText(destination,Encoding.UTF8));
     if(preferences==null)throw new IOException("Check existing preferences.");
     preferences["shareTvRequested"]=false;
     preferences["wallboardLanRequested"]=wallboardLan;
     preferences["adminLanRequested"]=adminLan;
     preferences["automaticUpdateChecks"]=updates;
     WriteNew(scratch,Encoding.UTF8.GetBytes(json.Serialize(preferences)));
     File.Replace(scratch,destination,null);
     return;
    }catch(ArgumentException){throw new IOException("Check existing preferences.");}
    catch(InvalidOperationException){throw new IOException("Check existing preferences.");}
   }
   WriteNew(scratch,Encoding.ASCII.GetBytes("{\"automaticUpdateChecks\":"+(updates?"true":"false")+",\"shareTvRequested\":false,\"wallboardLanRequested\":"+(wallboardLan?"true":"false")+",\"adminLanRequested\":"+(adminLan?"true":"false")+"}"));
   try{File.Move(scratch,destination);}catch(IOException){if(!Exists(destination))throw;}
  }finally{try{File.Delete(scratch);}catch{}}
 }
 internal static bool ExactProgramPath(string path,string root) {
  foreach(string name in new[]{Tray,@"runtime\python.exe",@"runtime\pythonw.exe",@"runtime\go2rtc\go2rtc.exe"})
   if(Same(path,Path.Combine(root,name)))return true;
  return false;
 }

 static void StopOwnProcesses(Action trayStopped=null) {
  int session=Process.GetCurrentProcess().SessionId;
  foreach(string name in new[]{"RadioValleyTray","python","pythonw","go2rtc"}) {
   foreach(Process proc in Process.GetProcessesByName(name))using(proc) {
    bool ours=false;
    try {
     if(proc.SessionId!=session||!ExactProgramPath(proc.MainModule.FileName,ProgramDirectory))continue;
     ours=true;
     if(!proc.HasExited){
      proc.Kill();
      if(name=="RadioValleyTray"&&trayStopped!=null)trayStopped();
      if(!proc.WaitForExit(3500))throw new IOException("Close Radio Valley Live and try again.");
     }
    }catch(InvalidOperationException){}
     catch(System.ComponentModel.Win32Exception e){
      if(ours)throw new IOException("Close the running Radio Valley Live app and try again.",e);
      // Another user's process could not be inspected. Never select it by guessed PID.
     }
   }
  }
 }

#if RVL_UNINSTALL
 static string Scratch(string id) {
  if(!Regex.IsMatch(id??"",@"\A[a-f0-9]{32}\z"))throw new IOException("Invalid uninstall request.");
  return Path.Combine(Parent,".RadioValleyRemove-"+id);
 }
 static void VerifyInstalled() {
  Guard(ProgramDirectory);
  string marker=Path.Combine(ProgramDirectory,Marker);
  Guard(marker);
  if(!RegistrationMatches()||!File.Exists(marker)||new FileInfo(marker).Length!=Owner.Length||
   File.ReadAllText(marker,Encoding.ASCII)!=Owner)
   throw new IOException("Windows could not verify this Radio Valley Live installation.");
 }
 static void CleanupWorker(string dir) {
  // Fixed, local, literal paths only. The worker cannot delete itself while loaded.
  string ps=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),@"WindowsPowerShell\v1.0\powershell.exe");
  string script=@"
$ErrorActionPreference='Stop'
$p=$env:RVL_REMOVE_WORKER
if ((Split-Path -Leaf $p) -notmatch '^\.RadioValleyRemove-[0-9a-f]{32}$') { exit 1 }
for ($i=0;$i -lt 16;$i++) {
  try {
    if ((Get-Item -LiteralPath $p).Attributes -band [IO.FileAttributes]::ReparsePoint) { exit 1 }
    $exe=Join-Path $p 'RadioValleyUninstall.exe'
    $item=Get-Item -LiteralPath $exe
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { exit 1 }
    [IO.File]::Delete($exe)
    [IO.Directory]::Delete($p,$false)
    exit 0
  } catch { Start-Sleep -Milliseconds 400 }
}
";
  try {
   var start=new ProcessStartInfo(ps,"-NoLogo -NoProfile -NonInteractive -EncodedCommand "+Convert.ToBase64String(Encoding.Unicode.GetBytes(script)));
   start.UseShellExecute=false;start.CreateNoWindow=true;start.EnvironmentVariables["RVL_REMOVE_WORKER"]=dir;
   using(var proc=Process.Start(start)){}
  }catch{}
 }
 static int Worker(string id,bool removeData) {
  string dir=Scratch(id);
  string self=Assembly.GetExecutingAssembly().Location;
  if(!Same(self,Path.Combine(dir,Helper)))throw new IOException("Invalid uninstall worker.");
  Guard(self);
  try {
   using(var gate=Enter()) {
    VerifyInstalled();
    string original=Path.Combine(ProgramDirectory,Helper);
    Guard(original);
    if(!File.Exists(original)||!StructuralComparisonsEqual(File.ReadAllBytes(original),File.ReadAllBytes(self)))
     throw new IOException("The uninstall component was not verified.");
    CheckTree(ProgramDirectory);
    if(removeData)CheckTree(DataDirectory);
    StopOwnProcesses();
    if(File.Exists(Path.Combine(DataDirectory,"network-tls","scopes.json"))||File.Exists(Path.Combine(DataDirectory,"network-tls","pending-tv.json"))){
     string python=Path.Combine(ProgramDirectory,"runtime","python.exe");
     string launcher=Path.Combine(ProgramDirectory,"scripts","launch_windows.py");
     Guard(python);Guard(launcher);
     var start=new ProcessStartInfo(python,"-I -B "+Quote(launcher)+" --tv-guide uninstall-tv"){
       UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=ProgramDirectory};
     using(var p=Process.Start(start)){
      if(!p.WaitForExit(210000)||p.ExitCode!=0)
       throw new IOException("The TV rule could not be verified and removed. The app was kept. Check Windows permission and retry uninstall.");
     }
    }
    // Move only the verified application directory. An unrelated install
    // cannot be targeted by arguments. Keeping settings never changes that path.
    string appBackup=Path.Combine(dir,"program");
    RelocateProgram(appBackup);
    try {
     CleanLinks();
     RemoveRegistration();
    }catch {
     if(!Exists(ProgramDirectory)&&Directory.Exists(appBackup))Directory.Move(appBackup,ProgramDirectory);
     throw;
    }
    DeleteTree(appBackup);
    if(removeData) {
     try{DeleteTree(DataDirectory);}
     catch(IOException){MessageBox.Show("The app was removed, but some settings could not be removed. They are still in your Radio Valley Live data folder.",Product,MessageBoxButtons.OK,MessageBoxIcon.Warning);return 1;}
     catch(UnauthorizedAccessException){MessageBox.Show("The app was removed, but Windows would not remove some settings.",Product,MessageBoxButtons.OK,MessageBoxIcon.Warning);return 1;}
    }
   }
   MessageBox.Show(removeData?"Radio Valley Live and its settings were removed.":"Radio Valley Live was removed. Your settings were kept.",Product,MessageBoxButtons.OK,MessageBoxIcon.Information);
   return 0;
  }finally{CleanupWorker(dir);}
 }
 static void RelocateProgram(string appBackup) {
  // The parent might still be closing the installed uninstaller executable.
  // Only wait on the same exact product path, then fail without guessing.
  for(int attempt=0; ; attempt++) {
   Guard(ProgramDirectory);Guard(appBackup);
   try{Directory.Move(ProgramDirectory,appBackup);return;}
   catch(IOException){if(attempt>=12)throw;Thread.Sleep(125);}
  }
 }
 static bool StructuralComparisonsEqual(byte[] a,byte[] b) {
  if(a.Length!=b.Length||a.Length>524288)return false;
  int difference=0;for(int i=0;i<a.Length;i++)difference|=a[i]^b[i];
  return difference==0;
 }
 static bool Confirm(out bool remove) {
  using(var form=new Form { Text="Uninstall Radio Valley Live",ClientSize=new Size(510,177),StartPosition=FormStartPosition.CenterScreen,
    FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false }) {
   form.Controls.Add(new Label{Left=18,Top=18,Width=474,Height=44,Text="Remove Radio Valley Live and its exact Private TV rule? Windows may request permission. Other settings are kept unless selected below."});
   var reset=new CheckBox{Left=18,Top=72,Width=474,Text="Delete my saved settings, camera addresses and other local app data"};
   var ok=new Button{Left=300,Top=123,Width=94,Text="Uninstall",DialogResult=DialogResult.OK};
   var cancel=new Button{Left=404,Top=123,Width=88,Text="Cancel",DialogResult=DialogResult.Cancel};
   form.Controls.AddRange(new Control[]{reset,ok,cancel});form.AcceptButton=cancel;form.CancelButton=cancel;
   bool result=form.ShowDialog()==DialogResult.OK;
   remove=result&&reset.Checked;
   return result;
  }
 }
 [STAThread] static int Uninstall(string[] args) {
  try {
   Application.EnableVisualStyles();
   if(args.Length==3&&args[0]=="--worker"&&(args[2]=="0"||args[2]=="1"))return Worker(args[1],args[2]=="1");
   if(args.Length!=0||!Same(Assembly.GetExecutingAssembly().Location,Path.Combine(ProgramDirectory,Helper)))
    throw new IOException("Open Uninstall from Windows Settings → Apps → Installed Apps.");
   VerifyInstalled();
   bool remove;
   if(!Confirm(out remove))return 2;
   string id=Guid.NewGuid().ToString("N"),dir=Scratch(id);
   Guard(dir);
   if(Exists(dir))throw new IOException("Could not create a private uninstall work folder.");
   Directory.CreateDirectory(dir);
   string worker=Path.Combine(dir,Helper);
   try {
    File.Copy(Assembly.GetExecutingAssembly().Location,worker,false);
    using(var proc=Process.Start(new ProcessStartInfo(worker,"--worker "+id+" "+(remove?"1":"0")){UseShellExecute=false,WorkingDirectory=dir})) {}
   }catch {try{DeleteTree(dir);}catch{}throw;}
   return 0;
  }catch(Exception e){MessageBox.Show(e.Message,"Radio Valley Live could not uninstall",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
 }
 // Entry point exists only in the separately compiled small helper.
 [STAThread] static int Main(string[] args) {return Uninstall(args);}
#endif
}
