using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal static class RadioValleyTray
{
    [STAThread]
    private static void Main(string[] args)
    {
        bool created;
        using (Mutex token = new Mutex(true, @"Local\WiseHQ.RadioValleyLive.Tray", out created))
        {
            if (!created) return;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (Station station = new Station(Array.IndexOf(args, "--startup") >= 0))
                Application.Run(station);
        }
    }

    private sealed class Station : ApplicationContext
    {
        private readonly string root = AppDomain.CurrentDomain.BaseDirectory;
        private readonly string data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Radio Valley Live");
        private readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 1048576, RecursionLimit = 20 };
        private readonly WindowsFormsSynchronizationContext ui = new WindowsFormsSynchronizationContext();
        private readonly NotifyIcon tray;
        private readonly Icon customIcon;
        private bool shareRequested, openAdminAfterBootstrap, reconfiguring, ownerOnlyBootstrap;
        private bool independent, invalidScopes, adminLan, wallboardLan;
        private bool SecureLan { get { return independent && (adminLan || wallboardLan); } }
        private readonly ContextMenuStrip menu = new ContextMenuStrip();
        private readonly ToolStripMenuItem title, admin, tv, share, shareAdmin, identity, updates, installUpdate, automatic, start, changePort;
        private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
        private readonly EventWaitHandle installerExit = CreateInstallerExit();
        private static EventWaitHandle CreateInstallerExit()
        {
            var user=WindowsIdentity.GetCurrent().User;
            var security=new EventWaitHandleSecurity();
            security.SetAccessRuleProtection(true,false);
            security.AddAccessRule(new EventWaitHandleAccessRule(user,EventWaitHandleRights.FullControl,AccessControlType.Allow));
            try {bool created;return new EventWaitHandle(false,EventResetMode.AutoReset,
                @"Local\WiseHQ.RadioValleyLive.Exit."+user.Value,out created,security);}
            catch(UnauthorizedAccessException){return null;}
            catch(WaitHandleCannotBeOpenedException){return null;}
            catch(IOException){return null;}
        }

        private Process owned, updater, helper;
        private Endpoint ready;
        private bool probing, checking, closing, retryScope;
        private DateTime nextAuto = DateTime.MaxValue, started;
        private DateTime lastProbe = DateTime.MinValue;
        private int epoch;

        internal Station(bool startup)
        {
            title = Item("Starting Radio Valley Live…", null);
            title.Enabled = false;
            admin = Item("Open Admin", delegate { if (ready != null) Open(ready.Admin); });
            tv = Item("Open TV", delegate { if (ready != null) Open(ready.TV); });
            start = Item("Start wallboard / set up…", delegate { InteractiveStart(); });
            share = Item("TV sharing…", delegate { ChangeSharing(); });
            shareAdmin=Item("Admin sharing…",delegate {ChangeAdmin();});
            identity=Item("Admin certificate fingerprint…",delegate {ShowFingerprint();});
            Item("Network help…",delegate{
                try {Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"notepad.exe"),"\""+Path.Combine(root,"docs","WINDOWS_LAN.md")+"\""){UseShellExecute=false});}
                catch {Flash("See docs/ WINDOWS_LAN.md in the application folder.",ToolTipIcon.Info);}
            });
            changePort = Item("Change TV port…", delegate { ChangeViewerPort(); });
            menu.Items.Add(new ToolStripSeparator());
            updates = Item("Check for updates", delegate { CheckUpdates(false); });
            installUpdate = Item("Install newer release…", delegate { ApplyUpdate(); });
            automatic = Item("Automatically check for updates", delegate { ToggleAutomatic(); });
            menu.Items.Add(new ToolStripSeparator());
            Item("Stop and Exit", delegate { ExitThread(); });
            try { customIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            tray = new NotifyIcon { Icon = customIcon ?? SystemIcons.Application, Text = "Radio Valley Live", ContextMenuStrip = menu, Visible = true };
            tray.DoubleClick += delegate { if (ready != null) Open(ready.Admin); };
            LoadPreferences();
            Status("Not running", null);
            timer.Interval = 1500;
            timer.Tick += delegate { Poll(); };
            // Sign-in is resume-only. The interactive installer/start can offer first-run setup.
            ui.Post(delegate{if(closing)return;timer.Start();if(startup)StartOwned();else InteractiveStart();},null);
        }

        private ToolStripMenuItem Item(string label, EventHandler action)
        {
            ToolStripMenuItem item = new ToolStripMenuItem(label);
            if (action != null) item.Click += action;
            menu.Items.Add(item);
            return item;
        }

        private void Status(string label, Endpoint endpoint)
        {
            ready = endpoint;
            title.Text = label;
            admin.Enabled = endpoint != null;
            tv.Enabled = endpoint != null;
            start.Enabled = owned == null && helper == null;
            shareAdmin.Text=endpoint!=null && endpoint.AdminShared?"Stop Admin sharing…":"Admin sharing…";
            shareAdmin.Enabled=OwnerExists() && helper==null && !guiding && !ownerOnlyBootstrap && !reconfiguring;
            identity.Enabled=endpoint!=null && endpoint.AdminShared && endpoint.Admin.HostNameType==UriHostNameType.IPv4;
            admin.Text=endpoint!=null&&endpoint.AdminShared?"Open Admin · "+endpoint.Admin.AbsoluteUri:"Open Admin";
            share.Text=endpoint!=null && endpoint.ViewerShared?"Stop TV sharing…":"TV sharing…";
            tv.Text=endpoint==null?"Open TV":"Open TV · "+endpoint.TV.AbsoluteUri;
            share.Enabled = OwnerExists() && helper==null && !guiding && !ownerOnlyBootstrap && !reconfiguring;
            if(guiding)start.Enabled=false;
            changePort.Enabled = endpoint != null && helper == null && !reconfiguring && !guiding;
            tray.Text = label.Length < 64 ? label : "Radio Valley Live";
        }

        private void Flash(string message, ToolTipIcon type)
        {
            if (closing) return;
            tray.BalloonTipTitle = "Radio Valley Live";
            tray.BalloonTipText = message;
            tray.BalloonTipIcon = type;
            tray.ShowBalloonTip(4200);
        }

        private void Open(Uri address)
        {
            try { Process.Start(new ProcessStartInfo(address.AbsoluteUri) { UseShellExecute = true }); }
            catch { Flash("Windows could not open your browser.", ToolTipIcon.Warning); }
        }

        private Process Launch(string script, string args, bool capture, bool sendInput = false)
        {
            string python = Path.Combine(root, "runtime", "python.exe");
            string path = Path.Combine(root, "scripts", script);
            if (!File.Exists(python) || !File.Exists(path)) throw new FileNotFoundException();
            ProcessStartInfo info = new ProcessStartInfo(python, "-I -B \"" + path + "\" " + args);
            info.WorkingDirectory = root;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardOutput = capture;
            info.RedirectStandardInput = sendInput;
            info.EnvironmentVariables.Remove("RVL_ADMIN_PASSWORD");
            info.EnvironmentVariables.Remove("RVL_HOUSEHOLD_PASSWORD");
            return Process.Start(info);
        }

        private bool OwnerExists()
        {
            string path = Path.Combine(data, "admin-password.json");
            return File.Exists(path) || Directory.Exists(path);
        }

        private sealed class SetupDialog : Form
        {
            internal readonly TextBox Password, Confirmation;
            internal readonly CheckBox Share;
            internal readonly NumericUpDown TvPort;
            private readonly Label error; internal readonly Label Hint;

            internal SetupDialog(bool shareByDefault)
            {
                Text = "Set up Radio Valley Live";
                StartPosition = FormStartPosition.CenterScreen;
                FormBorderStyle = FormBorderStyle.FixedDialog;
                ClientSize = new Size(512, 335);
                MaximizeBox = false; MinimizeBox = false;
                AutoScaleDimensions=new SizeF(96,96); AutoScaleMode = AutoScaleMode.Dpi; AutoScroll=true; Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
                Controls.Add(new Label { Left = 18, Top = 14, Width = 472, Height = 44,
                    Text = "Choose your Admin password. Username: admin.\r\nTV needs no password. Guest Mode in Admin controls what viewers see." });
                Controls.Add(new Label { Left = 18, Top = 63, Width = 472, Text = "Admin password (4–128 characters; a longer password is better)" });
                Password = new TextBox { Left = 18, Top = 84, Width = 472, MaxLength = 128, UseSystemPasswordChar = true };
                Controls.Add(Password);
                Controls.Add(new Label { Left = 18, Top = 113, Width = 472, Text = "Confirm Admin password" });
                Confirmation = new TextBox { Left = 18, Top = 134, Width = 472, MaxLength = 128, UseSystemPasswordChar = true };
                Controls.Add(Confirmation);
                Share = new CheckBox { Left = 18, Top = 169, Width = 472, Height = 28, Checked = shareByDefault,
                    Text = "Allow TV viewing from other devices on my private network" };
                Controls.Add(Share);
                Controls.Add(Hint=new Label { Left = 18, Top = 177, Width = 472, Height = 42,
                    Text = "Admin stays on this PC. You’ll confirm the exact TV network next." });
                CheckBox advanced = new CheckBox { Left = 18, Top = 222, Width = 205, Text = "Advanced TV port" };
                TvPort = PortBox(8780, 226, 220);
                TvPort.Enabled = false;
                advanced.CheckedChanged += delegate { TvPort.Enabled = advanced.Checked; if (!advanced.Checked) TvPort.Value = 8780; };
                Controls.Add(advanced); Controls.Add(TvPort);
                error = new Label { Left = 18, Top = 257, Width = 472, Height = 22, ForeColor = Color.DarkRed };
                Controls.Add(error);
                Button cancel = new Button { Left = 304, Top = 292, Width = 84, Text = "Cancel", DialogResult = DialogResult.Cancel };
                Button next = new Button { Left = 398, Top = 292, Width = 92, Text = "Continue" };
                next.Click += delegate
                {
                    string password = Password.Text;
                    bool valid = password.Length >= 4 && password.Length <= 128;
                    foreach (char c in password) if (Char.IsControl(c)) valid = false;
                    if (!valid) { error.Text = "Choose 4–128 characters without control characters."; Password.Focus(); return; }
                    if (!String.Equals(password, Confirmation.Text, StringComparison.Ordinal))
                    { error.Text = "The passwords don't match."; Confirmation.Focus(); return; }
                    if (!ValidTvPort((int)TvPort.Value))
                    { error.Text = "TV must use 1024–65535, except 8781 (reserved for Admin)."; TvPort.Focus(); return; }
                    DialogResult = DialogResult.OK;
                    Close();
                };
                Controls.Add(cancel); Controls.Add(next);
                CancelButton = cancel; AcceptButton = next;
            }
        }

        private void InteractiveStart()
        {
            if (closing || owned != null || helper != null) return;
            if (invalidScopes) { CloseTvProgress();Status("Not running · invalid network choices", null); return; }
            ShowTvProgress("Starting Radio Valley Live","Checking your settings and preparing local Admin.");
            if (OwnerExists()) { AfterPassword(); return; }
            byte[] payload = null;
            try
            {
                using (SetupDialog dialog = new SetupDialog(shareRequested))
                {
                    dialog.Share.Checked = false; dialog.Share.Enabled = false; dialog.Share.Visible = false;
                    dialog.Hint.Text=wallboardLan?"Next, confirm the home network for read-only TV sharing.":"TV starts on this PC. Use TV sharing in the tray to change it.";
                    ShowTvProgress("Set your local Admin password","Use the password window to protect settings. The TV display does not need a password.");
                    if (dialog.ShowDialog(tvProgress) != DialogResult.OK)
                    { CloseTvProgress();Status("Not running · guided setup required", null); return; }
                    ShowTvProgress("Saving your local Admin password","Preparing private storage and checking your startup choices.");
                    payload = new UTF8Encoding(false, true).GetBytes(json.Serialize(new {
                        password = dialog.Password.Text, share = dialog.Share.Checked, tvPort = (int)dialog.TvPort.Value }));
                    dialog.Password.Clear(); dialog.Confirmation.Clear();
                }

                ownerOnlyBootstrap = SecureLan;
                owned = Launch("launch_windows.py", ownerOnlyBootstrap ? "--secure-owner-bootstrap --no-browser" : "--gui-bootstrap --no-browser", false, true);
                SendSetupInput(owned, payload);
                openAdminAfterBootstrap = !ownerOnlyBootstrap;
                started = DateTime.UtcNow;
                epoch++;
                Status("Starting Radio Valley Live…", null);
            }
            catch
            {
                openAdminAfterBootstrap = false;
                StopChild(owned); owned = null; epoch++;
                CloseTvProgress();Status("Not running · guided setup couldn't start", null);
                Flash("Could not start guided setup. No password was logged.", ToolTipIcon.Warning);
            }
            finally { if (payload != null) Array.Clear(payload, 0, payload.Length); }
        }

        private static bool ValidTvPort(int port)
        { return port >= 1024 && port <= 65535 && port != 8781; }

        private static NumericUpDown PortBox(int value, int left, int top)
        {
            return new NumericUpDown { Left = left, Top = top, Width = 102,
                Minimum = 1024, Maximum = 65535, Value = value, AccessibleName = "TV viewer port" };
        }

        private static void SendSetupInput(Process recipient, byte[] bytes)
        {
            using (Stream pipe = recipient.StandardInput.BaseStream)
            { pipe.Write(bytes, 0, bytes.Length); pipe.Flush(); }
        }

        private void ChangeViewerPort()
        {
            if (ready == null || owned == null || reconfiguring) return;
            Endpoint before = ready;
            int originalPid = owned.Id;
            int selectedPort = before.TV.Port;
            bool selectedShare = before.Scope == "lan";
            using (Form dialog = new Form { Text = "Change the wallboard TV port", StartPosition = FormStartPosition.CenterScreen,
                FormBorderStyle = FormBorderStyle.FixedDialog, ClientSize = new Size(497, 221), MaximizeBox = false,
                MinimizeBox = false, AutoScaleMode = AutoScaleMode.Font })
            {
                dialog.Controls.Add(new Label { Left = 18, Top = 16, Width = 451, Height = 44,
                    Text = "The TV viewer will restart. Its bookmarks may need updating.\r\nAdmin settings and password stay unchanged." });
                dialog.Controls.Add(new Label { Left = 18, Top = 69, Width = 116, Text = "TV viewer port" });
                NumericUpDown port = PortBox(selectedPort, 133, 66);
                CheckBox shareTv = new CheckBox { Left = 18, Top = 104, Width = 451, Checked = selectedShare,
                    Text = "Allow TV viewing from the private network" };
                shareTv.Visible=false;
                dialog.Controls.Add(new Label { Left = 18, Top = 114, Width = 455, Height = 42,
                    Text = "Apply removes the old app TV rule with Windows permission. Use TV sharing again to approve the new port." });
                Label error = new Label { Left = 18, Top = 161, Width = 451, Height = 18, ForeColor = Color.DarkRed };
                Button cancel = new Button { Left = 299, Top = 187, Width = 80, Text = "Cancel", DialogResult = DialogResult.Cancel };
                Button apply = new Button { Left = 385, Top = 187, Width = 84, Text = "Apply" };
                apply.Click += delegate
                {
                    if (!ValidTvPort((int)port.Value))
                    { error.Text = "Choose 1024–65535 except 8781, which belongs to Admin."; port.Focus(); return; }
                    selectedPort = (int)port.Value; selectedShare = shareTv.Checked;
                    dialog.DialogResult = DialogResult.OK; dialog.Close();
                };
                dialog.Controls.AddRange(new Control[] { port, shareTv, error, cancel, apply });
                dialog.CancelButton = cancel; dialog.AcceptButton = apply;
                if (dialog.ShowDialog() != DialogResult.OK) return;
            }
            if (ready == null || owned == null || owned.HasExited || owned.Id != originalPid ||
                ready.TV.Port != before.TV.Port || ready.Scope != before.Scope)
            { Flash("The wallboard changed while the dialog was open. Reopen TV port settings.", ToolTipIcon.Warning); return; }
            if(independent){
                if(selectedPort!=before.TV.Port){
                    adminGuide=false;
                    RunGuide("port --tv-port "+selectedPort.ToString(System.Globalization.CultureInfo.InvariantCulture));
                }
                return;
            }
            if (selectedPort == before.TV.Port && selectedShare == (before.Scope == "lan")) return;
            Process prior = owned; owned = null; epoch++;
            reconfiguring = true; openAdminAfterBootstrap = false;
            Status("Restarting the TV viewer…", null);
            StopChild(prior);
            try
            {
                owned = Launch("launch_windows.py", "--gui-reconfigure --no-browser", false, true);
                SendSetupInput(owned, new UTF8Encoding(false, true).GetBytes(json.Serialize(new { share = selectedShare, tvPort = selectedPort })));
                started = DateTime.UtcNow;
            }
            catch
            {
                StopChild(owned); owned = null; reconfiguring = false; epoch++;
                Flash("The TV port wasn't changed. Restarting your saved setup.", ToolTipIcon.Warning);
                StartOwned();
            }
        }

        private bool localSession, adminGuide, offerAdmin;
        private string AdminPin(string ip)
        {
            var obj=FileJson(Path.Combine(data,"network-tls","scopes.json"),8192);
            object entry;
            if(obj==null||!obj.TryGetValue("admin",out entry))return null;
            var spec=entry as Dictionary<string,object>;
            var pin=Str(spec,"fingerprint");
            return Str(spec,"ip")==ip && Str(spec,"host")==ip && pin!=null &&
              System.Text.RegularExpressions.Regex.IsMatch(pin,@"\A[a-f0-9]{64}\z")?pin:null;
        }
        private void ShowFingerprint()
        {
            if(ready==null || !ready.AdminShared)return;
            var pin=AdminPin(ready.Admin.Host);
            if(pin==null)return;
            MessageBox.Show("Admin · "+ready.Admin.AbsoluteUri+"\r\n\r\nSHA-256\r\n"+pin.Substring(0,32)+"\r\n"+pin.Substring(32)+
                "\r\n\r\nCompare the browser certificate fingerprint before signing in. If it differs or you cannot verify it, stay local. No certificate installation is required.",
                "Radio Valley Live · Admin HTTPS",MessageBoxButtons.OK,MessageBoxIcon.Information);
        }
        private void ChangeAdmin(){
            if(guiding||closing||helper!=null||!OwnerExists())return;
            adminGuide=true;offerAdmin=false;
            if(ready!=null&&ready.AdminShared){
                if(MessageBox.Show("Return Admin to this PC only? The firewall rule will remain.","Admin sharing",
                    MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes)RunGuide("local");
                else adminGuide=false;
            }else RunGuide("list");
        }
        private bool HasViewerScope()
        {
            try {var settings=FileJson(Path.Combine(data,"network-tls","scopes.json"),8192);
                 return settings!=null && settings.ContainsKey("wallboard");}
            catch{return false;}
        }
        private void AfterPassword()
        {
            openAdminAfterBootstrap=true;
            var saved=FileJson(Path.Combine(data,"network-tls","scopes.json"),8192);
            offerAdmin=adminLan && (saved==null || !saved.ContainsKey("admin"));
            if(wallboardLan && !HasViewerScope())ChangeSharing();
            else if(offerAdmin)ChangeAdmin();
            else StartOwned();
        }

        private void StartOwned(bool local=false)
        {
            if (closing || owned != null || helper != null) return;
            localSession=local;
            if(tvProgress!=null)ShowTvProgress("Starting Radio Valley Live","Checking that Admin and the TV viewer respond on the selected network.");
            try
            {
                if (invalidScopes) { CloseTvProgress();Status("Not running · invalid network choices", null); return; }
                owned = Launch("launch_windows.py", SecureLan ? (local?"--tray-session local --no-browser":"--tray-session verified --no-browser") : "--resume --no-browser", false);
                started = DateTime.UtcNow;
                epoch++;
                Status("Starting Radio Valley Live…", null);
            }
            catch { CloseTvProgress();Status("Not running · launcher unavailable", null); }
        }

        private static void StopChild(Process child)
        {
            if (child == null) return;
            // Only the original Process handle from Process.Start is ever stopped.
            // Never discover by image name, PID from a file, port, or process tree.
            try { if (!child.HasExited) { child.Kill(); child.WaitForExit(2200); } }
            catch (InvalidOperationException) { }
            catch (System.ComponentModel.Win32Exception) { }
            finally { child.Dispose(); }
        }

        private void Poll()
        {
            if (closing) return;
            if(installerExit!=null&&installerExit.WaitOne(0)){ExitThread();return;}
            DateTime now = DateTime.UtcNow;
            if (automatic.Checked && now >= nextAuto && !checking) CheckUpdates(true);
            if (owned == null) return;
            if(tvProgress!=null&&!ownerOnlyBootstrap&&!confirmingTv&&!SecureLan&&OwnerExists())
                ShowTvProgress("Starting your local station","Checking the TV viewer and password-protected Admin on this PC.");
            if (owned.HasExited)
            {
                if(!confirmingTv)openAdminAfterBootstrap = false;
                int code = owned.ExitCode;
                owned.Dispose(); owned = null; epoch++;
                if (ownerOnlyBootstrap)
                {
                    ownerOnlyBootstrap = false;
                    if (code == 0) { AfterPassword(); return; }
                    CloseTvProgress();Status("Not running · Admin password setup failed", null);
                    return;
                }
                CloseTvProgress();
                if (SecureLan)
                {
                    if(!localSession){RestoreLocal(code);return;}
                    Status("Not running · check password setup or local ports",null);
                    return;
                }
                if (reconfiguring)
                {
                    reconfiguring = false;
                    Flash("The TV port wasn't changed. Restarting your saved setup.", ToolTipIcon.Warning);
                    StartOwned(); return;
                }
                if (code == 4 && !retryScope) { retryScope = true; StartOwned(); return; }
                Status(code == 3 ? "Not running · guided setup required" :
                    code == 2 ? "Not running · check setup or ports" :
                    "Not running", null);
                return;
            }
            if(confirmingTv&&!adminGuide)UpdateTvProgress();
            if (probing || now - lastProbe < TimeSpan.FromSeconds(3)) return;
            lastProbe = now;
            probing = true;
            int generation = epoch, pid = owned.Id;
            ThreadPool.QueueUserWorkItem(delegate
            {
                Endpoint verified = null;
                try { verified = Verify(pid); } catch { }
                ui.Post(delegate
                {
                    probing = false;
                    if (closing || generation != epoch || owned == null || owned.HasExited) return;
                    if (verified == null && confirmingTv)
                        Status(adminGuide?"Checking Admin HTTPS · watch for permission":"Checking TV access · watch for Windows permission",null);
                    else if (verified == null)
                        Status(DateTime.UtcNow - started > TimeSpan.FromSeconds(18) ?
                            (SecureLan ? "Checking station and network permissions" : "Not ready · checking local listeners") :
                            "Starting Radio Valley Live…", null);
                    else
                    {
                        CloseTvProgress();
                        if(confirmingTv){confirmingTv=false;guiding=false;automatic.Enabled=true;LoadPreferences();}
                        retryScope = false;
                        bool changed = reconfiguring;
                        reconfiguring = false;
                        bool openOnce = openAdminAfterBootstrap;
                        openAdminAfterBootstrap = false;
                        Status("Running · TV "+(verified.ViewerShared?"shared":"local")+" · Admin "+(verified.AdminShared?"HTTPS":"local"), verified);
                        if(offerAdmin&&!guiding){openAdminAfterBootstrap=openOnce;ChangeAdmin();return;}
                        if(adminLan && !verified.AdminShared && openOnce)Flash("Admin stays on this PC. Choose Admin sharing to retry.",ToolTipIcon.Info);
                        if(openOnce && verified.AdminShared && verified.Admin.HostNameType==UriHostNameType.IPv4)ShowFingerprint();
                        adminGuide=false;
                        if(showLink || openOnce && wallboardLan){
                            showLink=false;
                            if(verified.ViewerShared)Flash("TV is running. Click Open TV in the tray: "+verified.TV.AbsoluteUri,ToolTipIcon.Info);
                            else Flash("TV is running locally. Choose TV sharing in the tray to retry.", ToolTipIcon.Info);
                        }
                        if (openOnce) Open(verified.Admin);
                        if (changed) Flash("The TV viewer is now on port " + verified.TV.Port + ".", ToolTipIcon.Info);
                    }
                }, null);
            });
        }

        private sealed class Endpoint
        {
            internal Uri Admin, TV;
            internal string Scope; internal bool ViewerShared,AdminShared;
        }

        private Dictionary<string, object> FileJson(string file, int maxBytes)
        {
            FileInfo info = new FileInfo(file);
            if (!info.Exists || info.Length > maxBytes || (info.Attributes & FileAttributes.ReparsePoint) != 0) return null;
            return new JavaScriptSerializer { MaxJsonLength = maxBytes, RecursionLimit = 20 }
                .Deserialize<Dictionary<string, object>>(File.ReadAllText(file, Encoding.UTF8));
        }

        private static string Str(Dictionary<string, object> obj, string key)
        {
            object value;
            return obj != null && obj.TryGetValue(key, out value) ? value as string : null;
        }

        private static bool Number(Dictionary<string, object> obj, string key, int expected)
        {
            object value;
            return obj != null && obj.TryGetValue(key, out value) && value is int && (int)value == expected;
        }

        private static Uri LocalUrl(string value, int port, bool shared)
        {
            Uri uri;
            IPAddress ip;
            if (!Uri.TryCreate(value, UriKind.Absolute, out uri) || uri.Scheme != "http" || uri.Port != port ||
                uri.AbsolutePath != "/" || uri.Query.Length != 0 || uri.Fragment.Length != 0 || uri.UserInfo.Length != 0 ||
                !IPAddress.TryParse(uri.Host, out ip) || ip.AddressFamily != AddressFamily.InterNetwork) return null;
            byte[] b = ip.GetAddressBytes();
            return (shared ? b[0] == 10 || (b[0] == 172 && b[1] >= 16 && b[1] <= 31) || (b[0] == 192 && b[1] == 168)
                : uri.Host == "127.0.0.1") ? uri : null;
        }

        private static HttpWebResponse Request(Uri url,string pin=null)
        {
            HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
            if(pin!=null)request.ServerCertificateValidationCallback=delegate(object sender,System.Security.Cryptography.X509Certificates.X509Certificate certificate,System.Security.Cryptography.X509Certificates.X509Chain chain,System.Net.Security.SslPolicyErrors errors){
                if(certificate==null || (errors & ~System.Net.Security.SslPolicyErrors.RemoteCertificateChainErrors)!=0)return false;
                using(var algorithm=System.Security.Cryptography.SHA256.Create())
                    return BitConverter.ToString(algorithm.ComputeHash(certificate.GetRawCertData())).Replace("-","").ToLowerInvariant()==pin;
            };
            request.AllowAutoRedirect = false;
            request.Proxy = null;
            request.Timeout = 1700;
            request.ReadWriteTimeout = 1700;
            request.KeepAlive = false;
            try { return (HttpWebResponse)request.GetResponse(); }
            catch (WebException e) { return e.Response as HttpWebResponse; }
        }

        private static bool StrictFlag(Dictionary<string,object> state, string key, out bool enabled)
        {
            object value;
            enabled = false;
            if (state == null || !state.TryGetValue(key, out value) || !(value is bool)) return false;
            enabled = (bool)value;
            return true;
        }

        private Uri VerifiedUrl(string raw, int port, bool lan, string role)
        {
            if (!lan) return LocalUrl(raw, port, false);
            Uri uri;
            if (role == "wallboard" && raw != null && raw.StartsWith("http://", StringComparison.Ordinal))
            {
                var candidate = LocalUrl(raw, port, true);
                var settings = FileJson(Path.Combine(data, "network-tls", "scopes.json"), 8192);
                object tvConfig;
                if (candidate == null || settings == null || !settings.TryGetValue(role, out tvConfig)) return null;
                var tv = tvConfig as Dictionary<string,object>;
                return tv != null && !tv.ContainsKey("host") && Str(tv,"ip") == candidate.Host ? candidate : null;
            }
            if(role=="admin" && Uri.TryCreate(raw,UriKind.Absolute,out uri) && uri.HostNameType==UriHostNameType.IPv4)
                return raw=="https://"+uri.Host+":"+port+"/" && AdminPin(uri.Host)!=null ? uri : null;
            if (!Uri.TryCreate(raw, UriKind.Absolute, out uri) || uri.Scheme != "https" ||
                uri.Port != port || uri.HostNameType != UriHostNameType.Dns || uri.Host.IndexOf('.') < 0 ||
                uri.AbsolutePath != "/" || uri.Query.Length != 0 || uri.Fragment.Length != 0 ||
                uri.UserInfo.Length != 0) return null;
            var config = FileJson(Path.Combine(data, "network-tls", "scopes.json"), 8192);
            object block;
            if (config == null || !config.TryGetValue(role, out block)) return null;
            var spec = block as Dictionary<string,object>;
            var host = Str(spec, "host");
            IPAddress approved;
            if (uri.Host != host || !IPAddress.TryParse(Str(spec, "ip"), out approved) ||
                approved.AddressFamily != AddressFamily.InterNetwork) return null;
            // A hostname with a public, IPv6, or different address does not become
            // a clickable LAN link just because its certificate is otherwise valid.
            var names = Dns.GetHostAddresses(host);
            if (names.Length != 1 || !names[0].Equals(approved)) return null;
            return uri;
        }

        private Endpoint Verify(int pid)
        {
            Dictionary<string, object> state = FileJson(Path.Combine(data, "launcher-active.json"), 8192);
            string scope = Str(state, "scope");
            string boot = Str(state, "bootId");
            if (!Number(state, "pid", pid) || String.IsNullOrEmpty(boot) ||
                !System.Text.RegularExpressions.Regex.IsMatch(boot, "\\A[0-9a-f]{32}\\z")) return null;
            bool observedAdmin=false,observedWallboard=false;
            if (SecureLan)
            {
                if (!Number(state, "schema", 2) || !StrictFlag(state, "adminLan", out observedAdmin) ||
                    !StrictFlag(state, "wallboardLan", out observedWallboard) ||
                    (observedAdmin && !adminLan) || (observedWallboard && !wallboardLan) || (localSession && (observedAdmin||observedWallboard))) return null;
            }
            else if (!Number(state, "schema", 1) || (scope != "loopback" && scope != "lan") ||
                     (independent && scope != "loopback")) return null;
            object configuredPort;
            int tvPort = 8780;
            if (state.TryGetValue("tvPort", out configuredPort))
            {
                if (!(configuredPort is int) || !ValidTvPort((int)configuredPort)) return null;
                tvPort = (int)configuredPort;
            }
            Uri a = SecureLan ? VerifiedUrl(Str(state, "adminUrl"), 8781, observedAdmin, "admin") :
                LocalUrl(Str(state, "adminUrl"), 8781, false);
            Uri t = SecureLan ? VerifiedUrl(Str(state, "tvUrl"), tvPort, observedWallboard, "wallboard") :
                LocalUrl(Str(state, "tvUrl"), tvPort, scope == "lan");
            if (a == null || t == null) return null;
            using (HttpWebResponse response = Request(new Uri(a, "api/settings"),observedAdmin&&a.HostNameType==UriHostNameType.IPv4?AdminPin(a.Host):null))
            {
                if (response == null || response.StatusCode != HttpStatusCode.Unauthorized ||
                    (response.Headers["WWW-Authenticate"] ?? "").IndexOf("Radio Valley", StringComparison.OrdinalIgnoreCase) < 0) return null;
            }
            using (HttpWebResponse response = Request(new Uri(t, "api/viewer")))
            {
                if (response == null || response.StatusCode != HttpStatusCode.OK ||
                    response.ContentLength < 2 || response.ContentLength > 1048576 ||
                    (response.ContentType ?? "").IndexOf("application/json", StringComparison.OrdinalIgnoreCase) < 0) return null;
                using (StreamReader body = new StreamReader(response.GetResponseStream()))
                {
                    Dictionary<string,object> result = new JavaScriptSerializer { MaxJsonLength = 1048576, RecursionLimit = 20 }
                        .Deserialize<Dictionary<string,object>>(body.ReadToEnd());
                    bool single;
                    if (independent && (!StrictFlag(result, "singleWallboard", out single) || !single)) return null;
                    if (result == null || !result.ContainsKey("scenes") || !result.ContainsKey("revision") ||
                        !result.ContainsKey("brand")) return null;
                    string confirmedBoot = Str(result, "bootId");
                    if (confirmedBoot != null && confirmedBoot != boot) return null;
                }
            }
            return new Endpoint { Admin = a, TV = t, Scope = scope, ViewerShared=observedWallboard,AdminShared=observedAdmin };
        }

        private bool guiding, showLink, confirmingTv;
        private static string TvIssue(int code){
            switch(code){
                case 42:return "Windows administrator approval is needed to check TV access. Choose TV sharing to request it.";
                case 43:return "Windows policy prevents this Private TV rule. Keep TV local and contact the device administrator.";
                case 44:return "Windows could not return a verified firewall result. No network access was assumed.";
                case 45:return "The saved and active TV rules do not exactly match this app and network. No conflicting rule was changed.";
                case 46:return "The selected Private adapter or subnet changed. Reconnect to your home network and retry TV sharing.";
                case 47:return "The Windows permission prompt was cancelled. Use TV sharing to try again.";
                case 48:return "Windows could not verify or save the private TV settings.";
                default:return "TV sharing was not verified. Check the tray for local startup status.";
            }
        }
        private ProgressWindow tvProgress;
        private DateTime tvCheckStarted;

        private void ShowTvProgress(string title,string detail)
        {
            if(tvProgress==null||tvProgress.IsDisposed){
                tvProgress=new ProgressWindow(title,detail,customIcon);
                tvProgress.Show();
            }
            tvProgress.Stage(title,detail);
        }

        private void UpdateTvProgress()
        {
            if(tvProgress==null||tvProgress.IsDisposed)return;
            try {
                string file=Path.Combine(data,"tv-verification.json");
                if(File.GetLastWriteTimeUtc(file)<tvCheckStarted)return;
                var saved=FileJson(file,8192);
                object raw;
                if(saved==null||!saved.TryGetValue("events",out raw))return;
                var events=raw as System.Collections.IList;
                if(events==null||events.Count==0)return;
                var last=events[events.Count-1] as Dictionary<string,object>;
                if(Str(last,"event")!="verified")return;
                tvProgress.Stage("TV rule verified. Starting the viewer…","Checking that the TV link responds and Admin stays protected. Look for Open TV in the tray when the check finishes.");
            } catch(IOException){} catch(UnauthorizedAccessException){} catch(ArgumentException){} catch(InvalidOperationException){}
        }

        private void CloseTvProgress()
        {
            if(tvProgress!=null)tvProgress.Dispose();
            tvProgress=null;
        }

        private void ConfirmTv(object row)
        {
            if(closing || helper!=null)return;
            epoch++;Process prior=owned;owned=null;ready=null;
            StopChild(prior);
            confirmingTv=true;localSession=false;if(adminGuide){adminLan=true;openAdminAfterBootstrap=true;}else wallboardLan=true;showLink=true;
            try{
                tvCheckStarted=DateTime.UtcNow;
                if(!adminGuide)ShowTvProgress("Checking TV sharing on your Private network","Windows may ask for permission to check or add the TV rule. Leave PowerShell open while it checks. It will close automatically.");
                else ShowTvProgress("Checking optional Admin sharing","Verifying the separate HTTPS identity and Windows permissions for Admin.");
                owned=Launch("launch_windows.py",adminGuide?"--tray-session admin-approved --no-browser":"--tray-session approved --no-browser",false,true);
                SendSetupInput(owned,Encoding.UTF8.GetBytes(json.Serialize(new {approved=true,choice=row})));
                started=DateTime.UtcNow;
                Status(adminGuide?"Checking Admin HTTPS · watch for permission":"Checking TV access · watch for Windows permission",null);
            }catch{
                StopChild(owned);owned=null;RestoreLocal(44);
            }
        }
        private void RestoreLocal(int code){
            CloseTvProgress();
            bool interactive=confirmingTv;
            confirmingTv=false;showLink=false;guiding=false;automatic.Enabled=true;
            LoadPreferences();
            if(adminGuide){adminGuide=false;StartOwned();MessageBox.Show("Admin sharing was not verified. Admin stays local. Check your Private adapter and retry Admin sharing.","Radio Valley Live");return;}
            StartOwned(true);
            string message=TvIssue(code);
            if(interactive)MessageBox.Show(message+"\r\n\r\nStarting on this PC only. See TV sharing in the tray to retry.",
                  "Radio Valley Live · TV access",MessageBoxButtons.OK,MessageBoxIcon.Information);
            else Flash(message,ToolTipIcon.Warning);
        }
        private void ChangeSharing()
        {
            if (guiding || closing || helper!=null || !OwnerExists()) return;
            adminGuide=false;
            if (ready!=null && ready.ViewerShared)
            {
                if(MessageBox.Show("Stop sharing TV and keep the viewer on this PC? The station will restart. Windows rules will stay unchanged.",
                   "TV sharing",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes)
                    RunGuide("local");
                return;
            }
            RunGuide("list");
        }

        private void RunGuide(string action)
        {
            if(action=="list")ShowTvProgress("Finding your Private network",adminGuide?"Looking for eligible adapters for optional Admin sharing.":"Looking for eligible adapters. You will confirm the home network before TV sharing starts.");
            if(action=="local"&&tvProgress!=null)ShowTvProgress("Keeping access local","Saving your choice and preparing the station.");
            guiding=true;share.Enabled=false;shareAdmin.Enabled=false;
            if(owned==null)Status(action=="list"?"Checking Private adapters…":action=="local"?"Starting locally…":"Waiting for Windows TV approval…",null);
            start.Enabled=false;changePort.Enabled=false;
            automatic.Enabled=false;
            try
            {
                helper=Launch("launch_windows.py","--tv-guide "+(adminGuide?"admin-":"")+action,true);
                Process p=helper;

                ThreadPool.QueueUserWorkItem(delegate {
                    string result=null;int code=-1;
                    try{
                        string output=p.StandardOutput.ReadToEnd();
                        if(p.WaitForExit(3000)){code=p.ExitCode;if(output.Length<=32768)result=output;}
                    } catch {}
                    ui.Post(delegate {
                        if(closing)return;
                        helper=null;StopChild(p);
                        if(action=="list" && code==0 && result!=null){
                            try {
                                var reply=json.Deserialize<Dictionary<string,object>>(result);
                                var rows=(System.Collections.IEnumerable)reply["choices"];
                                bool any=false;
                                foreach(Dictionary<string,object> row in rows){
                                    any=true;
                                    string url="http://"+Str(row,"ip")+":"+row["port"]+"/";
                                    string prompt="Allow read-only TV viewing on this home network?\r\n\r\n"+
                                      Str(row,"interface")+"   •   "+Str(row,"cidr")+"\r\n"+url+
                                      "\r\n\r\nAnyone on this subnet can see the unencrypted Home display when Guest Mode is off. Never forward the port."+
                                      "\r\n\r\nYes lets Windows PowerShell request permission to check this app’s TV rule and create it only if missing. The check finishes automatically. The rule stays until uninstall or a TV port change. Admin access is separate. No skips this adapter. Cancel keeps TV local.";
                                    if(adminGuide)prompt="Allow password-protected Admin on this Private network?\r\n\r\n"+
                                      Str(row,"interface")+"   •   "+Str(row,"cidr")+"\r\nhttps://"+Str(row,"ip")+":8781/\r\n\r\n"+
                                      "This PC creates its own HTTPS certificate. Compare its fingerprint from the tray before entering passwords. Your browser may warn. No other device needs a certificate installed.\r\n\r\n"+
                                      "Yes permits Windows to verify or create a separate app-only Private rule on this adapter and subnet. Never forward this port. Cancel keeps Admin local.";
                                    if(tvProgress!=null)tvProgress.WindowState=FormWindowState.Normal;
                                    var answer=MessageBox.Show(tvProgress,prompt,adminGuide?"Radio Valley Live · Admin sharing":"Radio Valley Live · TV sharing",MessageBoxButtons.YesNoCancel,MessageBoxIcon.Question,MessageBoxDefaultButton.Button3);
                                    if(answer==DialogResult.Yes){ConfirmTv(row);return;}
                                    if(answer==DialogResult.Cancel)break;
                                }
                                if(any){RunGuide("local");return;}
                                GuideEnded(false,"No eligible Windows Private IPv4 adapter was found. Connect to your trusted home network.");
                                return;
                            } catch {}
                        }
                        if(action.StartsWith("port ")){
                            if(code==0){
                                GuideEnded(true,null);
                                Flash("TV port changed. Use TV sharing to approve LAN viewing on the new port.",ToolTipIcon.Info);
                            }else GuideEnded(false,"TV port change did not finish. Check port availability and permission to remove the old TV rule.");
                            return;
                        }
                        if(code==0 && action!="list"){
                            showLink=false;GuideEnded(true,null);
                        } else GuideEnded(false,code==5?"An existing HTTPS TV configuration was preserved. Check its trusted certificate and rule.":"Windows permission or network verification did not complete. A managed PC may require help from its administrator.");
                    },null);
                });
            }
            catch{StopChild(helper);helper=null;GuideEnded(false,"The TV sharing check could not start.");}
        }

        private void GuideEnded(bool saved,string reason)
        {
            if(closing)return;
            guiding=false;automatic.Enabled=true;
            bool adminAction=adminGuide;adminGuide=false;
            if(saved){
                epoch++;Process prior=owned;owned=null;ready=null;
                StopChild(prior);LoadPreferences();
            }
            if(owned==null)StartOwned(!saved);else CloseTvProgress();
            share.Enabled=true;shareAdmin.Enabled=true;
            if(reason!=null&&adminAction){MessageBox.Show("Admin sharing was not started. Check the selected Private network and retry Admin sharing. Existing manually configured HTTPS settings are preserved.","Radio Valley Live");return;}
            if(reason!=null)MessageBox.Show(reason+"\r\n\r\nUse this PC locally. To retry, right-click the station icon and select TV sharing. Check the tray for running status.",
              "Radio Valley Live · TV setup",MessageBoxButtons.OK,MessageBoxIcon.Information);
        }
        private void LoadPreferences()
        {
            try
            {
                var values = FileJson(Path.Combine(data, "tray-settings.json"), 8192);
                object v;
                automatic.Checked = values != null && values.TryGetValue("automaticUpdateChecks", out v) && v is bool && (bool)v;
                shareRequested = values != null && values.TryGetValue("shareTvRequested", out v) && v is bool && (bool)v;
                independent = values != null && (values.ContainsKey("wallboardLanRequested") || values.ContainsKey("adminLanRequested"));
                if (!independent) { independent=true; shareRequested=false; }
                else
                {
                    bool legacy;
                    invalidScopes = !StrictFlag(values, "adminLanRequested", out adminLan) ||
                        !StrictFlag(values, "wallboardLanRequested", out wallboardLan) ||
                        !StrictFlag(values, "shareTvRequested", out legacy) || legacy;
                    shareRequested = false;
                }
                DateTime next;
                if (automatic.Checked)
                    nextAuto = DateTime.TryParse(Str(values, "nextAutomaticCheckUtc"), null, System.Globalization.DateTimeStyles.RoundtripKind, out next)
                        ? next.ToUniversalTime() : DateTime.UtcNow.AddDays(1);
            }
            catch { automatic.Checked = false; }
            if (automatic.Checked) SavePreferences();
        }

        private bool SavePreferences()
        {
            string dest = Path.Combine(data, "tray-settings.json");
            string tmp = Path.Combine(data, "tray-settings." + Guid.NewGuid().ToString("N") + ".tmp");
            try
            {
                Directory.CreateDirectory(data);
                Dictionary<string, object> values;
                if (File.Exists(dest))
                {
                    values = FileJson(dest, 8192);
                    if (values == null) return false;
                }
                else values = new Dictionary<string, object>();
                values["automaticUpdateChecks"] = automatic.Checked;
                values["nextAutomaticCheckUtc"] = automatic.Checked ? nextAuto.ToString("o") : null;
                string body = json.Serialize(values);
                File.WriteAllText(tmp, body, new UTF8Encoding(false));
                if (File.Exists(dest)) File.Replace(tmp, dest, null);
                else File.Move(tmp, dest);
                return true;
            }
            catch { return false; }
            finally { try { File.Delete(tmp); } catch { } }
        }

        private void ToggleAutomatic()
        {
            bool old = automatic.Checked;
            DateTime prior = nextAuto;
            automatic.Checked = !old;
            nextAuto = automatic.Checked ? DateTime.UtcNow.AddDays(1) : DateTime.MaxValue;
            if (!SavePreferences())
            {
                automatic.Checked = old; nextAuto = prior;
                Flash("Couldn't save the automatic update preference.", ToolTipIcon.Warning);
            }
        }

        private void CheckUpdates(bool background)
        {
            if (guiding || checking || (background && !automatic.Checked)) return;
            if (background)
            {
                nextAuto = DateTime.UtcNow.AddDays(1);
                if (!SavePreferences()) return;
            }
            try { updater = Launch("check_windows_updates.py", "--json", true); }
            catch { if (!background) Flash("The update checker is unavailable.", ToolTipIcon.Warning); return; }
            Process p = updater;
            checking = true;
            updates.Enabled = installUpdate.Enabled = false;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string state = null, pythonState = null, pythonVersion = null;
                try
                {
                    // The official Python checker emits only one JSON line. Bound the wait and output.
                    if (p.WaitForExit(42000))
                    {
                        char[] chars = new char[8193];
                        int n = p.StandardOutput.ReadBlock(chars, 0, chars.Length);
                        if (n < chars.Length)
                        {
                            var parsed = new JavaScriptSerializer { MaxJsonLength = 8192 }
                                .Deserialize<Dictionary<string,object>>(new string(chars, 0, n));
                            state = Str(parsed, "status") ?? Str(parsed, "state");
                            object runtimeInfo;
                            if (parsed != null && parsed.TryGetValue("runtime", out runtimeInfo))
                            {
                                var runtime = runtimeInfo as Dictionary<string,object>;
                                pythonState = Str(runtime, "state");
                                pythonVersion = Str(runtime, "latestWindows");
                            }
                        }
                    }
                }
                catch { }
                ui.Post(delegate
                {
                    if (closing) return;
                    StopChild(updater); updater = null; checking = false;
                    updates.Enabled = installUpdate.Enabled = true;
                    if (background && !automatic.Checked) return;
                    var lines = new List<string>();
                    if (state == "newer") lines.Add("A newer Radio Valley Live release is available on GitHub.");
                    else if (!background) lines.Add(state == "not_newer" ? "Radio Valley Live is up to date." :
                        state == "no_matching_asset" ? "No matching Radio Valley Live installer was found." :
                        "Couldn't check Radio Valley Live.");
                    if (pythonState == "newer" && pythonVersion != null && System.Text.RegularExpressions.Regex.IsMatch(pythonVersion, @"^3\.14\.[0-9]{1,4}$"))
                        lines.Add("Python " + pythonVersion + " is available from Python.org.");
                    else if (!background)
                        lines.Add(pythonState == "not_newer" ? "Bundled Python is up to date." :
                            pythonState == "newer_without_windows_embed" ? "A newer Python source release has no matching Windows package." :
                            "Couldn't verify the bundled Python version against Python.org.");
                    if (lines.Count != 0) Flash(String.Join("\n", lines.ToArray()), ToolTipIcon.Info);
                }, null);
            });
        }

        private void ApplyUpdate()
        {
            if (guiding || checking || closing) return;
            if (MessageBox.Show("Download the latest official Windows x64 Offline Setup and verify its SHA-256? Setup will ask before replacing the app. Your existing settings are kept by Setup.",
                "Radio Valley Live Update", MessageBoxButtons.YesNo, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
            try { updater = Launch("install_windows_update.py", "", true); }
            catch { Flash("The installer download is unavailable.", ToolTipIcon.Warning); return; }
            Process p = updater;
            checking = true;
            updates.Enabled = installUpdate.Enabled = false;
            Flash("Checking and downloading the official installer…", ToolTipIcon.Info);
            ThreadPool.QueueUserWorkItem(delegate
            {
                string result = null;
                try {
                    if (p.WaitForExit(300000)) {
                        char[] chars = new char[2049];
                        int n = p.StandardOutput.ReadBlock(chars, 0, chars.Length);
                        if (n < chars.Length) result = Str(new JavaScriptSerializer { MaxJsonLength = 2048 }
                            .Deserialize<Dictionary<string,object>>(new string(chars,0,n)), "state");
                    }
                } catch { }
                ui.Post(delegate {
                    if (closing) return;
                    StopChild(updater); updater = null; checking = false;
                    updates.Enabled = installUpdate.Enabled = true;
                    Flash(result == "setup_opened" ? "Verified installer opened. Follow Setup to confirm the upgrade." :
                        result == "not_newer" ? "Radio Valley Live is up to date." :
                        result == "no_matching_asset" ? "No verified Windows x64 Offline Setup is available." :
                        "Update could not be verified or opened. No program files were changed by the downloader.",
                        result == "setup_opened" || result == "not_newer" ? ToolTipIcon.Info : ToolTipIcon.Warning);
                }, null);
            });
        }

        protected override void ExitThreadCore()
        {
            if (!closing)
            {
                closing = true;
                CloseTvProgress();
                openAdminAfterBootstrap = false;
                epoch++;
                timer.Stop();
                tray.Visible = false;
                StopChild(owned); owned = null;
                StopChild(updater); updater = null;
                StopChild(helper); helper = null;
                timer.Dispose();
                if(installerExit!=null)installerExit.Dispose();
                tray.Dispose();
                if (customIcon != null) customIcon.Dispose();
                menu.Dispose();
            }
            base.ExitThreadCore();
        }
    }
}
