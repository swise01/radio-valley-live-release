"""Native Windows trusted-LAN launcher. Never edits router state."""
import argparse
import base64
import getpass
import hashlib
import html
import ipaddress
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import secrets
import threading
from tempfile import NamedTemporaryFile, TemporaryDirectory
import time
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_RANGES = tuple(ipaddress.ip_network(v) for v in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
DEFAULT_TV_PORT, ADMIN_PORT = 8780, 8781
LOOPBACK = '127.0.0.1'
POWERSHELL=str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe')
INVENTORY = r'''
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference='Stop'
$rows = @()
foreach ($p in Get-NetConnectionProfile) {
    if ($p.NetworkCategory -ne 'Private') { continue }
    foreach ($ip in Get-NetIPAddress -InterfaceIndex $p.InterfaceIndex -AddressFamily IPv4 -AddressState Preferred -ErrorAction SilentlyContinue) {
        if ($ip.SkipAsSource) { continue }
        $rows += [pscustomobject]@{
            Address=$ip.IPAddress; Prefix=$ip.PrefixLength; Interface=$p.InterfaceAlias
        }
    }
}
ConvertTo-Json -InputObject @($rows) -Compress
'''


def select_lan(rows, asked=None):
    """Reject ambiguous, missing or non-private-profile selections."""
    choices = {}
    for row in rows:
        try:
            ip = ipaddress.IPv4Address(row['Address'])
            lan = ipaddress.IPv4Network(f"{ip}/{int(row['Prefix'])}", strict=False)
        except (KeyError, TypeError, ValueError):
            continue
        # Reject /0 and supernet routes that exceed the private ranges.
        if any(lan.subnet_of(block) for block in PRIVATE_RANGES):
            candidate = (str(ip), str(lan), str(row.get('Interface') or 'Network interface'))
            if str(ip) in choices and choices[str(ip)] != candidate:
                raise ValueError(f'Multiple private interfaces report {ip}; resolve the duplicate first.')
            choices[str(ip)] = candidate
    if asked:
        if asked not in choices:
            raise ValueError(f'{asked} is not assigned to an active Windows Private network.')
        return choices[asked]
    if not choices:
        raise ValueError('No trusted Windows Private IPv4 network found. Verify your home network profile.')
    if len(choices) != 1:
        summary = ', '.join(f'{ip} ({name})' for ip, _, name in sorted(choices.values()))
        raise ValueError(f'Multiple Private IPv4 networks: {summary}. Run again with --lan-address YOUR_HOME_IP.')
    return next(iter(choices.values()))


def load_networks():
    # The fixed command only reads adapter/address information.
    p = subprocess.run([POWERSHELL, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', INVENTORY],
                       capture_output=True, text=True, encoding='utf-8', timeout=12, check=True,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    rows = json.loads(p.stdout.lstrip('\ufeff'))
    if not isinstance(rows, list):
        raise ValueError('Windows did not return a list of Private networks.')
    return rows


def answer(question):
    if not sys.stdin.isatty():
        return False
    try:
        return input(question + ' [y/N] ').strip().casefold() in ('y', 'yes')
    except (EOFError, KeyboardInterrupt):
        return False


def _ps(text):
    return "'" + str(text).replace("'", "''") + "'"


def valid_tv_port(port):
    if type(port) is not int or not 1024 <= port <= 65535 or port == ADMIN_PORT:
        raise ValueError('Enter a TV port from 1024 to 65535, excluding 8781 (reserved for Admin).')
    return port


def cli_tv_port(value):
    try:
        if not value or len(value) > 5 or not value.isascii() or not value.isdecimal():
            raise ValueError()
        return valid_tv_port(int(value))
    except ValueError:
        raise argparse.ArgumentTypeError('Enter a TV port from 1024 to 65535, excluding 8781 (reserved for Admin).')


def tv_preference(saved):
    try:
        return valid_tv_port((saved or {}).get('tvPort', DEFAULT_TV_PORT))
    except ValueError:
        return DEFAULT_TV_PORT


def remembered_lan(saved):
    if not saved:return None
    if saved.get('scope')=='lan':return saved
    retired=saved.get('retiredLan')
    return retired if isinstance(retired,dict) else None


def loopback_preference(port, retired=None):
    local={'schema':1,'scope':'loopback','tvPort':valid_tv_port(port)}
    if retired is not None:
        local['retiredLan']=retired
    return local


def rule_query(ip, subnet, executable, port=DEFAULT_TV_PORT, *, store='ActiveStore', service='tv', interface=None):
    if service=='tv':
        valid_tv_port(port)
    elif service != 'admin' or port != ADMIN_PORT:
        raise ValueError('Unexpected Radio Valley Live firewall service.')
    if store not in ('ActiveStore', 'PersistentStore'):
        raise ValueError('Unexpected firewall policy store.')

    # All addresses come from select_lan(); the interpreter is installer-owned.
    ipaddress.IPv4Address(ip)
    ipaddress.IPv4Network(subnet)
    key = f'{ip}|{subnet}|{executable}'
    if port != DEFAULT_TV_PORT:
        key += f'|{port}'
    kind='TV' if service=='tv' else 'Admin'
    name = 'RadioValleyLive-Windows-'+kind+'-' + hashlib.sha256(key.encode()).hexdigest()[:16]
    alias_check=alias_arg=guard=''
    if interface is not None:
        if not interface or any(c in '*?[]' or not c.isprintable() for c in interface):raise ValueError('Invalid adapter')
        alias=_ps(interface)
        name+='-'+hashlib.sha256(interface.encode()).hexdigest()[:10]
        alias_check=f"((($r | Get-NetFirewallInterfaceFilter).InterfaceAlias -join ',') -ceq {alias}) -and "
        alias_arg=f"-InterfaceAlias {alias} "
        guard=f"""
$ErrorActionPreference='Stop'
$nic=@(Get-NetConnectionProfile | Where-Object {{ $_.InterfaceAlias -ceq {alias} -and $_.NetworkCategory -eq 'Private' }})
if ($nic.Count -ne 1) {{exit 3}}
$addr=@(Get-NetIPAddress -InterfaceIndex $nic[0].InterfaceIndex -AddressFamily IPv4 -AddressState Preferred | Where-Object {{ $_.IPAddress -eq '{ip}' -and $_.PrefixLength -eq {ipaddress.IPv4Network(subnet).prefixlen} -and -not $_.SkipAsSource }})
if ($addr.Count -ne 1) {{exit 3}}
$profile=Get-NetFirewallProfile -Name Private -PolicyStore ActiveStore
if ($profile.Enabled -ne 'True' -or $profile.AllowLocalFirewallRules -eq 'False' -or $profile.AllowInboundRules -eq 'False') {{exit 3}}
"""
    rule = _ps(name)
    app = _ps(executable)
    mask = str(ipaddress.IPv4Network(subnet).netmask)
    network = subnet.split('/')[0]
    code = guard + f"""
$r = Get-NetFirewallRule -PolicyStore {store} -Name {rule} -ErrorAction SilentlyContinue
if ($null -ne $r) {{
  if (@($r).Count -ne 1) {{ exit 3 }}
  $a = $r | Get-NetFirewallAddressFilter
  $p = $r | Get-NetFirewallPortFilter
  $app = $r | Get-NetFirewallApplicationFilter
  if ({alias_check}$r.Direction -eq 'Inbound' -and $r.Action -eq 'Allow' -and $r.Enabled -eq 'True' -and
      $r.Profile -eq 'Private' -and $r.EdgeTraversalPolicy -eq 'Block' -and
      ($a.LocalAddress -join ',') -eq '{ip}' -and ($a.RemoteAddress -join ',') -in @('{subnet}','{network}/{mask}') -and
      $p.Protocol -in @('TCP',6) -and (($p.LocalPort | Sort-Object) -join ',') -eq '{port}' -and ($p.RemotePort -join ',') -eq 'Any' -and $app.Program -ieq {app}) {{
    exit 0
  }}
  exit 3
}}
exit 4
"""
    create = guard + (f"$ErrorActionPreference='Stop'; if (Get-NetFirewallRule -PolicyStore PersistentStore -Name {rule} -ErrorAction SilentlyContinue) {{exit 3}}; "
              f"New-NetFirewallRule -PolicyStore PersistentStore -Name {rule} -DisplayName 'Radio Valley Live {kind} (Private LAN only)' "
              f"{alias_arg}-Direction Inbound -Action Allow -Protocol TCP -Profile Private -LocalAddress '{ip}' "
              f"-RemoteAddress '{subnet}' -LocalPort {port} -Program {app} -EdgeTraversalPolicy Block | Out-Null; exit 0")
    return name, code, create


def check_rule(code):
    try:
        return subprocess.run([POWERSHELL, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', code],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def preclaim(data, ip):
    # Use the app's own stored-password format, but write it before opening a socket.
    sys.path.insert(0, str(ROOT))
    from lan_setup import Ownership
    owner = Ownership(data, f'http://{ip}:8781')
    if owner.file.exists():
        owner.prepare(ip, False)
        return bool(owner.record)
    if not sys.stdin.isatty():
        print('First launch must be run interactively to set the Admin password before opening LAN.', file=sys.stderr)
        return False
    try:
        secret = getpass.getpass('Create your Admin password before opening LAN (at least 4 characters, 14+ recommended): ')
        confirmation = getpass.getpass('Confirm Admin password: ')
    except (EOFError, KeyboardInterrupt):
        return False
    if secret != confirmation:
        print('The passwords did not match. No LAN ports were opened.', file=sys.stderr)
        return False
    return claim_fresh_owner(data,secret)


def read_gui_setup(stream, *, reconfigure=False):
    # The tray sends one strict UTF-8 JSON object over the inherited stdin pipe, then closes it.
    try:
        raw=stream.read(2049)
        if not 0<len(raw)<=2048:
            return None
        payload=json.loads(raw.decode('utf-8'))
        if not isinstance(payload,dict) or type(payload.get('share')) is not bool:
            return None
        if reconfigure:
            if set(payload)!={'share','tvPort'}:
                return None
            valid_tv_port(payload['tvPort'])
            return payload
        if set(payload)-{'tvPort'}!={'password','share'}:
            return None
        payload['tvPort']=valid_tv_port(payload.get('tvPort',DEFAULT_TV_PORT))
        secret=payload['password']
        if (not isinstance(secret,str) or not 4<=len(secret)<=128
                or any(ord(c)<32 or ord(c)==127 or 0xd800<=ord(c)<=0xdfff for c in secret)
                or type(payload['share']) is not bool):
            return None
        return payload
    except (OSError,UnicodeError,ValueError):
        return None


def claim_fresh_owner(data,secret):
    if str(ROOT) not in sys.path:
        sys.path.insert(0,str(ROOT))
    from lan_setup import Ownership
    from private_permissions import owner_private
    data.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not owner_private(data):
        return False
    owner=Ownership(data,'http://127.0.0.1:8781')
    lock=data/'launcher-owner-setup.lock'
    try:
        handle=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except OSError:
        return False
    try:
        # A malformed prior file, directory, or broken symlink is not a fresh install.
        if os.path.lexists(owner.file):
            return False
        owner.open_setup()
        return owner.claim(secret)
    finally:
        os.close(handle)
        lock.unlink(missing_ok=True)


def consent_gui_network(ip,subnet,interface,port):
    # Address and subnet are validated by select_lan; no UAC request occurs before this confirmation.
    try:
        import ctypes
        label=str(interface).replace('\r',' ').replace('\n',' ')[:100]
        message=(f'Allow other devices on {label} ({subnet}) to open the TV viewer at '
                 f'http://{ip}:{port}/? Admin remains on this PC. Windows may ask for permission.')
        return ctypes.windll.user32.MessageBoxW(None,message,'Radio Valley Live — TV sharing',0x00040000|0x00000100|0x00000024)==6
    except (OSError,AttributeError):
        return False


def links(host, port):
    return f'http://{LOOPBACK}:{ADMIN_PORT}/', f'http://{host}:{valid_tv_port(port)}/'


CAMERA_PREVIEW_URL='http://127.0.0.1:8782/household/'


def safe_camera_preview(info):
    if not isinstance(info,dict):
        return {'status':'unavailable','url':None}
    status=info.get('status')
    if status=='ready' and info.get('url')==CAMERA_PREVIEW_URL:
        return {'status':status,'url':CAMERA_PREVIEW_URL}
    return {'status':status if status in ('off','port_conflict','unavailable') else 'unavailable','url':None}


def render_links(host, subnet, interface, port, camera_preview=None):
    admin, tv = links(host, port)
    text = html.escape(f'{interface} · {subnet}' if subnet else 'This computer only · no LAN access')
    scope = 'Use the TV link on your trusted home network. Admin only works on this PC.' if subnet else 'Both links work on this computer only.'
    camera=safe_camera_preview(camera_preview)
    camera_link=(f'<a href="{CAMERA_PREVIEW_URL}">Open local camera preview (Admin sign-in)</a>'
                 if camera['status']=='ready' else '')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Radio Valley Live · On your network</title>
<style>body{{background:#061827;color:#edf8ff;font:18px system-ui;margin:10vh auto;padding:24px;max-width:620px}}
a{{display:block;padding:14px;margin-top:12px;background:#0e324e;color:#b9efff;border-radius:8px}}small{{color:#adc3d4}}</style>
<h1>Radio Valley Live</h1><p>{scope}</p>
<a href="{admin}">Open Admin &amp; setup · {admin}</a><a href="{tv}">Open TV viewer · {tv}</a>
{camera_link}
<p><small>{text}. Local HTTP only. Do not publish these ports on the internet.</small></p></html>'''


def ports_are_free(host, port):
    # Admin always belongs to literal loopback; only TV changes host.
    for addr,port in dict.fromkeys(((host,valid_tv_port(port)),(LOOPBACK,port),(LOOPBACK,ADMIN_PORT))):
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            try:
                sock.bind((addr,port))
            except OSError as error:
                label='Admin' if port==ADMIN_PORT else 'TV'
                guidance='Close the process using it and retry.' if label=='Admin' else 'Close the process using it or choose another TV port.'
                raise OSError(f'{label} port {port} is unavailable on {addr}. {guidance}') from error


def write_state(path, payload):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as tmp:
        name=Path(tmp.name)
        try:
            json.dump(payload,tmp,separators=(',',':'));tmp.flush();os.fsync(tmp.fileno())
        except Exception:
            tmp.close();name.unlink(missing_ok=True);raise
    try:os.replace(name,path)
    finally:name.unlink(missing_ok=True)


def private_file(path):
    sys.path.insert(0,str(ROOT)) if str(ROOT) not in sys.path else None
    from private_permissions import owner_private
    try:return not path.is_symlink() and path.is_file() and owner_private(path)
    except OSError:return False


def read_preference(data):
    path=data/'launcher-state.json'
    try:
        if not private_file(path) or path.stat().st_size>4096:return None
        saved=json.loads(path.read_text(encoding='utf-8'))
        return saved if isinstance(saved,dict) and saved.get('schema')==1 else None
    except (OSError,ValueError):return None


def valid_owner(data):
    stored=data/'admin-password.json'
    if not private_file(stored):return False
    from lan_setup import Ownership
    owner=Ownership(data,'http://127.0.0.1:8781')
    try:
        owner.prepare(LOOPBACK,False)
        return bool(owner.record)
    except (OSError,ValueError,KeyError,TypeError):
        return False


def main(argv=None):
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--lan-address',metavar='IP',help='Choose the exact Windows Private IPv4 for TV only.')
    args.add_argument('--tv-port',type=cli_tv_port,metavar='PORT',help='Choose a TV port; Admin remains on 8781.')
    args.add_argument('--data',type=Path,help='Override the private per-user data directory.')
    scope=args.add_mutually_exclusive_group()
    scope.add_argument('--lan',action='store_true',help='Request opt-in TV sharing; UAC permission remains explicit.')
    scope.add_argument('--gui-bootstrap',action='store_true',help=argparse.SUPPRESS)
    scope.add_argument('--gui-reconfigure','--gui-tv-port',action='store_true',help=argparse.SUPPRESS)
    scope.add_argument('--loopback',action='store_true',help='Keep TV and Admin on this PC.')
    scope.add_argument('--check-network-config',action='store_true',help='Check approved scoped HTTPS and exact rules without opening a listener.')
    scope.add_argument('--secure-owner-bootstrap',action='store_true',help=argparse.SUPPRESS)
    scope.add_argument('--tv-guide',choices=('list','local','admin-list','admin-local','port','uninstall-tv'),help=argparse.SUPPRESS)
    scope.add_argument('--tray-session',choices=('verified','local','approved','admin-approved'),help=argparse.SUPPRESS)
    scope.add_argument('--secure-network',action='store_true',help='Start explicitly provisioned independent HTTPS services; no firewall changes.')
    scope.add_argument('--resume',action='store_true',help='Use saved verified scope without prompting, browser or UAC.')
    scope.add_argument('--revoke-share',action='store_true',help='Persist local-only scope and signal the running instance to close sharing.')
    args.add_argument('--no-browser',action='store_true')
    options=args.parse_args(argv)
    if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
    from scripts.windows_scope_plan import install_scope_flags, make_plan, certificate_handshake
    guided=options.gui_bootstrap or options.gui_reconfigure
    if (options.resume or options.revoke_share or guided) and (options.lan_address or options.tv_port is not None):
        args.error('Explicit CLI address or port is only for interactive CLI setup.')

    if sys.version_info<(3,11) or sys.platform!='win32':
        print('Use the packaged native Windows launcher.',file=sys.stderr);return 2
    user_data=os.environ.get('LOCALAPPDATA')
    if not options.data and not user_data:
        print('LOCALAPPDATA unavailable; supply --data.',file=sys.stderr);return 2
    data=(options.data or Path(user_data)/'Radio Valley Live').resolve()
    try:
        request=install_scope_flags(data)
        if request is None:
            request={'admin':False,'wallboard':False}
    except (OSError,ValueError):
        print('Saved network preferences could not be verified. Nothing started.',file=sys.stderr)
        return 3
    if options.tv_guide:
        from scripts.windows_tv import run,retire_tv
        try:
            if options.tv_guide in ('port','uninstall-tv'):
                if options.data or not user_data or (options.tv_guide=='port')!=(options.tv_port is not None):return 3
                return retire_tv(data,options.tv_port)
            return run(options.tv_guide,data)
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):return 3
    if options.secure_owner_bootstrap:
        if not request or not any(request.values()) or os.path.lexists(data/'admin-password.json'):
            return 3
        bootstrap=read_gui_setup(sys.stdin.buffer)
        if not bootstrap or bootstrap['share']:
            return 3
        try:
            if not claim_fresh_owner(data,bootstrap.pop('password')) or not valid_owner(data):return 3
            write_state(data/'launcher-state.json',loopback_preference(bootstrap['tvPort']))
            return 0
        except (OSError,ValueError,TypeError):
            return 3
        finally:
            bootstrap.clear()
    if options.secure_network or options.check_network_config or options.tray_session:
        if options.lan_address or not request or (not options.tray_session and not any(request.values())):
            print('Explicit Windows installer LAN choices and owner-only network settings are required.',file=sys.stderr)
            return 3
        from server import scoped_network, serve
        port=options.tv_port if options.tv_port is not None else tv_preference(read_preference(data))
        executable=str(Path(sys.executable).resolve())
        from scripts.windows_tv import TvVerification, VerificationError, approve, log
        verification=TvVerification(data)
        admin_verification=TvVerification(data,admin=True)
        approving='admin' if options.tray_session=='admin-approved' else 'wallboard' if options.tray_session=='approved' else None
        if approving:
            try:
                if options.tv_port is not None:raise VerificationError(45)
                approve(data,admin_verification if approving=='admin' else verification,sys.stdin.buffer.read(4097))
                request=install_scope_flags(data)
                if not request or not request[approving]:raise VerificationError(48)
            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as err:
                code=err.code if isinstance(err,VerificationError) else 48
                if not verification.failure:log(data,code)
                verification.close();admin_verification.close()
                return code
        active=request.copy()
        def checked_plan(probe=False):
            if (install_scope_flags(data) or dict(admin=False,wallboard=False))!=request:raise ValueError('Network approval changed.')
            return make_plan(data,active,port,executable,load_networks,scoped_network,check_rule,select_lan,rule_query,certificate_probe=certificate_handshake if probe else None,verify_http=verification.check,verify_admin=admin_verification.check)
        try:
            if options.tray_session:
                if not valid_owner(data):return 3
                active=dict(admin=False,wallboard=False)
                if options.tray_session in ('verified','approved','admin-approved'):
                    for role in ('wallboard','admin'):
                        if not request[role]:continue
                        active[role]=True
                        try:checked_plan(probe=True)
                        except (OSError,ValueError,TypeError,subprocess.SubprocessError):
                            if role==approving or (role=='wallboard' and verification.failure):
                                return (admin_verification if role=='admin' else verification).failure or 46
                            active[role]=False
            argv,addresses=checked_plan(probe=True)
            if options.check_network_config:
                print('Verified the approved Windows network, service rules and any configured TLS chains.')
                return 0
            if not valid_owner(data) and (os.path.lexists(data/'admin-password.json') or not preclaim(data,LOOPBACK)):
                raise ValueError('Create and validate the local Admin password first.')
            if not valid_owner(data):raise ValueError('Admin password could not be verified.')
            stop=threading.Event()
            revoked=threading.Event()
            status=data/'launcher-active.json'
            nonce=secrets.token_hex(16)
            def on_ready(stop_server):
                write_state(status,{'schema':2,'pid':os.getpid(),'bootId':nonce,'adminLan':active['admin'],
                    'wallboardLan':active['wallboard'],'adminUrl':addresses['admin'],'tvUrl':addresses['wallboard'],'tvPort':port})
                print(f"Admin: {addresses['admin']} | Wallboard: {addresses['wallboard']}",flush=True)
                def recheck():
                    while not stop.wait(8):
                        try:
                            if checked_plan(probe=active["admin"])!=(argv,addresses):raise ValueError('Network scope changed.')
                        except (OSError,ValueError,TypeError,subprocess.SubprocessError):
                            revoked.set()
                            stop_server()
                            return
                if any(active.values()):threading.Thread(target=recheck,name='rvl-verified-windows-network',daemon=True).start()
            try:
                serve(argv=argv+(['--windows-tempest'] if not active['admin'] else []),on_ready=on_ready)
            finally:
                stop.set()
                try:
                    if json.loads(status.read_text(encoding='utf-8')).get('bootId')==nonce:
                        status.unlink(missing_ok=True)
                except (OSError,ValueError,AttributeError):pass
            return (verification.failure or 46) if revoked.is_set() else 0
        except (OSError,ValueError,subprocess.SubprocessError):
            if verification.failure:return verification.failure
            print('Requested private LAN services are unavailable. Confirm the trusted certificate, separate Private rules, and assigned subnet. Nothing will be substituted.',file=sys.stderr)
            return 3
        finally:verification.close();admin_verification.close()
    if request is not None:
        # New installer choices must never flow through the old Guest LAN switch.
        if any(request.values()) or options.lan or options.lan_address:
            print('Use TV sharing in the tray or configure LAN Admin separately. No LAN viewer or Admin was started.',file=sys.stderr)
            return 3
    pref=data/'launcher-state.json'
    active_path=data/'launcher-active.json'
    previously=read_preference(data)
    if options.revoke_share:
        write_state(pref,loopback_preference(tv_preference(previously),remembered_lan(previously)))
        print('TV sharing revoked. Managed listeners close on recheck; stop the tray-owned PID now to close immediately.')
        return 0
    bootstrap=None
    gui_share=False
    port=options.tv_port or tv_preference(previously)
    if guided:
        if options.gui_bootstrap and os.path.lexists(data/'admin-password.json'):
            print('Admin ownership already exists or requires repair. Nothing started.',file=sys.stderr)
            return 3
        bootstrap=read_gui_setup(sys.stdin.buffer,reconfigure=options.gui_reconfigure)
        if bootstrap is None:
            print('Invalid or cancelled setup. Choose an unused TV port from 1024 to 65535, excluding 8781.',file=sys.stderr)
            return 2 if options.gui_reconfigure else 3
        gui_share=bootstrap['share']
        if request is not None and gui_share:
            print('Use the independent trusted LAN setup first. Nothing started.',file=sys.stderr)
            return 3
        port=bootstrap['tvPort']
    ip,subnet,interface=LOOPBACK,None,'This computer'
    saved=loopback_preference(port,remembered_lan(previously))
    try:
        ports_are_free(ip,port)
    except OSError as exc:
        print(str(exc),file=sys.stderr)
        return 2
    if options.gui_bootstrap:
        try:
            if not claim_fresh_owner(data,bootstrap.pop('password')) or not valid_owner(data):
                print('Could not claim an owner-only Admin password. Nothing started.',file=sys.stderr)
                return 3
        except (OSError,ValueError,TypeError):
            print('Could not claim an owner-only Admin password. Nothing started.',file=sys.stderr)
            return 3
        finally:
            bootstrap.clear()
    elif not valid_owner(data):
        if options.resume or options.gui_reconfigure or os.path.lexists(data/'admin-password.json') or not preclaim(data,LOOPBACK) or not valid_owner(data):
            print('Run interactive setup to create a valid private Admin password. Nothing started.',file=sys.stderr)
            return 3
    # The owned server only reads the existing hashed ownership record.
    os.environ.pop('RVL_ADMIN_PASSWORD',None)
    os.environ.pop('RVL_HOUSEHOLD_PASSWORD',None)
    from server import serve
    nonce=secrets.token_hex(16)
    stop=threading.Event()
    switched=threading.Event()
    actual_scope='lan' if subnet else 'loopback'
    admin,tv=links(ip,port)
    with TemporaryDirectory(prefix='rvl-windows-links-') as tmp:
        camera_preview={'status':'unavailable','url':None}
        def preview_ready(info):
            camera_preview.update(safe_camera_preview(info))
        def ready(stop_server):
            if not options.resume:
                write_state(pref,saved)
            write_state(active_path,{'schema':1,'pid':os.getpid(),'bootId':nonce,'scope':actual_scope,
                'adminUrl':admin,'tvUrl':tv,'tvPort':port,
                'cameraPreviewStatus':camera_preview['status'],'cameraPreviewUrl':camera_preview['url']})
            print(f'Admin (this PC only): {admin}\nTV viewer: {tv}',flush=True)
            if not options.resume and not options.no_browser:
                home=Path(tmp)/'radio-valley-links.html'
                home.write_text(render_links(ip,subnet,interface,port,camera_preview),encoding='utf-8')
                try:webbrowser.open(home.as_uri(),new=2)
                except webbrowser.Error:pass
        try:
            serve(argv=(['--data',str(data),'--loopback-owned','--require-owner','--viewer-port',str(port)] +
                       (['--single-wallboard','--windows-tempest'] if request is not None else ['--local-camera-preview']) +
                       (['--windows-tv-lan',ip,'--windows-tv-subnet',subnet] if subnet else [])),on_ready=ready,on_preview_ready=preview_ready)
        except OSError as exc:
            print(f'Unable to start the owner-only server on TV port {port} / Admin {ADMIN_PORT}: {exc}. Close the conflicting process or choose another TV port.',file=sys.stderr)
            return 2
        finally:
            stop.set()
            try:
                if json.loads(active_path.read_text(encoding='utf-8')).get('bootId')==nonce:
                    active_path.unlink(missing_ok=True)
            except (OSError,ValueError,AttributeError):pass
    return 4 if switched.is_set() else 0


if __name__ == '__main__':
    raise SystemExit(main())
