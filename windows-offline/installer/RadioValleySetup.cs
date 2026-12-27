using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;
[assembly: AssemblyTitle("Radio Valley Live Offline Setup")]
[assembly: AssemblyFileVersion("1.3.0.0")]
[assembly: AssemblyVersion("1.3.0.0")]

sealed class InstallerOptions : Form {
 internal readonly CheckBox StartNow, StartAtSignIn, AutomaticUpdates, ShareTV, ShareAdmin;
 readonly Panel body=new Panel {AutoScroll=true}, footer=new Panel(), hero=new Panel();
 readonly Button install=new Button {Text="Install", DialogResult=DialogResult.OK}, cancel=new Button {Text="Cancel", DialogResult=DialogResult.Cancel};
 readonly Bitmap art, emblem;
 static Bitmap Resource(string name){
  using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("RadioValleyLive."+name))
  using(var b=new Bitmap(s))return new Bitmap(b);
 }
 internal InstallerOptions(){
  AutoScaleMode=AutoScaleMode.None;
  Text="Radio Valley Live Offline Setup · 1.3.0 RC1 (test)";
  StartPosition=FormStartPosition.CenterScreen; MinimizeBox=false;
  BackColor=Color.FromArgb(9,23,38);ForeColor=Color.FromArgb(230,246,255);
  Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
  art=Resource("banner");emblem=Resource("emblem");
  hero.Paint+=DrawHero;
  Controls.AddRange(new Control[]{body,hero,footer});
  body.Controls.Add(new Label{Text="Install for this Windows account. Python is included."});
  StartNow=Option("Start Radio Valley Live now");StartNow.Checked=true;
  StartAtSignIn=Option("Start when I sign in to Windows");
  AutomaticUpdates=Option("Check for updates automatically (notification only)");
  ShareTV=Option("Set up read-only TV sharing on my home network");
  body.Controls.Add(new Label {Text="Choose the Private adapter and approve TV access in the tray. Anyone on that subnet can see Home unless Guest Mode is enabled. Never forward the port."});
  ShareAdmin=Option("Set up optional LAN Admin with automatic HTTPS");
  body.Controls.Add(new Label {Text="Leave off for local Admin. LAN Admin creates a unique certificate on this PC after confirmation. Browsers may warn. TV sharing is separate."});
  foreach(var b in new[]{install,cancel}){
   b.BackColor=b==install?Color.FromArgb(24,84,115):Color.FromArgb(28,51,70);
   b.ForeColor=Color.White;b.FlatStyle=FlatStyle.Flat;footer.Controls.Add(b);
  }
  AcceptButton=install;CancelButton=cancel;
  Shown+=delegate{Fit();};
  DpiChanged+=delegate{BeginInvoke((Action)Fit);};
  ClientSize=new Size(680,550);
  Resize+=delegate{Arrange();};
 }
 CheckBox Option(string s){var box=new CheckBox{Text=s,UseVisualStyleBackColor=false};body.Controls.Add(box);return box;}
 [System.Runtime.InteropServices.DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr window);
 int dpi=96;
 int Px(int n){return SetupLayout.Pixels(n,dpi);}
 SetupLayout layout;
 Font uiFont;
 void Fit(){
  dpi=Math.Max(96,(int)GetDpiForWindow(Handle));
  var prior=uiFont;
  Font=uiFont=new Font("Segoe UI",Px(14),FontStyle.Regular,GraphicsUnit.Pixel);
  prior?.Dispose();
  var area=Screen.FromControl(this).WorkingArea;
  MinimumSize=Size.Empty;
  int w=Math.Min(Px(680),area.Width-Px(32)), h=Math.Min(Px(550),area.Height-Px(64));
  MinimumSize=SizeFromClientSize(new Size(Math.Min(w,Px(390)),Math.Min(h,Px(274))));
  if(WindowState==FormWindowState.Normal){
   ClientSize=new Size(w,h);Location=new Point(area.Left+(area.Width-Width)/2,area.Top+(area.Height-Height)/2);
  }
  Arrange();
 }
 void Arrange(){
  if(WindowState==FormWindowState.Minimized)return;
  int w=ClientSize.Width,h=ClientSize.Height,p=Px(18),gap=Px(10);
  layout=new SetupLayout(w,h,dpi,Font.Height,TextRenderer.MeasureText("Cancel",Font).Width);
  int top=layout.top,bottom=layout.bottom,bw=layout.bw,bh=layout.bh;
  hero.SetBounds(0,0,w,top);hero.Invalidate();
  footer.SetBounds(0,bottom,w,h-bottom);
  cancel.SetBounds(layout.cancelX,gap,bw,bh);install.SetBounds(layout.installX,gap,bw,bh);
  body.SetBounds(0,top,w,bottom-top);
  body.SuspendLayout();body.AutoScrollPosition=Point.Empty;
  int y=gap;
  foreach(Control c in body.Controls){
   int inset=c is CheckBox||c==body.Controls[0]?0:Px(21);
   int width=Math.Max(10,w-2*p-inset-SystemInformation.VerticalScrollBarWidth);
   int height=TextRenderer.MeasureText(c.Text,Font,new Size(Math.Max(10,width-Px(c is CheckBox?38:8)),int.MaxValue),TextFormatFlags.WordBreak|TextFormatFlags.NoPrefix).Height;
   c.SetBounds(p+inset,y,width,Math.Max(height,Px(18))+Px(6));y+=c.Height+gap;
  }
  body.AutoScrollMinSize=new Size(0,y);body.ResumeLayout();
 }
 static void FitText(Graphics g,string s,Rectangle box,int size,FontStyle style,Color color){
  var flags=TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding|TextFormatFlags.SingleLine|TextFormatFlags.VerticalCenter;
  for(int i=size;i>=5;i--)using(var f=new Font("Segoe UI",i,style,GraphicsUnit.Pixel)){
   var measured=TextRenderer.MeasureText(g,s,f,Size.Empty,flags);
   if(measured.Width+4>box.Width || measured.Height>box.Height)continue;
   TextRenderer.DrawText(g,s,f,box,color,flags);return;
  }
 }
 void DrawHero(object sender,PaintEventArgs e){
  var g=e.Graphics;int w=hero.Width,h=hero.Height,p=Px(16);
  if(layout==null||h<20||w<100)return;
  g.InterpolationMode=System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
  int aw=Math.Min(w,art.Width*h/art.Height),ah=aw*art.Height/art.Width;
  g.Clear(Color.Black);g.DrawImage(art,w-aw,(h-ah)/2,aw,ah);
  using(var shade=new SolidBrush(Color.FromArgb(62,0,12,26)))g.FillRectangle(shade,0,0,w,h);
  int side=layout.side,x=layout.textX, badge=layout.badge, y=h*56/100;
  g.DrawImage(emblem,p,(h-side)/2,side,side);
  FitText(g,"RADIO VALLEY LIVE",new Rectangle(x,h/10,w-x-p,y-h/10),Px(34),FontStyle.Bold,Color.FromArgb(225,247,255));
  var r=new Rectangle(x,y,badge,Math.Min(h/3,Px(26)));
  using(var fill=new SolidBrush(Color.FromArgb(19,82,126)))g.FillRectangle(fill,r);
  r.Inflate(-Px(5),0);FitText(g,"VAL",r,Px(13),FontStyle.Bold,Color.FromArgb(202,237,255));
  x=layout.captionX;
  FitText(g,"“Up next: a progress bar. It’s a slow news day.”",new Rectangle(x,y,w-x-p,r.Height),Px(15),FontStyle.Italic,Color.White);
 }
 protected override void Dispose(bool disposing){if(disposing){art?.Dispose();emblem?.Dispose();uiFont?.Dispose();}base.Dispose(disposing);}
}
static class Setup {
 const string Expected="3ef4e98692d7065d5b20372f0899cca84ba763c87b8229ca9bed172593d2b5bb";
 static string ProgramDirectory {get{return WindowsInstalledProduct.ProgramDirectory;}}
 static ProgressWindow progress;
 static void BeginProgress(){
  var shown=new System.Threading.ManualResetEventSlim();
  var thread=new System.Threading.Thread(delegate(){
   try{
    using(var icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath))
    using(var window=new ProgressWindow("Installing Radio Valley Live","Preparing the application folder and checking the bundled files.",icon)){
     window.Shown+=delegate{progress=window;shown.Set();};
     Application.Run(window);
    }
   }finally{shown.Set();}
  });
  thread.IsBackground=true;
  thread.SetApartmentState(System.Threading.ApartmentState.STA);
  thread.Start();
  if(!shown.Wait(8000)||progress==null)throw new IOException("Setup could not open its progress window.");
 }
 static string currentStage="Initialization";
 static string SafeErrorLog(Exception error) {
  try {
   string path=Path.Combine(Path.GetTempPath(),"RadioValleySetup-"+DateTime.UtcNow.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,8)+".log");
   WindowsInstalledProduct.Guard(path);
   using(var stream=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.Read))
   using(var writer=new StreamWriter(stream,Encoding.UTF8)){
    writer.WriteLine("Radio Valley Live offline setup");writer.WriteLine("UTC: "+DateTime.UtcNow.ToString("o"));writer.WriteLine("Stage: "+currentStage);
    for(Exception e=error;e!=null;e=e.InnerException)writer.WriteLine(e.GetType().Name+" HRESULT=0x"+e.HResult.ToString("X8"));
   }
   return path;
  }catch{return null;}
 }
 static void Stage(string title,string detail){
  currentStage=title;
  var window=progress;
  if(window!=null&&!window.IsDisposed)window.Invoke(new Action(()=>window.Stage(title,detail)));
 }
 static void FinishProgress(){
  var window=progress;
  progress=null;
  if(window!=null&&!window.IsDisposed)window.Invoke(new Action(()=>window.Dispose()));
 }
 [STAThread] static int Main() {
  string temp=null;
  bool committed=false;
  WindowsInstalledProduct.Gate guard=null;
  try {
   Application.EnableVisualStyles();
   guard=WindowsInstalledProduct.Enter();
   string installed=WindowsInstalledProduct.InspectInstallation();
   bool start=false, startup=false, updates=false, share=false, adminLan=false;
   if(installed==null)using(var form=new InstallerOptions()){
    if(form.ShowDialog()!=DialogResult.OK)return 2;
    BeginProgress();
    start=form.StartNow.Checked;startup=form.StartAtSignIn.Checked;updates=form.AutomaticUpdates.Checked;share=form.ShareTV.Checked;adminLan=form.ShareAdmin.Checked;
   }
   else if(MessageBox.Show("Check for a verified upgrade for Radio Valley Live "+installed+"? The existing app can keep running while Setup prepares it.","Radio Valley Live Upgrade",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return 2;
   Directory.CreateDirectory(WindowsInstalledProduct.Parent);
   temp=Path.Combine(WindowsInstalledProduct.Parent,".RadioValleySetup-"+Guid.NewGuid().ToString("N"));
   WindowsInstalledProduct.Guard(temp);
   Directory.CreateDirectory(temp);
   string zip=Path.Combine(temp,"payload.zip");
   using(Stream src=Assembly.GetExecutingAssembly().GetManifestResourceStream("RadioValleyLive.payload.zip")){
    if(src==null)throw new InvalidDataException("Bundled payload is missing.");
    using(FileStream sink=File.Create(zip))src.CopyTo(sink);
   }
   using(var sha=SHA256.Create())using(var f=File.OpenRead(zip)){
    if(!String.Equals(BitConverter.ToString(sha.ComputeHash(f)).Replace("-",""),Expected,StringComparison.OrdinalIgnoreCase))
     throw new InvalidDataException("Bundled payload did not match its checksum.");
   }
   Stage("Unpacking Radio Valley Live","Copying the application, its runtime and the local camera relay. No extra downloads are needed.");
   string extracted=Path.Combine(temp,"extracted");
   ZipFile.ExtractToDirectory(zip,extracted);
   string srcRoot=Path.Combine(extracted,"Radio Valley Live");
   if(!File.Exists(Path.Combine(srcRoot,"RadioValleyTray.exe"))||!File.Exists(Path.Combine(srcRoot,"Check Radio Valley Updates.cmd")))
    throw new InvalidDataException("The bundled tray or update checker is missing.");
   const string packageVersion="1.3.0";
   string staged=srcRoot;
   Stage("Verifying the installation","Checking each file against the bundled manifest before registering the application.");
   WindowsInstalledProduct.VerifyPayloadManifest(staged);
   if(installed!=null){
    WindowsInstalledProduct.RequireNewer(installed,packageVersion);
    if(MessageBox.Show("Upgrade Radio Valley Live "+installed+" → "+packageVersion+"? Setup will close only this app. Your settings and startup shortcuts will not change.",
      "Radio Valley Live Upgrade",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return 2;
   }
   Stage(installed==null?"Finishing installation":"Stopping and updating Radio Valley Live",installed==null?"Registering the app, adding your shortcuts and saving startup choices.":"Setup closes only this app, waits for Windows to release the old program folder and preserves your settings.");
   bool previousTray=WindowsInstalledProduct.Complete(temp,staged,installed,packageVersion,startup);
   committed=true;
   string note=null;
   if(installed==null){
    try {WindowsInstalledProduct.SetNewPreferences(updates,share,adminLan);}
    catch(IOException){note="Installed. Your startup preferences could not be saved; set them from Radio Valley Live.";}
    catch(UnauthorizedAccessException){note="Installed. Windows did not allow startup preferences to be saved.";}
   }
   if(note!=null)start=false;
   if(start||previousTray){
    Stage("Starting Radio Valley Live","Opening the tray and preparing your local Admin setup.");
    try {WindowsInstalledProduct.LaunchTray(progress!=null);}
    catch(System.ComponentModel.Win32Exception){note="Setup completed. Open Radio Valley Live from the Start menu when ready.";}
   }
   FinishProgress();
   if(note!=null||!(start||previousTray))MessageBox.Show(note??(installed==null?
     "Installed. The station is not running. Open Radio Valley Live from Start to set your password."+(share?" Choose your home adapter in TV sharing and confirm access.":"")+(adminLan?" Confirm Admin sharing separately in the tray. HTTPS setup is automatic.":"") :
     "Radio Valley Live was upgraded. Your settings were kept."),"Radio Valley Live Setup",MessageBoxButtons.OK,MessageBoxIcon.Information);
   return 0;
  }catch(Exception e){FinishProgress();string log=SafeErrorLog(e);MessageBox.Show(e.Message+(log==null?"":"\n\nSetup diagnostic: "+log),"Radio Valley Live Setup could not finish",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
  finally{
   FinishProgress();
   try {WindowsInstalledProduct.CleanupWorkspace(temp,committed);}catch{}
   if(guard!=null)guard.Dispose();
  }
 }
}
