"""One scoped, read-only Home Assistant event subscription for mapped power values.

The browser receives no HA IDs, raw events, URLs, attributes, or credentials.
Only the existing viewer projection may render validated mapped readings.
"""
import hashlib
import ipaddress
import json
import math
import secrets
import socket
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from threading import Condition, Thread
from time import monotonic, time
from urllib.parse import urlsplit, urlunsplit

from settings import METRICS, ha_origin, private_ha_address
from cards import ENTITY_ID

WHEEL='websocket_client-1.9.0-py3-none-any.whl'
WHEEL_SHA256='af248a825037ef591efbf6ed20cc5faa03d3b47b9e5a2230a529eeee1c1fc3ef'
LEASE=20.0
CONTACT_LIMIT=25.0
MAX_FRAME=512*1024

def configured_fields(settings):
    """Only explicitly enabled, numeric instantaneous power/current mappings."""
    if not settings['useHomeAssistant'] or not settings['flags']['allowPrivate'] or settings['flags']['guestMode']:
        return {}
    enabled={r['id'] for r in settings['scenes'] if r['enabled']}
    if 'power' not in enabled:return {}
    fields={k:settings['mapping'][k] for k in ('demand','current')
            if isinstance(settings['mapping'][k],str) and settings['mapping'][k].startswith('sensor.')
            and ENTITY_ID.fullmatch(settings['mapping'][k])}
    for r in settings['customCards']:
        if r['enabled'] and r['scene']=='power' and r['mode']=='number' and r.get('powerCircuit') and r['entity'].startswith('sensor.'):
            fields['card:'+r['id']]=r['entity']
    return fields

def timestamp(value):
    try:
        stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
        return stamp.timestamp() if stamp.tzinfo else None
    except (ValueError,TypeError,AttributeError,OverflowError):return None

def limited_row(entity,row):
    if not isinstance(row,dict) or row.get('entity_id')!=entity:return None
    attrs=row.get('attributes')
    attrs=attrs if isinstance(attrs,dict) else {}
    state=row.get('state')
    if not isinstance(state,str) or len(state)>64:return None
    return {'entity_id':entity,'state':state,
            'attributes':{k:attrs[k] for k in ('unit_of_measurement','device_class','restored') if k in attrs and isinstance(attrs[k],(str,bool))},
            'last_reported':row.get('last_reported'),'last_updated':row.get('last_updated')}

def websocket_module():
    """Load the exact bundled pure-Python wheel; absence leaves REST unchanged."""
    wheel=Path(__file__).resolve().parent/'vendor'/WHEEL
    if not wheel.is_file() or wheel.is_symlink() or wheel.stat().st_size>200000:
        return None
    if hashlib.sha256(wheel.read_bytes()).hexdigest()!=WHEEL_SHA256:return None
    # Keep the local wheel ahead of arbitrary system installations; it contains
    # its own Apache-2.0 license, RECORD and package metadata.
    if str(wheel) not in sys.path:sys.path.insert(0,str(wheel))
    import websocket
    if not str(getattr(websocket,'__file__','')).replace(chr(92),'/').startswith(str(wheel).replace(chr(92),'/')+'/'):return None
    return websocket

def connect_socket(url, supervisor=False):
    """No proxy, redirect, or DNS re-resolution for private-LAN HTTP.

    HTTPS uses the configured hostname for SNI and verification; Supervisor is
    the existing fixed, internal core-proxy endpoint, never a user-supplied URL.
    """
    parts=urlsplit(url)
    if supervisor:
        if url!='ws://supervisor/core/websocket':raise ValueError('Unsupported supervisor event route')
    elif ha_origin(urlunsplit(('https' if parts.scheme=='wss' else 'http',parts.netloc,'','','')))!=urlunsplit(('https' if parts.scheme=='wss' else 'http',parts.netloc,'','','')) or parts.path!='/api/websocket' or parts.query or parts.fragment or parts.scheme not in ('ws','wss'):
        raise ValueError('Unsupported Home Assistant event route')
    port=parts.port or (443 if parts.scheme=='wss' else 80)
    if supervisor or parts.scheme=='wss':
        target=parts.hostname
    else:
        try:answers=(str(ipaddress.ip_address(parts.hostname)),)
        except ValueError:
            answers=tuple(dict.fromkeys(a[4][0] for a in socket.getaddrinfo(parts.hostname,port,type=socket.SOCK_STREAM)))
        if not answers or any(not private_ha_address(a) for a in answers):raise ValueError('Unencrypted Home Assistant LAN required')
        target=answers[0]
    stream=socket.create_connection((target,port),timeout=4)
    try:
        if parts.scheme=='wss':
            stream=ssl.create_default_context().wrap_socket(stream,server_hostname=parts.hostname)
        return stream
    except BaseException:
        stream.close();raise

