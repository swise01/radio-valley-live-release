"""Recover only pinned third-party runtime/dependency inputs in a new source checkout."""
from pathlib import Path as F
import hashlib,zipfile,tarfile,io,os
def read(name):
 p=F('deliverables')/('Radio-Valley-Live-1.1.0-'+name)
 data=p.read_bytes()
 assert hashlib.sha256(data).hexdigest()+'  '+p.name in F('deliverables/SHA256SUMS.txt').read_text().splitlines()
 return data
def write(root,name,b,mode):
 assert not F(name).is_absolute() and '..' not in F(name).parts
 p=F('tree')/root/name
 p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('xb') as f:f.write(b)
 p.chmod(mode)
for root,name,prefix in [('windows','Windows-x64.zip','Radio Valley Live/'),('radio_valley_live/app','HAOS-Local-Addon.zip','radio_valley_live/app/'),('pi','Pi-ARM64.run','')]:
 b=read(name)
 if root=='pi':b=b.split(b'\n__RVL_PI_PAYLOAD__\n',1)[1]
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  for n in z.namelist():
   if n.startswith((prefix+'vendor/',prefix+'runtime/')):write(root,n[len(prefix):],z.read(n),0o755 if root=='pi' and n=='runtime/go2rtc/go2rtc' else 0o644)
b=read('Linux-x64.run').split(b'\n__RVL_FILES__\n',1)[1]
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as tar:
 for i in tar:
  if not i.name.startswith('runtime/'):continue
  assert '..' not in F(i.name).parts
  p=F('tree/linux')/i.name
  if i.isdir():p.mkdir(exist_ok=True,parents=True)
  elif i.issym():
   assert '/' not in i.linkname and i.linkname not in ('.','..')
   os.symlink(i.linkname,p)
  else:
   assert i.isfile()
   write('linux',i.name,tar.extractfile(i).read(),i.mode)
