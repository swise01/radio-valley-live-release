"""Native Linux/macOS trusted-LAN launcher; no firewall or router changes."""
from argparse import ArgumentParser
from getpass import getpass
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lan_setup import Ownership, private_address
from settings import Store
from server import server_port, viewer_port, scoped_network, scoped_tls


def output(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=4).stdout


def trusted_device(name):
    return bool(re.fullmatch(r'[a-zA-Z0-9_.-]+',name)) and not name.lower().startswith(
        ('utun','tun','tap','wg','tailscale','docker','veth','virbr','llw','awdl','lo'))


def local_interfaces(system):
    from ipaddress import IPv4Address, IPv4Network
    rows=[]
    for _,name in socket.if_nameindex():
        if not trusted_device(name) or name.startswith(('bridge','br-','vmnet','vbox','zt','ipsec','vpn','ppp','p2p','ham','gif','stf')):continue
        try:
            if system=='Darwin':
                from tempest_udp import darwin_owned_ipv4
                addresses=darwin_owned_ipv4(name)
            else:
                import fcntl,struct
                request=struct.pack('256s',name.encode('ascii'))
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                    def inspect(code):return fcntl.ioctl(sock.fileno(),code,request)
                    flags=struct.unpack_from('H',inspect(0x8913),16)[0]
                    if flags & 0x43!=0x43 or flags & 0x18:continue
                    addresses=[(IPv4Address(inspect(0x8915)[20:24]),IPv4Address(inspect(0x891b)[20:24]))]
            for address,mask in addresses:
                network=IPv4Network(f'{address}/{mask}',strict=False)
                if network.prefixlen>30 or address in (network.network_address,network.broadcast_address):continue
                scoped_network(str(address),str(network))
                rows.append((name,str(address),str(network)))
        except (OSError,ValueError):continue
    return sorted(row for row in rows if sum(other[1]==row[1] for other in rows)==1)


def choose_tv(system,args):
    if any((args.loopback,args.yes_lan,args.admin_access,args.wallboard_access,args.https,
            args.address,args.subnet,args.admin_tls,args.wallboard_tls)):return None
    if not sys.stdin.isatty() or args.password_stdin:
        scope=tuple(os.environ.get(key) for key in ('RVL_TV_INTERFACE','RVL_TV_ADDRESS','RVL_TV_SUBNET'))
        if not any(scope):return None
        if not all(scope) or scope not in local_interfaces(system):
            print('Headless TV scope unavailable. Staying local. Check the three RVL_TV settings and restart.',file=sys.stderr)
            return None
        return scope
    if args.check:return None
    print('Radio Valley Live · Admin stays on this computer.')
    if input('Share the read-only TV screen on your trusted home network? [y/N] ').strip().lower() not in ('yes','y'):return None
    try:rows=local_interfaces(system)
    except OSError:rows=[]
    if not rows:
        print('No eligible home adapter. Staying local. Connect to your home network and reopen the launcher to retry.')
        return None
    for i,(name,address,cidr) in enumerate(rows,1):print(f'{i}. {name}   {address}   {cidr}')
    value=input('Choose the number of your home adapter, or press Return to stay local: ').strip()
    if value not in {str(i+1) for i in range(len(rows))}:return None
    name,address,cidr=rows[int(value)-1]
    print(f'Anyone on {cidr} can see the unencrypted display at http://{address}:{args.viewer_port}/ without signing in.')
    print('Use Guest to hide private pages. Never forward this port. No firewall rules will be changed.')
    if input(f'Allow TV viewing on {name} for this run? [y/N] ').strip().lower() in ('y','yes'):return name,address,cidr
    return None


def guided_plan(system,args):
    try:
        selection=choose_tv(system,args)
        if selection:
            adapter,address,cidr=selection
            if selection not in local_interfaces(system):raise ValueError('Home network changed.')
            assigned(address)
            if not args.check:available_ports(address,None,args.viewer_port)
            args.wallboard_access='private-lan'
            args.address,args.subnet=address,cidr
            return selection
    except (OSError,ValueError,EOFError):
        print('TV access was unavailable. Staying local. Check permissions and restart to retry.')
    return None


def assigned(address):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
        try:
            probe.bind((address,0))
        except OSError as error:
            raise ValueError('This private address is not assigned to this computer. No listener was started.') from error


def available_ports(address, admin_port, tv_port):
    # Advisory preflight before ownership writes. The actual server also checks
    # bind errors, including a competing process between these operations.
    for label,port in (('Admin',admin_port),('TV',tv_port)):
        if port is None:continue
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
                probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                probe.bind((address,port))

        except OSError as error:
            guidance='Close the process using it or select another TV port.' if label=='TV' else 'Close the process using it.'
            raise ValueError(f'{label} port {port} is unavailable on {address}. {guidance} Nothing was started.') from error


def default_data(system):
    if system=='Darwin':
        return Path.home()/'Library/Application Support/Radio Valley Live'
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'radio-valley-live'


