"""Opt-in, signed stable portable updates; app code slots never contain user data."""

import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import stat
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

REPOSITORY = 'swise01/radio-valley-live-release'
API = 'https://api.github.com/repos/' + REPOSITORY + '/releases/latest'
ORIGIN = 'https://github.com/' + REPOSITORY + '/releases/download/'
ASSET_REDIRECTS = frozenset(('release-assets.githubusercontent.com', 'objects.githubusercontent.com'))
CHANNEL = 'stable'
COMPATIBILITY = 'portable-standalone-1'
NAMESPACE = 'radio-valley-live-update-v1'
IDENTITY = 'radio-valley-live-release'
CHECK_INTERVAL = 12 * 60 * 60
ARCHIVE_LIMIT = 64 * 1024 * 1024
FILE_LIMIT = 12 * 1024 * 1024
RECEIPT = 'MANAGED-RELEASE.json'
VERSION = re.compile(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\Z')
HEX = re.compile(r'[a-f0-9]{64}\Z')
PART = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,60}\Z')
FILE_SUFFIX = frozenset(('.js','.css','.html','.svg','.png','.jpg','.webp','.json'))
ROOT_FILES = frozenset(('LICENSE','README.md','calendar-requirements.txt','val-bank.json',RECEIPT))
REQUIRED = frozenset(('server.py','settings.py','LICENSE','viewer/index.html','admin/index.html',RECEIPT))


class UpdateError(Exception):
    pass


def check(allowed, reason):
    if not allowed:
        raise UpdateError(reason)


def stable_version(value):
    match = VERSION.fullmatch(value) if isinstance(value,str) else None
    check(match is not None,'Expected a numbered stable release: X.Y.Z')
    return tuple(map(int,match.groups()))


def names(version):
    stable_version(version)
    stem='Radio-Valley-Live-'+version
    return stem+'-Portable-Update.zip', stem+'-Update-Manifest.json', stem+'-Update-Manifest.json.sig'


def release_metadata(doc):
    check(isinstance(doc,dict) and doc.get('draft') is False and doc.get('prerelease') is False
          and isinstance(doc.get('published_at'),str) and doc['published_at'], 'Release is not published stable')
    tag=doc.get('tag_name')
    check(isinstance(tag,str) and tag.startswith('v'),'Unexpected release tag')
    version=tag[1:]
    stable_version(version)
    return version


def assets_for(doc,version):
    wanted = dict(zip(names(version),(ARCHIVE_LIMIT,65536,16384)))
    chosen={}
    rows=doc.get('assets')
    check(isinstance(rows,list),'No release assets')
    for row in rows:
        if not isinstance(row,dict) or row.get('name') not in wanted:
            continue
        name=row['name']
        size=row.get('size')
        url=ORIGIN+'v'+version+'/'+name
        check(name not in chosen and row.get('state')=='uploaded' and row.get('browser_download_url')==url
              and type(size) is int and 0<size<=wanted[name], 'Unexpected release asset')
        chosen[name]=(url,size)
    check(set(chosen)==set(wanted),'No signed portable updater assets for this stable release')
    return chosen


def https_host(url):
    p=urlsplit(url)
    check(p.scheme=='https' and p.username is None and p.password is None and p.fragment=='' and p.port in (None,443),
          'Invalid HTTPS update origin')
    return p.hostname


class ReleaseRedirect(HTTPRedirectHandler):
    max_redirections=2
    max_repeats=1
    def __init__(self,asset):
        self.asset=asset

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check(self.asset and https_host(newurl) in ASSET_REDIRECTS
              and https_host(req.full_url) in ASSET_REDIRECTS|{'github.com'}, 'Untrusted update redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def download(url,limit, *, expected=None, asset=False):
    check((asset and url.startswith(ORIGIN) and https_host(url)=='github.com') or
          (not asset and url==API), 'Unexpected release URL')
    opener=build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context()),ReleaseRedirect(asset))
    accept='application/octet-stream' if asset else 'application/vnd.github+json'
    request=Request(url,headers={'User-Agent':'RadioValleyLive-stable-updater/1','Accept':accept})
    deadline=time.monotonic()+35
    out=bytearray()
    with opener.open(request,timeout=6) as response:
        check(response.status==200,'Update download did not return 200')
        while True:
            block=response.read(min(65536,limit+1-len(out)))
            if not block:
                break
            out.extend(block)
            check(len(out)<=limit and time.monotonic()<deadline,'Update download exceeded size or time limit')
    check(expected is None or len(out)==expected,'Release asset byte length changed')
    return bytes(out)


