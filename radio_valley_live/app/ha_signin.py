"""Opt-in standalone Home Assistant authorization with fixed loopback PKCE."""
from base64 import urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import os
import re
from secrets import token_urlsafe
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from settings import url
from sources import NoRedirect

HOST = '127.0.0.1:8781'
CLIENT = 'http://' + HOST + '/'
CALLBACK = '/auth/home-assistant/callback'
SESSION = 'rvl_ha_signin'
LIFETIME = 300
FIELD = re.compile(r'[A-Za-z0-9._~+/=-]{1,4096}')
NONCE = re.compile(r'[A-Za-z0-9_-]{43}')


@dataclass
class Pending:
    state: str
    origin: str
    revision: int
    verifier: str
    end: float


def post(origin, path, **fields):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(origin+path, data=urlencode(fields).encode(), headers={
        'Accept': 'application/json', 'Content-Type': 'application/x-www-form-urlencoded',
    }), timeout=4) as response:
        if response.status != 200:
            raise ValueError('Unexpected authorization response')
        if path == '/auth/revoke':
            return None
        data = response.read(16_385)
    if len(data)>16_384:
        raise ValueError('Authorization response too large')
    return json.loads(data)


class SignIn:
    def __init__(self, store):
        self.store = store
        self.file = store.directory/'ha-sign-in.json'
        self.lock = Lock()
        self.pending = {}
        self.connection = None
        self.access = ''
        self.expires = self.retry_after = 0
        self.generation = 0
        if self.file.exists() or self.file.is_symlink():
            if (self.file.is_symlink() or not self.file.is_file() or
                    self.file.stat().st_mode & 0o077 or self.file.stat().st_size>8192):
                raise ValueError('The authorization file must be owner-only')
            with self.file.open(encoding='utf-8') as stream:
                saved = json.load(stream)
            if saved:
                origin, token = saved['origin'], saved['refresh_token']
                if not origin or url(origin,origin=True)!=origin or not FIELD.fullmatch(token):
                    raise ValueError('Invalid saved authorization')
                self.connection = (origin, token)

    def save(self, pair):
        data = {'origin':pair[0], 'refresh_token':pair[1]} if pair else None
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.file.parent, delete=False) as stream:
            try:
                json.dump(data,stream)
                stream.flush()
                os.fsync(stream.fileno())
                os.replace(stream.name,self.file)
            finally:
                if os.path.exists(stream.name):
                    os.unlink(stream.name)
        self.connection = pair
        self.generation += 1

    def begin(self, origin):
        with self.lock:
            document = self.store.snapshot()
            settings = document['settings']
            if not origin or not settings['useHomeAssistant'] or origin!=settings['ha_url']:
                raise ValueError('Save and confirm the Home Assistant HTTPS origin first.')
            if self.connection:
                raise ValueError('Disconnect the existing sign-in first.')
            now = monotonic()
            self.pending = {key:item for key,item in self.pending.items() if item.end>now}
            if len(self.pending)>=16:
                self.pending.pop(next(iter(self.pending)))
            cookie, state, verifier = token_urlsafe(32), token_urlsafe(32), token_urlsafe(48)
            self.pending[cookie] = Pending(state,origin,document['revision'],verifier,now+LIFETIME)
        challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip('=')
        return cookie, origin+'/auth/authorize?'+urlencode({
            'client_id':CLIENT, 'redirect_uri':CLIENT.rstrip('/')+CALLBACK, 'state':state,
            'response_type':'code','code_challenge':challenge,'code_challenge_method':'S256',
        })

    def finish(self, cookie, state, code):
        if not NONCE.fullmatch(cookie) or not NONCE.fullmatch(state) or not FIELD.fullmatch(code):
            return False
        with self.lock:
            pending = self.pending.get(cookie)
            if not pending or not compare_digest(pending.state,state):
                return False
            self.pending.pop(cookie)
            current = self.store.snapshot()
            if (pending.end<=monotonic() or self.connection or current['revision']!=pending.revision or
                    current['settings']['ha_url']!=pending.origin or not current['settings']['useHomeAssistant']):
                return False
            try:
                result = post(pending.origin,'/auth/token',grant_type='authorization_code',
                              code=code,client_id=CLIENT,code_verifier=pending.verifier)
                access, expires = self.access_result(result)
                refresh = result.get('refresh_token','')
                if not isinstance(refresh,str) or not FIELD.fullmatch(refresh):
                    return False
                if self.store.snapshot()['revision']!=pending.revision:
                    post(pending.origin,'/auth/revoke',token=refresh)
                    return False
                self.save((pending.origin,refresh))
                self.access, self.expires, self.retry_after = access, expires, 0
                self.pending.clear()
                return True
            except (OSError,ValueError,TypeError):
                return False

    @staticmethod
    def access_result(result):
        if not isinstance(result,dict):
            raise ValueError('Unexpected authorization result')
        token, expires = result.get('access_token'), result.get('expires_in')
        if (not isinstance(token,str) or not FIELD.fullmatch(token) or type(expires) is not int or
                not 10<=expires<=86400 or str(result.get('token_type')).lower()!='bearer'):
            raise ValueError('Unexpected authorization result')
        return token, monotonic()+expires

    def status(self, origin):
        with self.lock:
            if not self.connection:
                return 'disconnected'
            return 'connected' if self.connection[0]==origin else 'origin-changed'

    def token(self, settings):
        with self.lock:
            if not settings['useHomeAssistant'] or not self.connection or self.connection[0]!=settings['ha_url']:
                return '', self.generation
            now = monotonic()
            if self.access and self.expires>now+10:
                return self.access, self.generation
            if self.retry_after>now:
                return '', self.generation
            origin, refresh = self.connection
            try:
                result = post(origin,'/auth/token',grant_type='refresh_token',refresh_token=refresh,client_id=CLIENT)
                access, expires = self.access_result(result)
                replacement = result.get('refresh_token',refresh)
                if not isinstance(replacement,str) or not FIELD.fullmatch(replacement):
                    raise ValueError('Invalid replacement authorization')
                if replacement!=refresh:
                    self.save((origin,replacement))
                self.access,self.expires,self.retry_after=access,expires,0
            except HTTPError as error:
                if error.code in (400,401,403):
                    try:
                        detail=json.loads(error.read(4096))
                        if not isinstance(detail,dict):
                            detail={}
                    except (ValueError,OSError):
                        detail={}
                    if error.code in (401,403) or detail.get('error') in ('invalid_grant','invalid_request'):
                        self.save(None)
                self.retry_after=now+30
                return '', self.generation
            except (OSError,ValueError,TypeError):
                self.retry_after=now+30
                return '', self.generation
            return self.access, self.generation

    def disconnect(self):
        with self.lock:
            self.pending.clear()
            if not self.connection:
                return True
            origin, refresh = self.connection
            self.save(None)
            self.access,self.expires,self.retry_after='',0,0
            try:
                post(origin,'/auth/revoke',token=refresh)
                return True
            except (OSError,ValueError):
                return False