def access_plan(system,args):
    if args.loopback and any((args.admin_access=='private-lan',args.wallboard_access=='private-lan',
                             args.yes_lan,args.admin_tls,args.wallboard_tls,args.address,args.subnet)):
        raise ValueError('Use --loopback alone for two local listeners.')
    if args.https:
        raise ValueError('Installation-local self-signed HTTPS is no longer used. Supply trusted service certificates.')
    requested={'admin':args.admin_access,'wallboard':args.wallboard_access}
    certs={'admin':args.admin_tls,'wallboard':args.wallboard_tls}
    chosen={}
    for name in requested:
        mode=requested[name] or ('private-lan' if args.yes_lan and name=='wallboard' else None)
        if mode=='local' and certs[name]:
            raise ValueError(name+' TLS was configured but its scope is local.')
        if mode is None:
            # Headless Linux is network-capable by default, but never opens a
            # plaintext or unscoped listener when configuration is missing.
            mode='private-lan' if system=='Linux' and not args.loopback and certs[name] else 'local'
        if name=='admin' and mode=='private-lan' and not certs[name]:
            raise ValueError(name+' LAN unavailable: configure trusted hostname, certificate and private key.')
        chosen[name]=mode
    remote=any(v=='private-lan' for v in chosen.values())
    address='127.0.0.1'
    cidr=None
    if remote:
        if not args.address or not args.subnet:
            raise ValueError('Private LAN requires the exact assigned IPv4 and approved local subnet.')
        address,cidr=scoped_network(args.address,args.subnet)
        assigned(address)
        for name in chosen:
            if chosen[name]=='private-lan' and certs[name]:
                from scripts.windows_scope_plan import certificate_handshake
                certificate_handshake(scoped_tls(*certs[name]),certs[name][0])
    return chosen,certs,address,cidr


