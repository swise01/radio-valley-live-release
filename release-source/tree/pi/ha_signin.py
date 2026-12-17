"""Opt-in standalone Home Assistant authorization with fixed loopback PKCE."""
from base64 import urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPException
from hmac import compare_digest
import json
import re
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from lan_setup import atomic_private
from private_permissions import owner_private
from settings import url
from sources import NoRedirect, exchange_failure

HOST = '127.0.0.1:8781'
CLIENT = 'http://' + HOST + '/'
CALLBACK = '/auth/home-assistant/callback'
SESSION = 'rvl_ha_signin'
LIFETIME = 300
MESSAGES = {
  "connected":"Authorization saved. Return to setup to verify API access and find devices.",
  "missing":"No matching sign-in is pending. This tab may already have finished. Check the original setup tab before retrying.",
  "expired":"The five-minute approval window expired. Start again from the original setup tab.",
  "cookie":"The browser did not return the local sign-in cookie. Allow cookies and retry in the same browser profile.",
  "state-missing":"The browser did not return the sign-in state. Start again and allow Home Assistant to return directly to local Admin.",
  "state-mismatch":"This return did not match the pending request. Use the original approval tab.",
  "approval":"No usable approval was returned. Check whether you approved access in Home Assistant.",
  "changed":"The connection or settings changed in another tab. Check the saved settings before continuing.",
  "rejected":"Home Assistant rejected the authorization exchange. Check app access and approve a fresh request.",
  "service":"The Home Assistant authorization service did not complete the exchange. Check the HTTPS address and service availability.",
  "tls":"The app could not verify the Home Assistant HTTPS connection. Check the server certificate chain, hostname and system clock.",
  "connection":"This computer could not reach Home Assistant to complete sign-in. Check the HTTPS address and connection.",
  "response":"Home Assistant returned an unexpected authorization response. Check the address and Home Assistant version.",
  "save":"The app could not save the connection. Check free space and private app data folder permissions.",
  "settings":"The connection could not be added to local settings. Check the app data folder and saved configuration.",
  "readback":"The app could not verify the saved connection. Check private app data permissions before retrying."
}
# Fixed diagnostic classes only; never print URLs, browser fields or exceptions.
_MESSAGES = {
    'connection-dns': 'The app could not resolve the Home Assistant host.',
    'connection-unreachable': 'The operating system reported the route to Home Assistant was unreachable.',
    'connection-refused': 'Home Assistant refused the TCP connection.',
    'connection-denied': 'The operating system refused network access for this process.',
    'connection-timeout': 'The Home Assistant connection or response timed out.',
    'connection-closed': 'The Home Assistant server or proxy closed the connection.',
    'connection-http': 'The Home Assistant server or proxy returned an invalid HTTP response.',
}
for _key, _text in _MESSAGES.items():
    MESSAGES[_key]=_text
MESSAGES.update({
    'redirect':'The server redirected the token request. Enter the final HTTPS origin and check proxy routing for Home Assistant authentication.',
    'proxy':'The proxy did not reach Home Assistant. Check the proxy upstream and HTTPS origin.',
    'endpoint':'The token route was not found. Check that this address serves Home Assistant at its root.',
    'limited':'The server requested a delay. Wait before trying again.',
})

FIELD = re.compile(r'[A-Za-z0-9._~+/=-]{1,4096}')
NONCE = re.compile(r'[A-Za-z0-9_-]{43}')


@dataclass
class Pending:
    state: str
    origin: str
    revision: int
    verifier: str
    end: float


