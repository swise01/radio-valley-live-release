"""Experimental standalone WeatherFlow Tempest v171 receive-only adapter."""
from dataclasses import dataclass
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Network
import json
import math
import re
import socket
import struct
import sys
from threading import Event, Lock, Thread, Timer
from time import monotonic, time

PORT = 50222
MAX_PACKET = 4096
MAX_CANDIDATES = 12
MAX_AGE = 300
DISCOVERY_SECONDS = 100
SOURCE_LABEL = 'Local Tempest station'
_RFCS = tuple(IPv4Network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
_ST = re.compile(r'ST-[0-9]{8}')
_HB = re.compile(r'HB-[0-9]{8}')
# Rain at offset 12 is the preceding minute only, never a daily total.
# Pressure is the station reading, not sea-level (barometric) pressure.
_METRICS = {
    'weather_humidity': (8, 'Humidity', '%', 0, 100),
    'weather_wind': (2, 'Wind', 'm/s', 0, 120),
    'weather_gust': (3, 'Gust', 'm/s', 0, 150),
    'weather_direction': (4, 'Direction', '°', 0, 360),
    'weather_pressure': (6, 'Station pressure', 'mbar', 500, 1100),
    'weather_uv': (10, 'UV index', 'UV index', 0, 30),
    'weather_rain_last_minute': (12, 'Rain last minute', 'mm', 0, 50),
}


def _lan_ipv4(source):
    try:
        address = IPv4Address(source)
    except (ValueError, TypeError):
        return False
    return any(address in net and address not in (net.network_address, net.broadcast_address) for net in _RFCS)


def _number(value, lo, hi):
    if type(value) not in (int,float):
        return None
    # Bound before calling isfinite/float: hostile large integers must not overflow.
    return float(value) if lo <= value <= hi and math.isfinite(value) else None


def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError('duplicate packet field')
        result[key]=value
    return result


@dataclass(frozen=True)
class Station:
    sensor: str
    hub: str
    source: str

    def __post_init__(self):
        if not (isinstance(self.sensor,str) and _ST.fullmatch(self.sensor)
                and isinstance(self.hub,str) and _HB.fullmatch(self.hub)
                and isinstance(self.source,str) and _lan_ipv4(self.source)):
            raise ValueError('Invalid Tempest station pin')


@dataclass(frozen=True)
class Observation:
    station: Station
    epoch: int
    received: float
    temperature: float | None
    metrics: tuple

    def fresh(self, *, now, elapsed):
        return 0 <= now-self.epoch <= MAX_AGE and 0 <= elapsed-self.received <= MAX_AGE

    def readings(self):
        at=datetime.fromtimestamp(self.epoch,timezone.utc).isoformat()
        outside={'value':self.temperature,'unit':'°C','source':SOURCE_LABEL,'at':at} if self.temperature is not None else None
        metrics={key:{'label':label,'value':value,'unit':unit,'source':SOURCE_LABEL,'at':at}
                 for key,label,unit,value in self.metrics}
        return {'outside_reading':outside,'weather_readings':metrics}


def parse_packet(data, source, *, now, elapsed):
    """Decode a small plaintext v171 datagram into a fixed set of typed, bounded values."""
    if type(data) is not bytes or not 0 < len(data) <= MAX_PACKET or not _lan_ipv4(source):
        return None
    try:
        body=json.loads(data.decode('utf-8'),object_pairs_hook=_unique_object)
        if not isinstance(body,dict) or body.get('type')!='obs_st':
            return None
        station=Station(body.get('serial_number'),body.get('hub_sn'),source)
    except (ValueError,TypeError,OverflowError,RecursionError):
        return None
    rows=body.get('obs')
    if not isinstance(rows,list) or not 1 <= len(rows) <= 8:
        return None
    observations={}
    for row in rows:
        if not isinstance(row,list) or len(row)!=18:
            continue
        epoch=row[0]
        if type(epoch) is not int or epoch < 1577836800:
            continue
        if not 0 <= now-epoch <= MAX_AGE:
            continue
        temperature=_number(row[7],-90,65)
        metrics=[]
        for key,(ix,label,unit,lo,hi) in _METRICS.items():
            reading=_number(row[ix],lo,hi)
            if reading is not None:
                metrics.append((key,label,unit,reading))
        if temperature is None and not metrics:
            continue
        observed=Observation(station,epoch,elapsed,temperature,tuple(metrics))
        if epoch in observations and observations[epoch]!=observed:
            return None   # Conflicting values for the same stamp.
        observations[epoch]=observed
    return observations[max(observations)] if observations else None


# Linux uapi: kernel interface binding and destination/interface packet metadata.
# Use request-local sockets; no network requests are sent by these ioctls.
_LINUX_PKTINFO=8
_LINUX_BIND_DEVICE=25
_LINUX_IFADDR=0x8915
_LINUX_IFNETMASK=0x891B

@dataclass(frozen=True)
class LinuxScope:
    ancillary_bytes=12
    interface: str
    index: int
    address: IPv4Address
    network: IPv4Network

    @classmethod
    def from_owned_address(cls, interface, address):
        if (sys.platform!='linux' or not hasattr(socket.socket,'recvmsg')
                or not isinstance(interface,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,15}',interface)
                or not _lan_ipv4(address)):
            raise ValueError('Tempest requires an explicit Linux private LAN interface.')
        import fcntl
        index=socket.if_nametoindex(interface)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as descriptor:
            ifreq=struct.pack('256s',interface.encode('ascii'))
            actual=IPv4Address(fcntl.ioctl(descriptor.fileno(),_LINUX_IFADDR,ifreq)[20:24])
            netmask=IPv4Address(fcntl.ioctl(descriptor.fileno(),_LINUX_IFNETMASK,ifreq)[20:24])
        network=IPv4Network(f'{actual}/{netmask}',strict=False)
        if (str(actual)!=address or not 16 <= network.prefixlen <= 30
                or not any(network.subnet_of(block) for block in _RFCS)):
            raise ValueError('Tempest interface does not match the approved Admin LAN.')
        return cls(interface,index,actual,network)

    def configure(self, receiver):
        # If the OS denies a kernel interface-bound socket, don't broaden to another scope.
        receiver.setsockopt(socket.SOL_SOCKET,getattr(socket,'SO_BINDTODEVICE',_LINUX_BIND_DEVICE),self.interface.encode()+b'\0')
        receiver.setsockopt(socket.IPPROTO_IP,getattr(socket,'IP_PKTINFO',_LINUX_PKTINFO),1)

    def accept_source(self, source):
        try:
            address=IPv4Address(source)
        except (ValueError,TypeError):
            return False
        return address in self.network and address not in (self.address,self.network.network_address,self.network.broadcast_address)

    def packet_info_option(self):
        return getattr(socket,"IP_PKTINFO",_LINUX_PKTINFO)

    def accept_datagram(self, source, ancillary, flags):
        if flags & (socket.MSG_TRUNC|socket.MSG_CTRUNC) or not self.accept_source(source):
            return False
        records=[body for level,kind,body in ancillary if level==socket.IPPROTO_IP
                 and kind==self.packet_info_option()]
        if len(records)!=1 or len(records[0])!=12:
            return False
        interface,_local,destination=struct.unpack('=I4s4s',records[0])
        target=IPv4Address(destination)
        return interface==self.index and target in (
            self.address,self.network.broadcast_address,IPv4Address('255.255.255.255'))

# Apple XNU netinet/in.h: IP_BOUND_IF=25, IP_RECVPKTINFO=IP_PKTINFO=26.
_DARWIN_BOUND_IF=25
_DARWIN_PKTINFO=26


def darwin_owned_ipv4(interface):
    """Inspect assignments through Darwin getifaddrs; no network activity."""
    import ctypes as c
    class Entry(c.Structure):
        pass
    ptr=c.POINTER(Entry)
    Entry._fields_=[('next',ptr),('name',c.c_char_p),('flags',c.c_uint),('addr',c.c_void_p),
                    ('mask',c.c_void_p),('destination',c.c_void_p),('data',c.c_void_p)]
    lib=c.CDLL('/usr/lib/libSystem.B.dylib',use_errno=True)
    lib.getifaddrs.argtypes=[c.POINTER(ptr)]
    lib.getifaddrs.restype=c.c_int
    lib.freeifaddrs.argtypes=[ptr]
    lib.freeifaddrs.restype=None
    first=ptr()
    if lib.getifaddrs(c.byref(first))!=0:
        raise OSError('Could not verify interface assignments.')
    rows=[]
    try:
        entry=first
        while entry:
            row=entry.contents
            entry=row.next
            # Require UP, BROADCAST, RUNNING; exclude LOOPBACK and POINTOPOINT.
            if row.name!=interface.encode('ascii') or row.flags & 0x43!=0x43 or row.flags & 0x18:
                continue
            if not row.addr or not row.mask:
                continue
            alen,afam=c.string_at(row.addr,2)
            mlen,mfam=c.string_at(row.mask,2)
            if afam!=socket.AF_INET or alen<8 or mlen<5 or mfam not in (0,socket.AF_INET):
                continue
            rows.append((IPv4Address(c.string_at(row.addr,8)[4:8]),IPv4Address(c.string_at(row.mask,min(mlen,8))[4:].ljust(4,b"\x00"))))
    finally:
        lib.freeifaddrs(first)
    return rows


@dataclass(frozen=True)
class DarwinScope(LinuxScope):
    ancillary_bytes=64

    @classmethod
    def from_owned_address(cls, interface, address):
        if (sys.platform!='darwin' or not hasattr(socket.socket,'recvmsg')
                or not isinstance(interface,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,15}',interface)
                or not _lan_ipv4(address)):
            raise ValueError('Tempest requires an explicit macOS private LAN interface.')
        index=socket.if_nametoindex(interface)
        assigned=[(actual,mask) for actual,mask in darwin_owned_ipv4(interface) if str(actual)==address]
        if len(assigned)!=1:
            raise ValueError('Tempest address is not uniquely assigned to this active interface.')
        actual,mask=assigned[0]
        network=IPv4Network(f'{actual}/{mask}',strict=False)
        if (not 16<=network.prefixlen<=30 or actual in (network.network_address,network.broadcast_address)
                or not any(network.subnet_of(block) for block in _RFCS)):
            raise ValueError('Tempest interface does not match an approved private subnet.')
        return cls(interface,index,actual,network)

    def packet_info_option(self):
        return _DARWIN_PKTINFO

    def configure(self, receiver):
        try:
            if self!=type(self).from_owned_address(self.interface,str(self.address)):
                raise OSError('Tempest interface changed; listener not started.')
        except ValueError as error:
            raise OSError('Tempest interface changed; listener not started.') from error
        receiver.setsockopt(socket.IPPROTO_IP,_DARWIN_BOUND_IF,self.index)
        if receiver.getsockopt(socket.IPPROTO_IP,_DARWIN_BOUND_IF)!=self.index:
            raise OSError('Could not pin receiver to approved interface.')
        receiver.setsockopt(socket.IPPROTO_IP,self.packet_info_option(),1)


def native_tempest_scope(interface,address,network=None):
    if sys.platform=='win32':
        # Scoped native adapter is experimental; no Windows launcher enables it.
        if network is None:
            raise ValueError('Windows Tempest requires the explicitly approved LAN subnet.')
        from tempest_windows import WindowsScope
        return WindowsScope.from_owned_address(interface,address,str(network))
    cls={'linux':LinuxScope,'darwin':DarwinScope}.get(sys.platform)
    if cls is None:
        raise ValueError('Direct Tempest adapter not supported on this platform.')
    if cls is DarwinScope and network is None:
        raise ValueError('macOS Tempest requires the explicitly approved LAN subnet.')
    scope=cls.from_owned_address(interface,address)
    if network is not None and scope.network!=network:
        raise ValueError('Tempest interface subnet differs from approved Admin subnet.')
    return scope


class TempestListener:
    """Opt-in IPv4 UDP listener. Nothing received runs on the network until start()."""
    def __init__(self, station=None, scope=None):
        if station is not None and not isinstance(station,Station):
            raise TypeError('Use a validated Tempest station pin')
        self._pin = station
        self.scope = scope
        self._lock = Lock()
        self._candidates = {}
        self._selected = None
        self._stop = Event()
        self.failed = Event()
        self._socket = self._worker = None

    def _prune(self, now, elapsed):
        self._candidates={key:obs for key,obs in self._candidates.items() if obs.fresh(now=now,elapsed=elapsed)}

    def ingest(self, packet, source, *, now=None, elapsed=None):
        if self.scope is not None and not self.scope.accept_source(source):
            return False
        now=time() if now is None else now
        elapsed=monotonic() if elapsed is None else elapsed
        found=parse_packet(packet,source,now=now,elapsed=elapsed)
        if found is None:
            return False
        with self._lock:
            self._prune(now,elapsed)
            if self._pin is not None:
                if found.station!=self._pin or (self._selected and self._selected.epoch>=found.epoch):
                    return False
                self._selected=found
                return True
            previous=self._candidates.get(found.station)
            if previous and previous.epoch>=found.epoch:
                return False
            if previous is None and len(self._candidates)>=MAX_CANDIDATES:
                return False
            self._candidates[found.station]=found
            return True

    def candidates(self, *, now=None, elapsed=None):
        """Admin-only selection list. Never project station IDs or LAN IPs into the viewer."""
        now=time() if now is None else now
        elapsed=monotonic() if elapsed is None else elapsed
        with self._lock:
            self._prune(now,elapsed)
            return tuple(sorted(self._candidates,key=lambda s:(s.sensor,s.hub,s.source)))

    def pin(self, station, *, now=None, elapsed=None):
        """Choose an exact currently discovered triple; identical serials on other hosts remain distinct."""
        now=time() if now is None else now
        elapsed=monotonic() if elapsed is None else elapsed
        with self._lock:
            self._prune(now,elapsed)
            if not isinstance(station,Station) or station not in self._candidates:
                return False
            self._pin = station
            self._selected = self._candidates[station]
            self._candidates.clear()
            return True

    def readings(self, *, now=None, elapsed=None):
        now=time() if now is None else now
        elapsed=monotonic() if elapsed is None else elapsed
        with self._lock:
            if self._selected is not None and self._selected.fresh(now=now,elapsed=elapsed):
                return self._selected.readings()
        return {}

    def start(self):
        """Listen for unsolicited broadcast on 50222; never sets broadcast/send or shared port."""
        if self._worker is not None:
            return
        open_transport=getattr(self.scope,'open',None)
        listener=open_transport() if open_transport else socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try:
            if not open_transport:
                listener.settimeout(0.3)
                if self.scope is not None:
                    self.scope.configure(listener)
                listener.bind(('0.0.0.0',PORT))
        except BaseException:
            listener.close()
            raise
        self._socket=listener
        self._stop.clear()
        self.failed.clear()
        self._worker=Thread(target=self._receive,args=(listener,),name='rvl-tempest-passive',daemon=True)
        try:
            self._worker.start()
        except BaseException:
            self._worker=None
            self._socket=None
            listener.close()
            raise

    def _receive(self, listener):
        while not self._stop.is_set():
            try:
                # +1 rejects truncated packets rather than accepting a valid prefix.
                receive=getattr(listener,'receive',None)
                if receive:
                    frame=receive(MAX_PACKET)
                    if frame is None:
                        continue
                    packet,source=frame
                elif self.scope is None:
                    packet,(source,_port)=listener.recvfrom(MAX_PACKET+1)
                else:
                    packet,ancillary,flags,(source,_port)=listener.recvmsg(MAX_PACKET+1,socket.CMSG_SPACE(getattr(self.scope,'ancillary_bytes',12)))
                    if not self.scope.accept_datagram(source,ancillary,flags):
                        continue
            except socket.timeout:
                continue
            except OSError:
                if not self._stop.is_set():
                    with self._lock:
                        self._selected=None
                        self._candidates.clear()
                        self.failed.set()
                    listener.close()
                return
            if not self._stop.is_set():
                self.ingest(packet,source)

    def close(self):
        self._stop.set()
        if self._socket is not None:
            self._socket.close()
        if self._worker is not None:
            self._worker.join(timeout=1)
        self._worker=self._socket=None


def select_current(listener, nws, *, now=None, elapsed=None):
    """Select current observations only; the supplied NWS forecast/alerts/location are untouched."""
    now=time() if now is None else now
    elapsed=monotonic() if elapsed is None else elapsed
    local=listener.readings(now=now,elapsed=elapsed)
    with listener._lock:
        enabled=listener._pin is not None
    if not enabled:
        return {'status':'unselected','notice':'','temperature':None,'metrics':[]}
    if local and local.get('outside_reading') is not None:
        return {'status':'local','notice':'','temperature':local['outside_reading'],
                'metrics':list(local['weather_readings'].values())}
    observation=nws.get('observation')
    row=observation.get('value') if isinstance(observation,dict) and observation.get('status')=='live' else None
    if isinstance(row,dict):
        try:
            stamp=datetime.fromisoformat(row['at'])
            age=now-stamp.timestamp() if stamp.tzinfo else -1
        except (ValueError,TypeError,KeyError,OverflowError,OSError):
            age=-1
        if (0 <= age <= 5400 and row.get('unit') in ('°F','°C')
                and _number(row.get('value'),-150,180) is not None):
            return {'status':'nws_fallback','notice':'Local station unavailable · showing NWS readings',
                    'temperature':{k:row[k] for k in ('value','unit','at','source') if k in row},
                    'metrics':list((row.get('metrics') or {}).values())}
    if local:
        # Real fresh non-temperature readings remain available; never invent a temperature.
        return {'status':'local_partial','notice':'Local station temperature unavailable',
                'temperature':None,'metrics':list(local['weather_readings'].values())}
    return {'status':'unavailable','notice':'Current weather readings unavailable',
            'temperature':None,'metrics':[]}


class TempestControl:
    """Owner-only lifecycle. A saved station is not permission to open UDP."""
    def __init__(self, directory, scope, *, active=False,scope_id=None):
        from private_permissions import owner_private
        self.scope_id=scope_id
        self.path=directory/'tempest-station.json'
        self.scope=scope
        self.lock=Lock()
        self.listener=None
        self.station=None
        self.active=False
        self.error=False
        self._timer=None
        if not self.path.exists() and not self.path.is_symlink():
            return
        if not owner_private(self.path) or self.path.stat().st_size>512 or self.path.is_symlink():
            raise ValueError('Tempest settings are not private.')
        data=json.loads(self.path.read_text())
        if scope_id is not None:
            if not isinstance(data,dict) or data.pop('scope',None)!=scope_id:
                if active:raise ValueError('The station scope changed.')
                return
        if not isinstance(data,dict) or set(data)!={'sensor','hub','source'}:
            raise ValueError('Invalid Tempest settings.')
        station=Station(**data)
        if not scope.accept_source(station.source):
            raise ValueError('Saved Tempest is not on this interface.')
        self.station=station
        if active:
            self.active=True
            self._start(station)

    def _stop_discovery(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer=None

    def _close_listener(self):
        self._stop_discovery()
        if self.listener:
            self.listener.close()
            self.listener=None
        self.error=False

    def _start(self, station):
        listener=TempestListener(station,self.scope)
        try:
            listener.start()
        except OSError:
            self.error=True
        else:
            self.error=False
        self.listener=listener

    def _expire(self, listener):
        with self.lock:
            if not self.active and self.listener is listener:
                self._close_listener()

    def status(self, *, candidates=False):
        with self.lock:
            output={'status':'unavailable' if self.error or (self.listener and self.listener.failed.is_set()) else
                    'selected' if self.active else
                    'listening' if self.listener else 'off', 'active':self.active}
            if candidates:
                output['station']=vars(self.station) if self.station else None
                output['candidates']=[vars(s) for s in self.listener.candidates()] if self.listener and not self.active else []
            return output

    def listen(self):
        with self.lock:
            if self.listener is not None and not self.error and not self.listener.failed.is_set():
                return
            self._close_listener()
            self._start(self.station if self.active else None)
            if not self.active and not self.error:
                timeout=Timer(DISCOVERY_SECONDS,self._expire,(self.listener,))
                timeout.daemon=True
                self._timer=timeout
                timeout.start()

    def choose(self, candidate):
        from lan_setup import atomic_private
        if not isinstance(candidate,dict) or set(candidate)!={'sensor','hub','source'}:
            raise ValueError('Choose a currently heard Tempest station.')
        station=Station(**candidate)
        with self.lock:
            if (self.error or self.listener is None or self.listener.failed.is_set()
                    or self.active or station not in self.listener.candidates()):
                raise ValueError('Choose a currently heard Tempest station.')
            if not self.listener.pin(station):
                raise ValueError('Wait for a fresh station broadcast.')
            try:
                saved=dict(vars(station))
                if self.scope_id:saved['scope']=self.scope_id
                atomic_private(self.path,json.dumps(saved).encode())
            except OSError:
                self._close_listener()
                raise
            self.station=station
            self.active=True
            self._stop_discovery()

    def deactivate(self):
        with self.lock:
            self.active=False
            self._close_listener()

    def disconnect(self):
        # Keep a dormant private pin; starting fresh discovery still requires a click.
        self.deactivate()

    def view(self, nws):
        with self.lock:
            if self.active and self.listener and self.station is not None:
                return select_current(self.listener,nws)
        return None

    def close(self):
        self.deactivate()