def launch(argv=None):
    system=platform.system()
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--address',help='Exact assigned LAN IPv4 (required for either private-LAN choice).')
    parser.add_argument('--subnet',help='Exact approved LAN IPv4 subnet (no public or wildcard scope).')
    parser.add_argument('--loopback',action='store_true',help='Keep both listeners on this computer.')
    parser.add_argument('--admin-access',choices=('local','private-lan'))
    parser.add_argument('--wallboard-access',choices=('local','private-lan'))
    parser.add_argument('--admin-tls',nargs=3,metavar=('HOST','CERT','KEY'))
    parser.add_argument('--wallboard-tls',nargs=3,metavar=('HOST','CERT','KEY'))
    parser.add_argument('--tempest-interface',help='Make direct Tempest available in owned Admin on this exact macOS or Linux interface.')
    parser.add_argument('--tempest-address',help='Exact assigned IPv4 of the passive receiver interface; required with local Admin.')
    parser.add_argument('--tempest-subnet',help='Exact approved private CIDR of the passive receiver; required with local Admin.')
    parser.add_argument('--data',type=Path,help='Owner-only settings location; by default uses your user profile.')
    parser.add_argument('--admin-port',type=server_port,default=8781)
    parser.add_argument('--viewer-port','--tv-port',type=viewer_port,default=os.environ.get('RVL_TV_PORT',8780))
    parser.add_argument('--https',action='store_true',help='Retired self-signed HTTPS option.')
    parser.add_argument('--yes-lan',action='store_true',help='Explicit opt-in to the Wallboard LAN (not Admin).')
    parser.add_argument('--password-stdin',action='store_true',help='Read one new Admin password from stdin, never argv or environment.')
    parser.add_argument('--check',action='store_true',help='Verify the proposed scopes without starting listeners or writing settings.')
    args=parser.parse_args(argv)
    try:
        if system not in ('Linux','Darwin'):
            raise ValueError('This package is for native Linux or macOS.')
        if args.admin_port==args.viewer_port:
            raise ValueError('Admin and Wallboard need distinct ports.')
        if system=='Linux' and 'microsoft' in platform.release().lower():
            raise ValueError('This secure split launcher requires native Linux, not WSL.')
        selected=guided_plan(system,args)
        chosen,certs,address,cidr=access_plan(system,args)
        if chosen['wallboard']=='private-lan' and not selected:
            selected=next((row for row in local_interfaces(system) if row[1:]==(address,str(cidr))),None)
            if not selected:raise ValueError('The approved TV subnet must match an active home adapter.')
        remote_admin=chosen['admin']=='private-lan'
        remote_board=chosen['wallboard']=='private-lan'
        tempest_args=[]
        if args.tempest_address or args.tempest_subnet:
            if not (args.tempest_interface and args.tempest_address and args.tempest_subnet):
                raise ValueError('Provide the exact Tempest interface, IPv4 address and subnet together.')
        if args.tempest_interface:
            from tempest_udp import native_tempest_scope
            receive_address,receive_subnet=address,cidr
            if args.tempest_address:
                receive_address,receive_subnet=scoped_network(args.tempest_address,args.tempest_subnet)
                if remote_admin and (receive_address!=address or receive_subnet!=cidr):
                    raise ValueError('Tempest must match the approved HTTPS Admin interface and subnet.')
            if not remote_admin and not args.tempest_address:
                raise ValueError('Local Admin needs the exact Tempest receive interface, IPv4 address and subnet.')
            native_tempest_scope(args.tempest_interface,receive_address,receive_subnet)
            tempest_args=['--tempest-interface',args.tempest_interface]
            if args.tempest_address:
                tempest_args+=['--tempest-address',receive_address,'--tempest-subnet',str(receive_subnet)]
        admin=f'https://{certs["admin"][0]}:{args.admin_port}/' if remote_admin else f'http://127.0.0.1:{args.admin_port}/'
        viewer=(f'https://{certs["wallboard"][0]}:{args.viewer_port}/' if certs['wallboard'] else
                f'http://{address if remote_board else "127.0.0.1"}:{args.viewer_port}/')
        if not remote_board and not args.check:print('Local TV only. Restart the launcher to choose TV sharing.')
        print(f'Admin: {admin}\nWallboard: {viewer}',flush=True)
        if remote_board:
            print('Anyone who can reach this Wallboard address on your private network can see what it shows.',flush=True)
            if not certs['wallboard']:print('TV data is unencrypted on this trusted LAN. Never forward this port.',flush=True)
        if args.check:
            return 0
        if os.geteuid()==0:
            raise ValueError('Start as your regular account, not root.')
        # The listeners use distinct scopes even when they share an interface.
        available_ports(address if remote_admin else '127.0.0.1',args.admin_port,None)
        available_ports(address if remote_board else '127.0.0.1',None,args.viewer_port)
        # Claim ownership locally before listeners appear, so a network client cannot win first setup.
        data=(args.data or default_data(system)).expanduser().absolute()
        if args.data is not None and data.is_symlink():
            raise ValueError('Use an owner-only data directory, not a symbolic link.')
        os.umask(0o077)
        owner=Ownership(Store(data).directory,admin.rstrip('/'))
        owner.prepare("127.0.0.1",False)
        if not owner.record:
            if args.password_stdin:
                value=sys.stdin.readline(130).rstrip('\r\n')
            elif sys.stdin.isatty():
                value=getpass('Choose an Admin password (at least 4 characters; longer is better): ')
                if value!=getpass('Confirm Admin password: '):
                    raise ValueError('Passwords did not match.')
            else:
                raise ValueError('For headless first launch use --password-stdin; nothing was started.')
            owner.open_setup()
            if not owner.claim(value):
                raise ValueError('Use 4–128 printable characters for Admin.')
        command=[sys.executable,'-B',str(ROOT/'server.py'),'--require-owner','--data',str(data),
                 '--admin-port',str(args.admin_port),'--viewer-port',str(args.viewer_port)]
        command+=['--loopback-owned','--single-wallboard']
        if remote_board:
            command+=['--windows-tv-lan',address,'--windows-tv-subnet',str(cidr)]
            command+=['--wallboard-tls',*certs['wallboard']] if certs['wallboard'] else ['--wallboard-http']
        if remote_admin:
            command+=['--split-admin-tls',address,str(cidr),*certs['admin']]
        command+=tempest_args
        print('Admin username: admin. The TV viewer does not require a password. Ctrl+C stops both.',flush=True)
        env={k:v for k,v in os.environ.items() if k not in ('RVL_ADMIN_PASSWORD','RVL_HOUSEHOLD_PASSWORD','PYTHONHOME','PYTHONPATH')}
        if selected and not remote_admin:
            import threading
            from server import serve
            for key in ('RVL_ADMIN_PASSWORD','RVL_HOUSEHOLD_PASSWORD','PYTHONHOME','PYTHONPATH'):os.environ.pop(key,None)
            changed=threading.Event()
            done=threading.Event()
            def ready(stop):
                def watch():
                    while not done.wait(5):
                        try:
                            if selected in local_interfaces(system):continue
                        except (OSError,ValueError):pass
                        changed.set()
                        stop()
                        return
                threading.Thread(target=watch,daemon=True).start()
            try:
                if selected not in local_interfaces(system):changed.set()
                else:serve(argv=command[3:],on_ready=ready)
            except (PermissionError,OSError):
                changed.set()
            finally:done.set()
            if not changed.is_set():return 0
            print('Home network unavailable or changed. Returning to local TV. Restart to retry sharing.',flush=True)
            command=command[:command.index('--windows-tv-lan')]+tempest_args
        os.execve(sys.executable,command,env)
    except (ValueError,OSError,subprocess.SubprocessError,EOFError,KeyboardInterrupt) as error:
        message=str(error) if isinstance(error,ValueError) else 'Could not detect or start the trusted LAN. Check your LAN IPv4 and ports, then try again.'
        print(message,file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(launch())