def open_websocket(url, supervisor=False):
    module=websocket_module()
    if module is None:raise RuntimeError('Event transport unavailable')
    stream=connect_socket(url,supervisor)
    try:
        # Preconnected socket prevents websocket-client from resolving or
        # proxying the connection. Reject redirects; never send auth before
        # this verified handshake and auth_required.
        conn=module.create_connection(url,socket=stream,timeout=4,suppress_origin=True,
                                      redirect_limit=0,enable_multithread=True)
        if conn.getstatus()!=101:
            conn.shutdown()
            raise ValueError('Event transport did not upgrade')
        return conn
    except BaseException:
        stream.close();raise

class FastFeed:
    def __init__(self,factory=open_websocket):
        self.condition=Condition()
        self.factory=factory
        self.desired=None
        self.generation=0
        self.boot=secrets.token_hex(16)
        self.sequence=0
        self.rows={}
        self.connected=False
        self.contact=0.0
        self.lease=0.0
        self.thread=None
        self.connection=None
        self.closed=False

    def _clear(self):
        self.rows.clear();self.connected=False;self.contact=0
        self.sequence+=1;self.condition.notify_all()

    def reset(self):
        with self.condition:
            self.desired=None;self.generation+=1;self._clear()
            conn=self.connection
        if conn:
            try:conn.abort()
            except Exception:pass

    def close(self):
        with self.condition:self.closed=True
        self.reset()

    def invalidate(self, revision, sharing):
        with self.condition:invalid=self.desired is not None and (not sharing or self.desired[0]!=revision)
        if invalid:self.reset()

    def configure(self, revision, source_revision, settings, token, *, supervisor=False):
        fields=configured_fields(settings)
        if not fields or not token:return
        origin=settings['ha_url']
        if supervisor:
            url='ws://supervisor/core/websocket'
        else:
            try:
                if ha_origin(origin)!=origin:return
                p=urlsplit(origin)
                url=urlunsplit(('wss' if p.scheme=='https' else 'ws',p.netloc,'/api/websocket','',''))
            except (TypeError,ValueError):return
        desired=(revision,source_revision,url,token,supervisor,fields)
        conn=None
        with self.condition:
            if self.closed:return
            self.lease=monotonic()+LEASE
            if self.desired!=desired:
                self.desired=desired;self.generation+=1;self._clear();conn=self.connection
            if self.thread is None or not self.thread.is_alive():
                self.thread=Thread(target=self._run,name='rvl-fast-power',daemon=True);self.thread.start()
            self.condition.notify_all()
        if conn:
            try:conn.abort()
            except Exception:pass

    def _active(self,generation):
        return not self.closed and self.desired is not None and self.generation==generation and monotonic()<self.lease

    def event(self,generation,message):
        if not isinstance(message,dict):return
        with self.condition:
            if not self.connected or not self._active(generation):return
            self.contact=monotonic()
            if message.get('type')!='event' or message.get('id')!=1:return
            event=message.get('event');data=event.get('data') if isinstance(event,dict) else None
            if not isinstance(data,dict) or event.get('event_type')!='state_changed':return
            entity=data.get('entity_id')
            if entity not in self.desired[5].values():return
            row=limited_row(entity,data.get('new_state'))
            stamp=timestamp(row.get('last_reported') or row.get('last_updated')) if row else None
            event_at=timestamp(event.get('time_fired'))
            order=stamp if stamp is not None else event_at
            if order is None or order>time()+3 or time()-order>900:return
            old=self.rows.get(entity)
            if old and order<old[0]:return
            if old==(order,row):return
            self.rows[entity]=(order,row);self.sequence+=1;self.condition.notify_all()

    def current(self,revision,source_revision):
        with self.condition:
            if (not self.connected or self.desired is None or self.desired[:2]!=(revision,source_revision)
                    or not self._active(self.generation) or monotonic()-self.contact>CONTACT_LIMIT):return None
            # Copy only sanitized, mapped rows under the same authorization/config revision.
            return dict(self.desired[5]),dict(self.rows),{'boot':self.boot,'sequence':self.sequence}

    def cursor(self,revision):
        with self.condition:
            if (not self.connected or self.desired is None or self.desired[0]!=revision or
                    not self._active(self.generation) or monotonic()-self.contact>CONTACT_LIMIT):return None
            return {'boot':self.boot,'sequence':self.sequence}

    def wait(self,revision,boot,sequence,timeout=4.0):
        with self.condition:
            self.condition.wait_for(lambda:not self.connected or self.desired is None or self.desired[0]!=revision
                                    or self.boot!=boot or self.sequence!=sequence or not self._active(self.generation),timeout=min(4,max(0,timeout)))
        return self.cursor(revision)

    def _run(self):
        delay=1
        while True:
            with self.condition:
                self.condition.wait_for(lambda:self.closed or (self.desired is not None and monotonic()<self.lease))
                if self.closed:return
                generation=self.generation
                _,_,url,token,supervisor,_=self.desired
            conn=None;started=None
            try:
                conn=self.factory(url,supervisor)
                def recv():
                    data=conn.recv()
                    if not isinstance(data,str) or len(data.encode('utf-8'))>MAX_FRAME:raise ValueError('Invalid event frame')
                    value=json.loads(data)
                    if not isinstance(value,dict):raise ValueError('Invalid event message')
                    return value
                def send(value):conn.send(json.dumps(value,separators=(',',':')))
                with self.condition:
                    if not self._active(generation):continue
                    self.connection=conn
                if recv().get('type')!='auth_required':raise ValueError('Unexpected event handshake')
                with self.condition:
                    if not self._active(generation):continue
                send({'type':'auth','access_token':token})
                if recv().get('type')!='auth_ok':raise ValueError('Event auth failed')
                send({'id':1,'type':'subscribe_events','event_type':'state_changed'})
                ack=recv()
                if ack.get('id')!=1 or ack.get('success') is not True:raise ValueError('Event subscribe failed')
                with self.condition:
                    if not self._active(generation):continue
                    self.connected=True;self.contact=monotonic();self.rows.clear();self.sequence+=1;self.condition.notify_all()
                started=monotonic();last_ping=started;ping=1
                while True:
                    with self.condition:
                        if not self._active(generation):break
                        last_contact=self.contact
                    if monotonic()-last_contact>CONTACT_LIMIT:raise TimeoutError('Event heartbeat lost')
                    if monotonic()-last_ping>10:
                        ping+=1;send({'id':ping,'type':'ping'});last_ping=monotonic()
                    try:self.event(generation,recv())
                    except Exception as e:
                        if type(e).__name__ not in ('WebSocketTimeoutException','TimeoutError'):raise
            except Exception:
                # No token, URL, entity, payload or exception detail in logs.
                pass
            finally:
                with self.condition:
                    if self.generation==generation:self._clear()
                    if self.connection is conn:self.connection=None
                if conn:
                    try:conn.close(timeout=0.2)
                    except Exception:pass
            if started is not None and monotonic()-started>=30:delay=1
            with self.condition:
                self.condition.wait_for(lambda:not self._active(generation),timeout=delay)
            delay=min(60,delay*2)