def http_stage(status):
    if 300<=status<400:return 'redirect'
    if status in (502,503,504):return 'proxy'
    if status==404:return 'endpoint'
    if status==429:return 'limited'
    return 'rejected' if 400<=status<500 else 'service'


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
        self.outcomes = {}
        self.connection = None
        self.access = ''
        self.expires = self.retry_after = 0
        self.generation = 0
        self.refresh_stage = ''
        if self.file.exists() or self.file.is_symlink():
            if (self.file.is_symlink() or not self.file.is_file() or
                    not owner_private(self.file) or self.file.stat().st_size>8192):
                raise ValueError('The authorization file must be owner-only')
            with self.file.open(encoding='utf-8') as stream:
                saved = json.load(stream)
            if saved:
                origin, token = saved['origin'], saved['refresh_token']
                if not isinstance(origin,str) or not isinstance(token,str) or not origin or url(origin,origin=True)!=origin or not FIELD.fullmatch(token):
                    raise ValueError('Invalid saved authorization')
                self.connection = (origin, token)

    def save(self, pair):
        data = {'origin':pair[0], 'refresh_token':pair[1]} if pair else None
        if not owner_private(self.file.parent) or self.file.is_symlink():
            raise ValueError('Home Assistant authorization storage is not private.')
        atomic_private(self.file, json.dumps(data).encode('utf-8'))
        self.connection = pair
        self.generation += 1

    def begin(self, origin, revision=None):
        with self.lock:
            document = self.store.snapshot()
            settings = document['settings']
            if not isinstance(origin,str) or not origin or url(origin,origin=True)!=origin:
                raise ValueError('Enter a Home Assistant HTTPS origin without a path or credentials.')
            if revision is None:
                if not settings['useHomeAssistant'] or origin!=settings['ha_url']:
                    raise ValueError('Save and confirm the Home Assistant HTTPS origin first.')
            elif type(revision) is not int or revision!=document['revision']:
                raise ValueError('Settings changed. Reload Admin and try signing in again.')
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

    @staticmethod
    def attempt(state):
        return sha256(state.encode()).hexdigest()[:32]

    def progress(self, attempt):
        with self.lock:
            if not isinstance(attempt,str) or not re.fullmatch('[0-9a-f]{32}',attempt):
                return 'missing'
            for pending in self.pending.values():
                if self.attempt(pending.state)==attempt:
                    return 'pending' if pending.end>monotonic() else 'expired'
            end,stage=self.outcomes.get(attempt,(0,'missing'))
            return stage if end>monotonic() else 'missing'

    def finish(self, cookie, state, code):
        return self.complete(cookie,state,code)=='connected'

    def complete(self, cookie, state, code):
        with self.lock:
            pending=self.pending.get(cookie)
            if not NONCE.fullmatch(state):
                stage='state-missing'
            elif not pending:
                # State can identify a failed browser return but can never authorize it.
                pending=next((p for p in self.pending.values() if compare_digest(p.state,state)),None)
                stage='cookie' if pending else 'missing'
            elif not compare_digest(pending.state,state):
                return 'state-mismatch'
            elif not FIELD.fullmatch(code):
                stage='approval'
            else:
                stage=self._exchange(pending,code)
            if pending:
                if pending.end<=monotonic() and stage in ('cookie','state-missing','approval'):
                    stage='expired'
                self.pending={k:v for k,v in self.pending.items() if v is not pending}
                if len(self.outcomes)>=32:
                    self.outcomes.pop(next(iter(self.outcomes)))
                self.outcomes[self.attempt(pending.state)]=(monotonic()+LIFETIME,stage)
            return stage

    def _exchange(self,pending,code):
        if pending.end<=monotonic():
            return 'expired'
        current=self.store.snapshot()
        if self.connection or current['revision']!=pending.revision:
            return 'changed'
        refresh=None
        bound=token_saved=False
        stage='connection'
        try:
            result=post(pending.origin,'/auth/token',grant_type='authorization_code',
                        code=code,client_id=CLIENT,code_verifier=pending.verifier)
            stage='response'
            if isinstance(result,dict):
                candidate=result.get('refresh_token')
                if isinstance(candidate,str) and FIELD.fullmatch(candidate):
                    refresh=candidate
            access,expires=self.access_result(result)
            if not refresh:
                return stage
            next_settings={**current['settings'],'ha_url':pending.origin,'useHomeAssistant':True}
            if self.store.snapshot()['revision']!=pending.revision:
                return 'changed'
            stage='save'
            self.save((pending.origin,refresh))
            token_saved=True
            stage='readback'
            if not owner_private(self.file) or self.file.stat().st_size>8192 or json.loads(self.file.read_bytes())!={'origin':pending.origin,'refresh_token':refresh}:
                return stage
            stage='settings'
            if not self.store.update(pending.revision,next_settings,{'ha_token':''}):
                return 'changed'
            stage='readback'
            saved=self.store.snapshot()
            if (saved['revision']!=pending.revision+1 or saved['settings']['ha_url']!=pending.origin
                    or not saved['settings']['useHomeAssistant'] or saved['secrets']['ha_token']):
                return stage
            self.refresh_stage=''
            bound=True
            self.access,self.expires,self.retry_after=access,expires,0
            return 'connected'
        except HTTPError as error:
            error.close()
            return http_stage(error.code)
        except (OSError,HTTPException) as error:
            failure=exchange_failure(error)
            return failure if stage=='connection' or failure=='tls' else stage
        except (ValueError,TypeError,RecursionError):
            return 'response' if stage=='connection' else stage
        finally:
            if token_saved and not bound:
                try:
                    self.save(None)
                except (OSError,ValueError):
                    self.connection=None
            if refresh and not bound:
                try:
                    post(pending.origin,'/auth/revoke',token=refresh)
                except (OSError,ValueError,HTTPException):
                    pass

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
                self.refresh_stage='refresh-'+('forbidden' if error.code==403 else 'unauthorized' if error.code==401 else http_stage(error.code))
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
            except (OSError,ValueError,TypeError,HTTPException) as error:
                self.refresh_stage='refresh-'+(exchange_failure(error) if isinstance(error,(OSError,HTTPException)) else 'response')
                self.retry_after=now+30
                return '', self.generation
            self.refresh_stage=''
            return self.access, self.generation

    def disconnect(self):
        with self.lock:
            self.pending.clear()
            self.outcomes.clear()
            if not self.connection:
                return True
            origin, refresh = self.connection
            self.save(None)
            self.access,self.expires,self.retry_after='',0,0
            try:
                post(origin,'/auth/revoke',token=refresh)
                return True
            except (OSError,ValueError,HTTPException):
                return False
