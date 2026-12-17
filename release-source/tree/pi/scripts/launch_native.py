"""Raspberry Pi ARM64 trusted-LAN launcher; no firewall or router changes."""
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
from server import server_port, viewer_port, scoped_network, serve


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
                device=Path('/sys/class/net')/name
                if not (device/'device').exists() or '/virtual/' in str(device.resolve()):continue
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
    if args.loopback:return None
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


def default_data():
    return Path.home()/'.local/state/radio-valley-live-pi'


def launch(argv=None):
    import fcntl
    import threading
    import json
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--loopback',action='store_true',help='Keep TV and Admin local.')
    parser.add_argument('--admin-port',type=server_port,default=8781)
    parser.add_argument('--tv-port','--viewer-port',type=viewer_port,default=8780)
    parser.add_argument('--password-stdin',action='store_true',help='Read the first Admin password from protected stdin.')
    parser.add_argument('--check',action='store_true',help='Check choices without listening or saving.')
    args=parser.parse_args(argv)
    args.viewer_port=args.tv_port
    system=platform.system()
    if args.admin_port==args.viewer_port:raise ValueError('Use different ports for TV and Admin.')
    selected=guided_plan(system,args)
    admin=f'http://127.0.0.1:{args.admin_port}/'
    if args.check:
        print('TV scope:',selected or 'local','Admin:',admin)
        return 0
    available_ports('127.0.0.1',args.admin_port,None)
    if not selected:available_ports('127.0.0.1',None,args.viewer_port)
    data=Store(default_data()).directory
    lock=os.open(data,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('This Pi host is already running.')
        owner=Ownership(data,admin.rstrip('/'))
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
        from lan_setup import atomic_private
        marker=data/'pi-viewer.json'
        marker.unlink(missing_ok=True)
        common=['--require-owner','--loopback-owned','--single-wallboard','--data',str(data),
                '--admin-port',str(args.admin_port),'--tv-port',str(args.viewer_port)]
        print('Admin username is admin. Ctrl+C stops the host.',flush=True)
        while True:
            done=threading.Event()
            changed=threading.Event()
            def ready(stop):
                if selected:
                    def watch():
                        while not done.wait(3):
                            try:
                                if selected in local_interfaces(system):continue
                            except (OSError,ValueError):pass
                            changed.set()
                            stop()
                            return
                    threading.Thread(target=watch,daemon=True).start()
                atomic_private(marker,json.dumps([selected,args.viewer_port]).encode())
            extra=[]
            if selected:
                extra=['--windows-tv-lan',selected[1],'--windows-tv-subnet',selected[2],'--wallboard-http']
                print('HTTP TV is unencrypted. Never forward this port. Use Guest to hide private content.',flush=True)
            try:
                if selected and selected not in local_interfaces(system):changed.set()
                else:serve(argv=common+extra,on_ready=ready)
            except OSError:
                if not selected:raise
                changed.set()
            finally:
                done.set()
                marker.unlink(missing_ok=True)
            if not changed.is_set():return 0
            print('Home network changed or unavailable. Returning to local TV. Restart to retry.',flush=True)
            selected=None
    finally:os.close(lock)
