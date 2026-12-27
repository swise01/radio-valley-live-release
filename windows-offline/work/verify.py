"""Verify the frozen Windows app against the offline installer without executing it."""
import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path

APP_SHA = '3ef4e98692d7065d5b20372f0899cca84ba763c87b8229ca9bed172593d2b5bb'
OLD_SHA = 'fe4264271821590bd239e78e882fdb68a5b2a13b841cb32c22710ed817793450'
ROOT = 'Radio Valley Live/'
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('installer', type=Path)
p.add_argument('app_zip', type=Path)
args = p.parse_args()
exe = args.installer.read_bytes()
payload = args.app_zip.read_bytes()
u32 = lambda offset: struct.unpack_from('<I',exe,offset)[0]
u16 = lambda offset: struct.unpack_from('<H',exe,offset)[0]
pe = u32(60)
optional = pe + 24
assert exe[:2] == b'MZ' and exe[pe:pe+4] == b'PE\0\0'
assert u16(pe+4)==0x8664 and u16(optional)==0x20b and u16(optional+68)==2
def file_offset(va):
    for i in range(u16(pe+6)):
        sec = optional + u16(pe+20) + i*40
        addr, size, offset = struct.unpack_from('<III',exe,sec+12)
        if addr <= va < addr + size:
            return offset + va - addr
    raise ValueError('Unmapped virtual address')
cli = file_offset(u32(optional+112+14*8))
res_va, res_size = struct.unpack_from('<II',exe,cli+24)
res_start = file_offset(res_va)
res = exe[res_start:res_start+res_size]
offset = res.find(payload)
assert hashlib.sha256(payload).hexdigest() == APP_SHA
assert offset >= 4 and res.find(payload,offset+1)==-1
assert struct.unpack_from('<I',res,offset-4)[0] == len(payload)
assert b'RadioValleyLive.payload.zip\0' in exe and b'RadioValleyLive.uninstall.exe\0' in exe
assert APP_SHA.encode('utf-16le') in exe and OLD_SHA.encode('utf-16le') not in exe
with zipfile.ZipFile(args.app_zip) as z:
    names = [i.filename for i in z.infolist() if not i.is_dir()]
    assert len(set(s.lower() for s in names))==len(names)
    assert all(n.startswith(ROOT) and '..' not in n.split('/') for n in names)
    manifest = dict((name, sha) for sha,name in (l.split('  ',1) for l in z.read(ROOT+'SHA256SUMS.txt').decode('utf8').splitlines()))
    assert set(names)=={ROOT+k for k in manifest}|{ROOT+'SHA256SUMS.txt'}
    assert all(hashlib.sha256(z.read(ROOT+n)).hexdigest()==sha for n,sha in manifest.items())
    settings = json.loads(z.read(ROOT+'WINDOWS-BUILD.json'))
    assert settings['version']=='1.3.0' and settings['channel']=='stable' and settings['architecture']=='x64'
    assert all(ROOT+n in names for n in ('RadioValleyTray.exe','Check Radio Valley Updates.cmd','scripts/install_windows_update.py'))
print('Windows x64 GUI assembly. Exact 1.3.0 Windows app ZIP in managed resources; all manifest hashes verified.')
print('Setup SHA-256:',hashlib.sha256(exe).hexdigest())
