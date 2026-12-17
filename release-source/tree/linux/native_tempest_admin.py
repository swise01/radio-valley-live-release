"""Choose an eligible local default route on Listen or verified station resume."""
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
from private_permissions import owner_private
from tempest_udp import native_tempest_scope

def mac_routes(hardware,table):
    devices=set()
    for block in hardware.split('Hardware Port: ')[1:]:
        kind=block.splitlines()[0].lower()
        match=re.search(r'^Device: (en[0-9]+)$',block,re.M)
        if match and (kind=='wi-fi' or 'ethernet' in kind or 'lan' in kind) and not re.search('vpn|virtual|bridge|iphone|vlan',kind):
            devices.add(match.group(1))
    for line in table.splitlines():
        row=line.split()
        if len(row)>=4 and row[0]=='default' and 'U' in row[2] and 'G' in row[2] and row[3] in devices:
            yield row[3],row[1],0

def linux_routes(table,physical):
    for line in table.splitlines()[1:]:
        row=line.split()
        if len(row)<8 or row[1]!='00000000' or row[7]!='00000000' or not re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',row[0]):continue
        try:
            flags=int(row[3],16)
            metric=int(row[6])
            gateway=str(ipaddress.IPv4Address(bytes.fromhex(row[2])[::-1]))
        except ValueError:continue
        if flags&3==3 and not flags&0x200 and metric>=0 and physical(row[0]):
            yield row[0],gateway,metric

def routes():
    if sys.platform=='linux':
        def physical(name):
            device=Path('/sys/class/net')/name
            return (device/'device').exists() and '/virtual/' not in str(device.resolve()) and (device/'type').read_text().strip()=='1'
        return list(linux_routes(Path('/proc/net/route').read_text(),physical))
    if sys.platform=='darwin':
        def read(*args):
            try:return subprocess.run(args,capture_output=True,text=True,check=True,timeout=5).stdout
            except subprocess.SubprocessError as exc:raise OSError('Route unavailable') from exc
        return list(mac_routes(read('/usr/sbin/networksetup','-listallhardwareports'),read('/usr/sbin/netstat','-rn','-f','inet')))
    return []

def adapter_choices():
    from scripts.launch_native import local_interfaces
    links=local_interfaces({'linux':'Linux','darwin':'Darwin'}[sys.platform])
    options={}
    for adapter,via,metric in routes():
        for name,address,cidr in links:
            if adapter!=name:continue
            try:
                network=ipaddress.IPv4Network(cidr)
                gateway=ipaddress.IPv4Address(via)
                if gateway not in network or gateway in (network.network_address,network.broadcast_address,ipaddress.IPv4Address(address)):continue
                scope=native_tempest_scope(name,address,network)
                key=(name,address,cidr)
                if key not in options or metric<options[key][0]:options[key]=(metric,scope)
            except (OSError,ValueError):continue
    if not options:return []
    least=min(value[0] for value in options.values())
    return [(dict(interface=n,address=a,cidr=c),scope) for (n,a,c),(m,scope) in options.items() if m==least]

def identity(choice):
    return hashlib.sha256(json.dumps(choice,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class NativeTempestAdmin:
    def __init__(self,directory):
        self.root=Path(directory)
        self.choice=None
        self.invalid=False
        self.message=''
    def controller(self,choice,scope,active=False):
        from tempest_udp import TempestControl
        folder=self.root/'tempest-native'
        folder.mkdir(mode=0o700,exist_ok=True)
        if folder.is_symlink() or not folder.is_dir() or not owner_private(folder):
            raise ValueError('Tempest settings must remain owner-only.')
        control=TempestControl(folder,scope,active=active,scope_id=identity(choice))
        self.choice=choice
        self.invalid=False
        self.message=''
        return control
    def resume(self):
        from tempest_udp import TempestControl
        pin=self.root/'tempest-native'/'tempest-station.json'

        if pin.is_symlink() or not pin.is_file() or not owner_private(pin) or pin.stat().st_size>512:raise ValueError
        saved=json.loads(pin.read_text(encoding='utf-8'))
        if not isinstance(saved,dict):raise ValueError
        for choice,scope in adapter_choices():
            if identity(choice)==saved.get('scope'):return self.controller(choice,scope,active=True)
        raise ValueError('Saved station network unavailable.')
