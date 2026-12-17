"""An app-private HTTPS identity for one confirmed Windows Private address."""
import base64
import hashlib
import re
import ssl
import subprocess
from pathlib import Path
from lan_setup import atomic_private, private_address
from private_permissions import owner_private
from scripts.windows_scope_plan import guarded,certificate_handshake
from server import scoped_tls


def inspect_pair(directory,ip,pin):
    if not re.fullmatch('[0-9a-f]{64}',pin) or ip!=private_address(ip):raise ValueError('Invalid Admin identity.')
    if not owner_private(guarded(directory)):raise ValueError('Private Admin directory required.')
    cert=guarded(directory/('admin-'+pin+'.pem'))
    key=guarded(directory/('admin-'+pin+'.key'))
    if not owner_private(cert) or not owner_private(key) or cert.stat().st_size>8192 or key.stat().st_size>8192:
        raise ValueError('Check Admin identity permissions.')
    pem=cert.read_text('ascii')
    if pem.count('BEGIN CERTIFICATE')!=1 or hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()!=pin:
        raise ValueError('Admin identity changed.')
    tls=scoped_tls(ip,cert,key,local_ip=ip)
    trust=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    trust.load_verify_locations(cadata=pem)
    certificate_handshake(tls,ip,trust)
    return [ip,str(cert),str(key)]


def prepare_pair(directory,ip,prior):
    ip=private_address(ip)
    if not owner_private(guarded(directory)):raise ValueError('Private Admin directory required.')
    if prior.get('ip')==ip and prior.get('fingerprint'):
        try:
            inspect_pair(directory,ip,prior['fingerprint'])
            return prior['fingerprint']
        except (OSError,ValueError):pass
    exe=guarded(Path(__file__).resolve().parents[1]/'RadioValleyAdminCertificate.exe')
    result=subprocess.run([str(exe),ip],stdin=subprocess.DEVNULL,capture_output=True,
                          timeout=20,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    public,secret=(base64.b64decode(line,validate=True) for line in result.stdout.splitlines())
    pin=hashlib.sha256(public).hexdigest()
    cert=directory/('admin-'+pin+'.pem')
    key=directory/('admin-'+pin+'.key')
    if cert.exists() or key.exists():raise ValueError('Certificate file conflict.')
    try:
        atomic_private(key,b'-----BEGIN RSA PRIVATE KEY-----\n'+base64.encodebytes(secret)+b'-----END RSA PRIVATE KEY-----\n')
        atomic_private(cert,ssl.DER_cert_to_PEM_cert(public).encode('ascii'))
        inspect_pair(directory,ip,pin)
    except (OSError,ValueError):
        cert.unlink(missing_ok=True)
        key.unlink(missing_ok=True)
        raise
    return pin
