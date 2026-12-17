"""Optional authenticated HA still-image read; never uses picture URLs or query tokens."""
from dataclasses import dataclass, field
import re
import socket
import struct
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import zlib
from roborock_scene import templates
from sources import upstream as ha_upstream

PNG=b'\x89PNG\r\n\x1a\n'
MAX_BYTES=4*1024*1024
MAX_PIXELS=9_000_000
IMAGE_ID=re.compile(r'image\.[a-z0-9_]{1,100}\Z')
VACUUM_ID=re.compile(r'vacuum\.[a-z0-9_]{1,100}\Z')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

@dataclass(frozen=True)
class Selection:
    origin:str
    vacuum:str
    image:str
    token:str=field(repr=False,compare=False)
    revision:object

def selected(document, validate_origin):
    settings=document['settings']; secrets=document['secrets']
    flags=settings['flags']; mapping=settings['mapping']
    origin=settings['ha_url']; token=secrets['ha_token']
    vacuum=mapping.get('robot_vacuum',''); image=mapping.get('robot_map','')
    if (not flags['allowPrivate'] or flags['guestMode'] or not settings['useHomeAssistant']
            or not any(row['id']=='roborock' and row['enabled'] for row in settings['scenes'])
            or not isinstance(token,str) or not token or not origin
            or not VACUUM_ID.fullmatch(vacuum) or not IMAGE_ID.fullmatch(image)):
        return None
    try:
        if validate_origin(origin,origin=True)!=origin:return None
    except (TypeError,ValueError):
        return None
    return Selection(origin,vacuum,image,token,document['revision'])

def _upstream(url, token, data=None):
    if url.startswith('http://'):return ha_upstream(url,token,data)
    headers={'Accept-Encoding':'identity','Authorization':'Bearer '+token}
    if data is not None:headers['Content-Type']='application/json'
    return build_opener(ProxyHandler({}),NoRedirect()).open(Request(url,data=data,headers=headers),timeout=3)

def _png_chunks(body):
    if not body.startswith(PNG) or len(body)>MAX_BYTES:raise ValueError
    i=len(PNG)
    while i+12<=len(body):
        size,kind=struct.unpack_from('>I4s',body,i)
        end=i+12+size
        if end>len(body) or not re.fullmatch(rb'[A-Za-z]{4}',kind):raise ValueError
        payload=body[i+8:end-4]
        if zlib.crc32(kind+payload)!=struct.unpack_from('>I',body,end-4)[0]:raise ValueError
        yield kind,payload,body[i:end]
        i=end
        if kind==b'IEND':
            if i!=len(body):raise ValueError
            return
    raise ValueError

def strip_png(body):
    """Keep only validated raster chunks; discard text, EXIF, ICC and other metadata."""
    bits=bytearray(PNG); compressed=[]; palette=0; transparency=False
    phase='start'; expected=stride=bpp=color=None
    for n,(kind,payload,record) in enumerate(_png_chunks(body)):
        if n>120:raise ValueError
        if kind==b'IHDR':
            if phase!='start' or len(payload)!=13:raise ValueError
            width,height,depth,color,comp,filt,interlace=struct.unpack('>IIBBBBB',payload)
            if (not 1<=width<=4096 or not 1<=height<=4096 or width*height>MAX_PIXELS
                    or depth!=8 or color not in (0,2,3,4,6) or comp or filt or interlace):raise ValueError
            bpp={0:1,2:3,3:1,4:2,6:4}[color];stride=width*bpp+1;expected=stride*height
            phase='before';bits+=record
        elif phase=='start':raise ValueError
        elif kind==b'PLTE':
            if phase!='before' or palette or color not in (2,3,6) or not 3<=len(payload)<=768 or len(payload)%3:raise ValueError
            palette=len(payload)//3;bits+=record
        elif kind==b'tRNS':
            if (phase!='before' or transparency or not ((color==0 and len(payload)==2) or
                    (color==2 and len(payload)==6) or (color==3 and palette and 1<=len(payload)<=palette))):raise ValueError
            transparency=True;bits+=record
        elif kind==b'IDAT':
            if phase not in ('before','data') or (color==3 and not palette):raise ValueError
            compressed.append(payload);phase='data';bits+=record
        elif kind==b'IEND':
            if phase not in ('data','after') or payload:raise ValueError
            bits+=record;phase='end'
        elif kind in (b'acTL',b'fcTL',b'fdAT') or not kind[0]&0x20:
            raise ValueError
        elif phase=='data':
            phase='after'
    if phase!='end':raise ValueError
    decoder=zlib.decompressobj()
    try: pixels=decoder.decompress(b''.join(compressed),expected+1)
    except zlib.error as e:raise ValueError from e
    if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(pixels)!=expected
            or any(val>4 for val in pixels[::stride])):raise ValueError
    return bytes(bits)

def fetch(pick,transport=None):
    transport=transport or _upstream
    ready=templates({'useHomeAssistant':True,'ha_url':pick.origin},pick.token,transport)
    rows=[row for row in ready.get('devices',[]) if row.get('matches',{}).get('robot_vacuum',{}).get('entity')==pick.vacuum]
    if len(rows)!=1 or not any(row['entity']==pick.image for row in rows[0].get('maps',[])):
        return None
    # Only an authenticated request at the approved origin. Neither state attrs
    # nor the browser can supply query strings, redirects, a path or host.
    try:
        with transport(pick.origin+'/api/image_proxy/'+pick.image,pick.token) as response:
            h=response.headers
            if (response.status!=200 or h.get_content_type() not in ('image/png','image/jpeg')
                    or h.get('Content-Encoding','identity').lower()!='identity'):return None
            lengths=h.get_all('Content-Length',[])
            if len(lengths)>1:return None
            count=lengths[0] if lengths else None
            if count is not None and (not count.isascii() or not count.isdecimal() or int(count)>MAX_BYTES):return None
            body=response.read(MAX_BYTES+1)
            if count is not None and int(count)!=len(body):return None
        return strip_png(body)
    except HTTPError as error:
        error.close()
        return None
    except (OSError,TypeError,ValueError,HTTPException):
        return None

class RobotMapCache:
    """One bounded refresh per target every 35 seconds; settings changes discard old pixels."""
    def __init__(self):
        self.lock=Lock();self.key=None;self.value=None;self.after=0
        self.gen=0;self.fetching=False;self.clients=set()

    def clear(self):
        with self.lock:
            self.gen+=1;self.key=None;self.value=None;self.after=0
            for conn in tuple(self.clients):
                try:conn.shutdown(socket.SHUT_RDWR)
                except OSError:pass

    def get(self,pick):
        now=monotonic()
        with self.lock:
            if self.key!=pick:
                self.gen+=1;self.key=pick;self.value=None;self.after=0
            if self.fetching:return None
            if now<self.after:return self.value
            self.fetching=True;generation=self.gen
            self.after=now+35;self.value=None
        value=None
        try:value=fetch(pick)
        finally:
            with self.lock:
                self.fetching=False
                if self.gen==generation:self.value=value
                else:value=None
        return value

    def register(self,conn,pick):
        with self.lock:
            if self.key!=pick or self.value is None:return False
            self.clients.add(conn)
            return True

    def release(self,conn):
        with self.lock:self.clients.discard(conn)