def overlay(document, data, snapshot):
    """Keep normal snapshot authority; overlay newer validated mapped events only."""
    from sources import metrics
    from cards import render_card
    fields,rows,cursor=snapshot
    settings=document['settings'];token=document['secrets']['ha_token']
    result=dict(data);stamps=dict(data.get('_instant_at',{}));cards=dict(data.get('custom_cards',{}))
    custom={row['id']:row for row in settings['customCards']}
    for key,entity in fields.items():
        if entity not in rows:continue
        order,row=rows[entity]
        if order<stamps.get(key,0):continue
        if key.startswith('card:'):
            cid=key[5:];card=custom.get(cid)
            if card is None:continue
            attrs=row.get('attributes',{}) if row else {}
            valid=(row is not None and not attrs.get('restored') and attrs.get('unit_of_measurement') in ('W','kW')
                   and attrs.get('device_class') in (None,'power'))
            cards[cid]=render_card(card,row if valid else None)
        else:
            label=METRICS[key][1]
            for scene in ('power','now'):
                if scene in result:
                    result[scene]=[item for item in result[scene] if not isinstance(item,(list,tuple)) or not item or item[0]!=label]
            if key=='demand':result.pop('_demand_time',None)
            newer=metrics(settings,token,event_rows={entity:row},selected={key})
            for scene in ('power','now'):
                if scene in newer:result[scene]=result.get(scene,[])+newer[scene]
            if '_demand_time' in newer:result['_demand_time']=newer['_demand_time']
        stamps[key]=order
    result['custom_cards']=cards;result['_instant_at']=stamps
    return result,cursor
