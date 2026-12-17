"""Opt-in LAN startup and first-run ownership for the standalone listener."""
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
from pathlib import Path
import ssl
import subprocess
import tempfile
from threading import BoundedSemaphore, Lock
from time import monotonic

PRIVATE = tuple(ipaddress.ip_network(s) for s in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

SETUP_HTML = b"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radio Valley Live | Create your admin password</title>
<link rel="stylesheet" href="/style.css"><script defer src="/setup.js"></script>
<header class="admin-masthead claim-masthead"><span class="admin-mark" aria-hidden="true">&#9672;</span><h1>Set up Radio Valley Live</h1><p>Your username is <strong>admin</strong>. Choose a four-digit PIN or a longer unique password. The TV viewer does not require a sign-in.</p></header>
<main><form id="claim"><fieldset><legend>Set your password</legend>
<p>Set up this server only on a trusted network. The first person to finish setup becomes its administrator.</p>
<label>Password (4 characters minimum; longer is recommended)<input type="password" id="password" autocomplete="new-password" minlength="4" maxlength="128" required></label>
<label>Confirm password<input type="password" id="confirm" autocomplete="new-password" minlength="4" maxlength="128" required></label>
<button>Create password</button><p id="message" role="status"></p>
</fieldset></form></main></html>"""
SETUP_JS = b"""'use strict';
const form=document.getElementById('claim');
const message=document.getElementById('message');
form.addEventListener('submit',async e=>{
 e.preventDefault();
 const password=document.getElementById('password').value;
 if (password!==document.getElementById('confirm').value){message.textContent='The passwords do not match.';return;}
 try{
  const response=await fetch('/api/claim',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password})});
  if(!response.ok){message.textContent='Unable to claim setup. Reload if setup is already complete, or restart your server if setup has expired.';return;}
  form.reset();location.assign('/');
 }catch{message.textContent='Could not contact the admin server.';}
});
"""

def private_address(value):
    address=ipaddress.IPv4Address(value)
    if not any(address in network for network in PRIVATE):
        raise ValueError('Select the private IPv4 address of your trusted LAN interface')
    return str(address)

def atomic_private(path, value):
    # NTFS does not allow an open NamedTemporaryFile to be replaced.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class Ownership:
    def __init__(self, directory, endpoint):
        self.directory=Path(directory)
        self.file=self.directory/'admin-password.json'
        self.endpoint=endpoint
        self.lock=Lock()
        self.work=BoundedSemaphore(3)
        self.failures={}
        self.record=None
        self.claim_until=0
        self.tls=None

    def prepare(self, address, https):
        if self.file.exists():
            record=json.loads(self.file.read_text())
            salt=bytes.fromhex(record['salt'])
            digest=bytes.fromhex(record['digest'])
            if len(salt)!=16 or len(digest)!=32:
                raise ValueError('Saved admin password file is invalid')
            self.record=(salt,digest)
        if not https:
            return
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version=ssl.TLSVersion.TLSv1_2
        key=self.directory/'lan-admin.key'
        cert=self.directory/'lan-admin.crt'
        address_file=self.directory/'lan-admin-address'
        if not key.is_file() or not cert.is_file() or not address_file.is_file() or address_file.read_text()!=address:
            with tempfile.TemporaryDirectory(dir=self.directory) as tmp:
                command=['openssl','req','-new','-x509','-nodes','-newkey','rsa:2048','-days','365',
                         '-subj','/CN=Radio Valley Live local setup','-addext','subjectAltName=IP:'+address,
                         '-keyout',tmp+'/key','-out',tmp+'/cert']
                subprocess.run(command,check=True,capture_output=True,timeout=30)
                atomic_private(key,Path(tmp+'/key').read_bytes())
                atomic_private(cert,Path(tmp+'/cert').read_bytes())
                atomic_private(address_file,address.encode())
        tls.load_cert_chain(cert,key)
        self.tls=tls

    def open_setup(self):
        if self.record is None:
            self.claim_until=monotonic()+30*60

    @staticmethod
    def digest(password,salt):
        return hashlib.pbkdf2_hmac('sha256',password,salt,310000)

    def limited(self, address):
        with self.lock:
            count,until=self.failures.get(address,(0,0))
            return count>=6 and monotonic()<until

    def verify(self,password,address):
        record=self.record
        if not record or not 4<=len(password)<=512 or not self.work.acquire(blocking=False):
            return False
        try:
            ok=hmac.compare_digest(self.digest(password,record[0]),record[1])
            with self.lock:
                if ok:
                    self.failures.pop(address,None)
                else:
                    now=monotonic()
                    count,until=self.failures.get(address,(0,0))
                    if len(self.failures)>=256 and address not in self.failures:
                        self.failures.pop(next(iter(self.failures)))
                    self.failures[address]=(count+1,until) if until>now else (1,now+60)
            return ok
        finally:
            self.work.release()

    def claim(self,password):
        if not isinstance(password,str) or not 4<=len(password)<=128 or any(ord(c)<32 for c in password):
            return False
        with self.lock:
            if self.record or monotonic()>=self.claim_until:
                return False
            salt=secrets.token_bytes(16)
            digest=self.digest(password.encode(),salt)
            atomic_private(self.file,json.dumps({'salt':salt.hex(),'digest':digest.hex()}).encode())
            self.record=(salt,digest)
            self.claim_until=0
            return True