def receipt(version):
    return {'channel':CHANNEL,'version':version,'compatibility':COMPATIBILITY}


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()


def read_receipt(directory):
    try:
        p=directory/RECEIPT
        check(p.is_file() and not p.is_symlink() and p.stat().st_size<1024,'No eligible stable package receipt')
        doc=json.loads(p.read_bytes())
        check(isinstance(doc,dict) and doc==receipt(doc.get('version')),'Package is not on the stable channel')
        stable_version(doc['version'])
        return doc['version']
    except (OSError,ValueError) as e:
        raise UpdateError('No valid stable package receipt') from e


def public_key(value):
    parts=value.strip().split()
    check(2<=len(parts)<=16 and parts[0]=='ssh-ed25519','Use a verified Ed25519 release public key')
    try:
        raw=base64.b64decode(parts[1],validate=True)
    except ValueError as e:
        raise UpdateError('Invalid Ed25519 release key') from e
    check(len(raw)==51 and raw[:19]==b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20','Invalid Ed25519 release key')
    return ' '.join(parts[:2])


def verify_signature(manifest,signature,key,scratch):
    key = public_key(key)
    allowed=scratch/'allowed-signers'
    sig=scratch/'manifest.sig'
    allowed.write_text(IDENTITY+' namespaces="'+NAMESPACE+'" '+key+'\n')
    sig.write_bytes(signature)
    verifier='/usr/bin/ssh-keygen'
    check(os.path.isfile(verifier),'OpenSSH ssh-keygen is required to verify release signatures')
    result=subprocess.run([verifier,'-Y','verify','-f',str(allowed),'-I',IDENTITY,
                           '-n',NAMESPACE,'-s',str(sig)],input=manifest,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,timeout=15)
    check(result.returncode==0,'Release signature is missing, incorrect, or not from the pinned key')


def manifest_for(version,blob):
    return {'format':1,'channel':CHANNEL,'version':version,'compatibility':COMPATIBILITY,
            'artifact':names(version)[0],'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()}


def validate_manifest(value,version,size):
    check(isinstance(value,dict) and type(value.get('bytes')) is int and value['bytes']==size and
          isinstance(value.get('sha256'),str) and HEX.fullmatch(value['sha256']) and
          value=={'format':1,'channel':CHANNEL,'version':version,'compatibility':COMPATIBILITY,
                  'artifact':names(version)[0],'bytes':size,'sha256':value['sha256']}, 'Invalid signed update manifest')


def allowed_file(name):
    if not isinstance(name,str) or '\\' in name:
        return False
    parts=name.split('/')
    if len(parts)>3 or not all(PART.fullmatch(p) and p not in ('.','..') and
                               not p.endswith('.') for p in parts):
        return False
    if len(parts)==1:
        return name in ROOT_FILES or name.endswith('.py')
    if parts[0]=='vendor':
        return name=='vendor/README.md' or bool(re.fullmatch(
            r'vendor/websockets-[0-9]+\.[0-9]+(?:\.[0-9]+)?-py3-none-any\.whl',name))
    if parts[0] not in ('admin','viewer'):
        return False
    return Path(name).suffix in FILE_SUFFIX


def unpack(archive,dest,version):
    seen=set()
    total=0
    inventory={}
    with ZipFile(archive) as z:
        members=z.infolist()
        check(0<len(members)<=256,'Unexpected update inventory size')
        for member in members:
            name=member.filename
            kind=stat.S_IFMT(member.external_attr>>16)
            key=name.casefold()
            check(allowed_file(name) and key not in seen and not member.is_dir() and kind in (0,stat.S_IFREG)
                  and 0<=member.file_size<=FILE_LIMIT and not member.flag_bits&1,'Unsafe update archive member')
            seen.add(key)
            total+=member.file_size
            check(total<=ARCHIVE_LIMIT,'Expanded update is too large')
            payload=z.read(member)
            check(len(payload)==member.file_size,'Update archive did not match its inventory')
            path=dest/name
            path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
            with path.open('xb') as stream:
                stream.write(payload)
            inventory[name]=hashlib.sha256(payload).hexdigest()
    check(REQUIRED<=inventory.keys() and read_receipt(dest)==version,'Signed archive is not a compatible program')
    return inventory


def private_dir(path):
    path.mkdir(parents=True,exist_ok=True,mode=0o700)
    m=path.lstat()
    check(stat.S_ISDIR(m.st_mode) and m.st_uid==os.geteuid() and not m.st_mode&0o077,
          'Updater state directory must be owner-only and not a symlink')


def atomic(path,data):
    with tempfile.NamedTemporaryFile('wb',dir=path.parent,delete=False) as w:
        tmp=Path(w.name)
        try:
            w.write(data);w.flush();os.fsync(w.fileno())
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


class Managed:
    def __init__(self,base,data,*,make=False):
        self.base=base
        state=Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')
        key=hashlib.sha256((str(base)+'\0'+os.path.abspath(data)).encode()).hexdigest()[:24]
        self.path=state/'radio-valley-live-updates'/key
        self.config=self.path/'state.json'
        self.key_file=self.path/'release.pub'
        self.slots=self.path/'slots'
        self.lock=None
        if make or self.config.exists() or self.config.is_symlink():
            check(os.geteuid()!=0,'Updates must run as a regular user, not root')
            private_dir(self.path.parent)
            private_dir(self.path)
            private_dir(self.slots)
            descriptor=os.open(self.path/'lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
            self.lock=os.fdopen(descriptor,'rb')
            fcntl.flock(self.lock,fcntl.LOCK_EX)
        self.state=self.read_state()

    def close(self):
        if self.lock:
            self.lock.close()

    def read_state(self):
        if not self.config.exists() and not self.config.is_symlink():
            return {}
        meta=self.config.lstat()
        check(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and not meta.st_mode&0o077 and meta.st_size<65536,
              'Updater state file must be owner-only')
        value=json.loads(self.config.read_bytes())
        check(isinstance(value,dict),'Invalid updater state')
        return value

    def put(self):
        atomic(self.config,json_bytes(self.state))

    def enable(self,key):
        read_receipt(self.base)
        normalized=public_key(key)
        check(not self.key_file.is_symlink(),'Unsafe pinned key path')
        if self.key_file.exists():
            check(self.key_file.is_file() and self.key_file.read_text().strip()==normalized,
                  'Release key pin already exists and does not match; do not replace it automatically')
        else:
            atomic(self.key_file,(normalized+'\n').encode())
        self.state['enabled']=True
        self.put()

    def key(self):
        meta=self.key_file.lstat()
        check(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and not meta.st_mode&0o077 and meta.st_size<4096,
              'Invalid local release key pin')
        return public_key(self.key_file.read_text())

    def verify_slot(self,v):
        if not v:
            return self.base
        stable_version(v)
        slot=self.slots/v
        private_dir(slot) if slot.is_dir() else check(False,'The selected program slot is missing')
        inv=slot/'inventory.json'
        check(inv.is_file() and not inv.is_symlink() and inv.stat().st_size<65536,'Missing slot integrity inventory')
        catalog=json.loads(inv.read_bytes())
        check(isinstance(catalog,dict) and REQUIRED<=catalog.keys() and len(catalog)<=256,'Invalid slot integrity inventory')
        program=slot/'program'
        for name,digest in catalog.items():
            check(allowed_file(name) and isinstance(digest,str) and HEX.fullmatch(digest),'Invalid program inventory')
            item=program/name
            check(not any(p.is_symlink() for p in (item,*item.parents) if p.is_relative_to(slot))
                  and item.is_file() and item.stat().st_size<=FILE_LIMIT
                  and hashlib.sha256(item.read_bytes()).hexdigest()==digest,'Installed update slot failed integrity checking')
        check({p.relative_to(program).as_posix() for p in program.rglob('*') if p.is_file() or p.is_symlink()}==set(catalog)
              and read_receipt(program)==v,'Update slot contains undeclared files')
        return program

    def stage(self,*,force=False,fetch=None):
        if not self.state.get('enabled'):
            return 'disabled'
        key=self.key()
        base=read_receipt(self.base)
        now=int(time.time())
        last=self.state.get('lastCheck',0)
        if not force and type(last) is int and 0<=now-last<CHECK_INTERVAL:
            return 'check deferred'
        self.state['lastCheck']=now
        self.put()
        fetch=fetch or download
        doc=json.loads(fetch(API,256*1024))
        v=release_metadata(doc)
        known=[base]+[self.state[k] for k in ('active','pending','holdThrough') if self.state.get(k)]
        if stable_version(v)<=max(map(stable_version,known)):
            return 'no newer stable version'
        assets=assets_for(doc,v)
        archive_name,manifest_name,signature_name=names(v)
        def load(name):
            url,n=assets[name]
            return fetch(url,n,expected=n,asset=True)
        with tempfile.TemporaryDirectory(prefix='.stage-',dir=self.slots) as t:
            scratch=Path(t)
            manifest=load(manifest_name)
            verify_signature(manifest,load(signature_name),key,scratch)
            expect=json.loads(manifest)
            validate_manifest(expect,v,assets[archive_name][1])
            blob=load(archive_name)
            check(len(blob)==expect['bytes'] and hashlib.sha256(blob).hexdigest()==expect['sha256'],
                  'Update asset failed its signed SHA-256 check')
            archive=scratch/'download.zip'
            archive.write_bytes(blob)
            program=scratch/'prepared'/'program'
            program.parent.mkdir(mode=0o700)
            program.mkdir(mode=0o700)
            inventory=unpack(archive,program,v)
            clean={k:z for k,z in os.environ.items() if not k.startswith(('RVL_','PYTHON'))}
            # Only a signature-verified program reaches this local no-listener smoke test.
            smoke=subprocess.run([sys.executable,'-B',str(program/'server.py'),'--help'],cwd=program,
                                 env=clean,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
            check(smoke.returncode==0,'Verified package failed its local startup check')
            atomic(program.parent/'inventory.json',json_bytes(inventory))
            final=self.slots/v
            check(not final.exists() and not final.is_symlink(),'Version slot already exists; refusing to overwrite')
            os.rename(program.parent,final)
        self.verify_slot(v)
        self.state['pending']=v
        self.put()
        return 'verified and staged '+v+' for next start'

    def activate(self):
        pending=self.state.get('pending') if self.state.get('enabled') else None
        if pending:
            self.verify_slot(pending)
            self.state['previous']=self.state.get('active')
            self.state['active']=pending
            self.state.pop('pending',None)
            self.put()
        return self.verify_slot(self.state.get('active'))

    def rollback(self):
        active=self.state.get('active')
        check(active and 'previous' in self.state,'No previous program version to restore')
        previous=self.state['previous']
        self.verify_slot(previous)
        holds=[v for v in (active,self.state.get('holdThrough'),self.state.get('pending')) if v]
        self.state['holdThrough']=max(holds,key=stable_version)
        self.state['active']=previous
        self.state.pop('pending',None)
        self.state.pop('previous')
        self.put()
        return previous or read_receipt(self.base)


FAILURES=(UpdateError,OSError,ValueError,TypeError,KeyError,URLError,HTTPError,BadZipFile,subprocess.SubprocessError)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--data',required=True,type=Path,help='Existing application settings directory (never modified by updater)')
    sub=parser.add_subparsers(dest='mode',required=True)
    sub.add_parser('enable').add_argument('--public-key',required=True,type=Path)
    for mode in ('disable','stage','status'):
        sub.add_parser(mode)
    sub.add_parser('rollback').add_argument('--confirm-rollback',required=True,action='store_true')
    sub.add_parser('launch').add_argument('args',nargs=argparse.REMAINDER)
    args=parser.parse_args()
    base=args.base.resolve(strict=True)
    m=None
    try:
        m=Managed(base,args.data,make=args.mode=='enable')
        if args.mode=='enable':
            check(args.public_key.is_file() and args.public_key.stat().st_size<=8192,'Release public key file is missing or too large')
            m.enable(args.public_key.read_text());print('Automatic signed stable updates enabled for this installation.')
        elif args.mode=='disable':
            if m.state:
                m.state['enabled']=False;m.put()
            print('Automatic updates disabled; the currently selected local program is unchanged.')
        elif args.mode=='status':
            print(json.dumps({k:m.state[k] for k in ('enabled','active','pending','previous','lastCheck','holdThrough') if k in m.state}))
        elif args.mode=='stage':
            print(m.stage(force=True))
        elif args.mode=='rollback':
            print('Selected previous program '+m.rollback()+' for next start. User settings were not changed.')
        else:
            try:
                m.stage()
            except FAILURES as failure:
                print(f'Update not staged ({type(failure).__name__}); starting the installed program.',file=sys.stderr)
            try:
                app=m.activate()
            except FAILURES as failure:
                print(f'Pending update not activated ({type(failure).__name__}).',file=sys.stderr)
                app=m.verify_slot(m.state.get('active'))
            m.close();m=None
            extra=args.args[1:] if args.args[:1]==['--'] else args.args
            os.execv(sys.executable,[sys.executable,'-B',str(app/'server.py'),'--data',str(args.data),*extra])
    except FAILURES as failure:
        sys.exit(str(failure))
    finally:
        if m is not None:
            m.close()


if __name__=='__main__':
    main()
