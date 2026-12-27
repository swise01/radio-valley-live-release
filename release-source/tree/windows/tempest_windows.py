"""Native IPv4 Tempest reception; opt-in integration passes an approved Private adapter."""
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
import ctypes as C
import json
import select
import socket
import struct
import subprocess
import sys
import uuid
from time import monotonic

PRIVATE=tuple(IPv4Network(s) for s in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
PORT=50222
# Cold NetTCPIP/NetAdapter module import can exceed 12 seconds on real Windows.
# Keep the process bounded; caller performs discovery in a background worker.
INVENTORY_TIMEOUT=45
IP_PKTINFO=19
SIO_GET_EXTENSION_FUNCTION_POINTER=0xc8000006
WSAID_WSARECVMSG=uuid.UUID('f689d7c8-6f1f-436b-8a53-e54fe351c322')
MSG_TRUNC, MSG_CTRUNC=0x0100,0x0200
WSAEWOULDBLOCK, WSAEMSGSIZE=10035,10040
HEADER=struct.Struct('@Nii')
ALIGN=C.sizeof(C.c_void_p)

# Fixed local read-only commands. Never interpolate interface/addresses into code.
INVENTORY=r"""
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$rows=@()
$profiles=@(Get-NetConnectionProfile)
$physical=@(Get-NetAdapter -Physical)
$addresses=@(Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred)
$interfaces=@(Get-NetIPInterface -AddressFamily IPv4)
$routes=@(Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore | Where-Object { $_.DestinationPrefix -eq '0.0.0.0/0' })
foreach ($p in $profiles) {
  $idx=$p.InterfaceIndex
  if ($p.NetworkCategory -ne 'Private' -or @($profiles | Where-Object InterfaceIndex -eq $idx).Count -ne 1) {continue}
  $nic=@($physical | Where-Object { $_.InterfaceIndex -eq $idx -or $_.ifIndex -eq $idx })
  $link=@($interfaces | Where-Object InterfaceIndex -eq $idx)
  if ($nic.Count -ne 1 -or $link.Count -ne 1 -or $link[0].ConnectionState -ne 'Connected' -or $null -eq $link[0].InterfaceMetric) {continue}
  if ($nic[0].Virtual -eq $true -or $nic[0].HardwareInterface -eq $false -or $nic[0].Status -ne 'Up') {continue}
  foreach ($route in @($routes | Where-Object InterfaceIndex -eq $idx)) {
    if ($null -eq $route.RouteMetric -or $route.State -eq 'Dead') {continue}
    foreach ($n in @($addresses | Where-Object InterfaceIndex -eq $idx)) {
      if ($n.SkipAsSource) {continue}
      $rows+=[pscustomobject]@{Index=[int]$idx;Interface=[string]$p.InterfaceAlias;Address=[string]$n.IPAddress;
        Prefix=[int]$n.PrefixLength;Metric=([int64]$route.RouteMetric+[int64]$link[0].InterfaceMetric);
        Gateway=[string]$route.NextHop;Physical=$true;Profile=[string]$p.NetworkCategory;
        Description=[string]$nic[0].InterfaceDescription;Domain=[string]$p.DomainAuthenticationKind}
    }
  }
}
ConvertTo-Json -InputObject @($rows) -Compress
"""

def eligible(rows):
    import re
    if not isinstance(rows,list) or len(rows)>128:raise ValueError('Adapter inventory was incomplete.')
    candidates={}
    for row in rows:
        try:
            if (row['Physical'] is not True or row['Profile']!='Private' or row.get('Domain','') not in ('','None','0') or
                type(row['Metric']) is not int or not 0<=row['Metric']<=0xffffffff or
                re.search(r'vpn|virtual|tunnel|wireguard|tailscale|hyper-v|vmware|vbox|loopback|tap-windows|anyconnect|zerotier|wintun|fortinet|globalprotect|openvpn|wan miniport',row['Interface']+' '+row['Description'],re.I)):
                continue
            host=IPv4Address(row['Address'])
            net=IPv4Network((host,row['Prefix']),strict=False)
            gateway=IPv4Address(row['Gateway'])
            if gateway not in net or gateway in (net.network_address,net.broadcast_address,host):continue
            WindowsScope.approved([row],row['Interface'],row['Address'],str(net))
            key=(row['Index'],row['Address'],row['Prefix'],row['Interface'])
            if key not in candidates or candidates[key]['Metric']>row['Metric']:candidates[key]=row
        except (TypeError,ValueError,KeyError):continue
    if not candidates:return []
    least=min(row['Metric'] for row in candidates.values())
    return [r for r in candidates.values() if r['Metric']==least]

class InventoryError(OSError):
    """A bounded, user-actionable verification failure without raw command output."""


def inventory():
    if sys.platform!='win32':
        raise InventoryError('Native Windows is required for this receiver.')
    try:
        from scripts.launch_windows import POWERSHELL
        cp=subprocess.run([POWERSHELL,'-NoLogo','-NoProfile','-NonInteractive','-Command',INVENTORY],
                          timeout=INVENTORY_TIMEOUT,capture_output=True,text=True,encoding="utf-8",check=True,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired as e:
        raise InventoryError('Windows network verification timed out. The first network check can take longer on a busy PC. Retry Listen when Windows is ready.') from e
    except subprocess.CalledProcessError as e:
        raise InventoryError('Windows could not read its network adapter and route information. Check Windows network permissions, then retry Listen.') from e
    except OSError as e:
        raise InventoryError('Windows PowerShell network verification could not start. Check Windows system access, then retry Listen.') from e
    try:
        if len(cp.stdout)>32768:raise ValueError
        result=json.loads(cp.stdout.lstrip('\ufeff'))
        if not isinstance(result,list):raise ValueError
        return eligible(result)
    except (ValueError,TypeError) as e:
        raise InventoryError('Windows returned incomplete network information. Retry Listen; no adapter was approved.') from e


@dataclass(frozen=True)
class WindowsScope:
    interface:str
    index:int
    address:IPv4Address
    network:IPv4Network

    @classmethod
    def approved(cls, rows, interface, address, cidr):
        host,network=IPv4Address(address),IPv4Network(cidr,strict=True)
        if (not isinstance(interface,str) or not 1<=len(interface)<=128 or any(ord(x)<32 for x in interface)
                or not 16<=network.prefixlen<=30 or not any(network.subnet_of(block) for block in PRIVATE)
                or host not in network or host in (network.network_address,network.broadcast_address)):
            raise ValueError('Choose one explicitly approved Private Windows IPv4 adapter and subnet.')
        selected=[]
        for row in rows:
            if not isinstance(row,dict) or row.get('Address')!=str(host):continue
            index,prefix=row.get('Index'),row.get('Prefix')
            if (type(index) is not int or not 1<=index<=0xffffffff or
                row.get('Interface')!=interface or type(prefix) is not int or prefix!=network.prefixlen):
                raise ValueError('The approved Windows adapter or subnet changed.')
            selected.append(index)
        if len(selected)!=1:raise ValueError('The approved Windows adapter is unavailable or ambiguous.')
        return cls(interface,selected[0],host,network)

    @classmethod
    def from_owned_address(cls, interface, address, cidr):
        return cls.approved(inventory(),interface,address,cidr)

    def accept_source(self, source):
        try:addr=IPv4Address(source)
        except (TypeError,ValueError):return False
        return addr in self.network and addr not in (self.address,self.network.network_address,self.network.broadcast_address)

    def accept(self, source, destination, index):
        return self.accept_source(source) and index==self.index and destination in (
            self.address,self.network.broadcast_address,IPv4Address('255.255.255.255'))

    def open(self):
        return WindowsReceiver(self)


def _aligned(n):
    return (n+ALIGN-1)&~(ALIGN-1)

def decode_control(blob):
    """Return exactly one legitimate IN_PKTINFO (destination, adapter index)."""
    index=0
    pktinfo=[]
    while index<len(blob):
        if len(blob)-index<HEADER.size:return None
        length,level,kind=HEADER.unpack_from(blob,index)
        begin=index+_aligned(HEADER.size)
        end=index+length
        if end<begin or end>len(blob):return None
        if (level,kind)==(socket.IPPROTO_IP,IP_PKTINFO):
            if end-begin!=8:return None
            address,iface=struct.unpack('=4sI',blob[begin:end])
            pktinfo.append((IPv4Address(address),iface))
        index+=_aligned(length)
    return pktinfo[0] if len(pktinfo)==1 else None


DWORD=C.c_uint32
SOCKET=C.c_size_t
class WSABUF(C.Structure):
    _fields_=[('len',DWORD),('buf',C.c_void_p)]
class WSAMSG(C.Structure):
    _fields_=[('name',C.c_void_p),('namelen',C.c_int),('lpBuffers',C.POINTER(WSABUF)),
               ('dwBufferCount',DWORD),('Control',WSABUF),('dwFlags',DWORD)]


def _winsock_recvmsg(s):
    # WSAGetLastError reads the actual calling thread; do not swap ctypes last-error state.
    ws=C.WinDLL('Ws2_32.dll',winmode=0x800)
    ioctl=ws.WSAIoctl
    ioctl.argtypes=(SOCKET,DWORD,C.c_void_p,DWORD,C.c_void_p,DWORD,C.POINTER(DWORD),C.c_void_p,C.c_void_p)
    ioctl.restype=C.c_int
    ws.WSAGetLastError.argtypes=()
    ws.WSAGetLastError.restype=C.c_int
    extension=C.create_string_buffer(WSAID_WSARECVMSG.bytes_le,16)
    callback=C.c_void_p(); n=DWORD()
    if (ioctl(s.fileno(),SIO_GET_EXTENSION_FUNCTION_POINTER,extension,16,C.byref(callback),
              C.sizeof(callback),C.byref(n),None,None)!=0 or not callback.value or n.value!=C.sizeof(callback)):
        raise OSError('Windows UDP metadata function unavailable.')
    recv=C.WINFUNCTYPE(C.c_int,SOCKET,C.POINTER(WSAMSG),C.POINTER(DWORD),C.c_void_p,C.c_void_p)(callback.value)
    return recv,ws.WSAGetLastError


class WindowsReceiver:
    def __init__(self,scope):
        if sys.platform!='win32' or not hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
            raise OSError('Windows exclusive UDP support is not available.')
        self.scope=scope
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            self.sock.setsockopt(socket.IPPROTO_IP,IP_PKTINFO,1)
            self.recvmsg,self.get_error=_winsock_recvmsg(self.sock)
            self.sock.setblocking(False)
            # Limited broadcast can be delivered via wildcard only. Every
            # datagram still requires trustworthy kernel ingress metadata.
            self.sock.bind(('0.0.0.0',PORT))
            self.recheck=monotonic()+15
        except BaseException:
            self.sock.close()
            raise

    def receive(self,max_packet):
        if not isinstance(max_packet,int) or not 256<=max_packet<=8192:
            raise ValueError('Unexpected Tempest buffer limit.')
        if monotonic()>=self.recheck:
            try:
                latest=WindowsScope.from_owned_address(self.scope.interface,str(self.scope.address),str(self.scope.network))
            except ValueError as e:
                raise OSError('Approved Windows Tempest adapter changed.') from e
            if latest!=self.scope:raise OSError('Approved Windows Tempest adapter changed.')
            self.recheck=monotonic()+15
        if not select.select([self.sock],[],[],0.3)[0]:return None
        payload=C.create_string_buffer(max_packet+1); name=C.create_string_buffer(16)
        ancillary=C.create_string_buffer(64)
        buf=WSABUF(len(payload),C.addressof(payload))
        msg=WSAMSG(C.addressof(name),len(name),C.pointer(buf),1,
                   WSABUF(len(ancillary),C.addressof(ancillary)),0)
        received=DWORD()
        if self.recvmsg(self.sock.fileno(),C.byref(msg),C.byref(received),None,None)!=0:
            err=self.get_error()
            if err in (WSAEWOULDBLOCK,WSAEMSGSIZE):return None
            raise OSError('Windows Tempest UDP receive failed.')
        if (msg.dwFlags&(MSG_TRUNC|MSG_CTRUNC) or not 0<received.value<=max_packet or
                msg.namelen!=16 or not 0<msg.Control.len<=len(ancillary) or
                struct.unpack_from('=H',name.raw)[0]!=socket.AF_INET):
            return None
        source=str(IPv4Address(name.raw[4:8]))
        # UDP source port is not a WeatherFlow identity field. The common
        # decoder validates the station/hub/source IPv4 tuple separately.
        source_port=struct.unpack_from('!H',name.raw,2)[0]
        info=decode_control(ancillary.raw[:msg.Control.len])
        if not source_port or info is None or not self.scope.accept(source,*info):return None
        return payload.raw[:received.value],source

    def close(self):
        self.sock.close()
