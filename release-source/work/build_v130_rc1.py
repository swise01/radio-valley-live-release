"""Repack verified public runtime inputs with only reviewed v1.3 candidate files.
No release publication and no private configuration. RC1 is for disposable test environments.
"""
from pathlib import Path
import io,zipfile,tarfile,hashlib,json,gzip,stat,subprocess,re
BASE=Path(__file__).resolve().parents[2]
INPUT=BASE/'release-inputs-1.3.0-rc1'
OUTPUT=BASE/'release-output-1.3.0-rc1'
OUTPUT.mkdir(exist_ok=True)
TREE=BASE/'release-source/tree'
VERSION='1.3.0'
NAME='Radio-Valley-Live-1.3.0-RC1-'
FILES=('admin/admin.js','admin/index.html','cards.py','server.py','settings.py','viewer/identity.css','viewer/viewer.js','viewer/index.html','racing_receiver.py','viewer/racing-frame.html','viewer/racing-frame.css','viewer/racing-frame.js','viewer/racing-view.js','viewer/racing-view.css')
def sha(b):return hashlib.sha256(b).hexdigest()
def manifest_bytes(files):return ''.join(f'{sha(b)}  {n}\n' for n,b in sorted(files.items())).encode()
def verify_manifest(content,manifest):
 rows={n:s for s,n in [line.split('  ',1) for line in manifest.decode().splitlines()]}
 assert len(rows)==len(manifest.decode().splitlines())
 for n,h in rows.items():assert n in content and sha(content[n])==h,n
 return rows
def read_verified(name):
 p=INPUT/name; b=p.read_bytes()
 raw=(INPUT/'SHA256SUMS-1.2.1.txt').read_text() if '1.2.1' in name else (BASE/'RELEASE-FILES-1.2.0.sha256').read_text()
 assert f'{sha(b)}  {name}' in raw.splitlines(),name
 return b
def clean_name(name):
 path=Path(name)
 assert not path.is_absolute() and '..' not in path.parts and '\\' not in name,name
def changes(root,old):
 new={}
 for n in FILES:
  p=TREE/root/n
  data=p.read_bytes()
  if n in old:
   prior=subprocess.check_output(['git','show','8968474177dd7918bb73b9cf368179b908fbfcb2:'+str(p.relative_to(BASE))],cwd=BASE)
   assert prior==old[n],n
  else:assert n.startswith('viewer/racing-') or n=='racing_receiver.py'
  assert not re.search(rb'BEGIN (?:OPENSSH|RSA|EC) PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16}',data,re.I),n
  new[n]=data
 if root=='windows':
  for n in ('WINDOWS-BUILD.json','rvl-windows-package.json'):
   obj=json.loads(old[n]);obj['version']=VERSION;new[n]=json.dumps(obj,separators=(',',':')).encode()
 new['RC1-NOTES.md']=(BASE/'release-source/RC1-BUILD-NOTES.md').read_bytes()
 return new
def emit(name,b,exec=False):
 p=OUTPUT/(NAME+name)
 p.write_bytes(b)
 if exec:p.chmod(0o755)
 print(p.name,len(b),sha(b),flush=True)
 return p
def repack_zip(root,src,prefix,header=None,haos=False):
 b=read_verified(src)
 if header:b=b.split(b'\n__RVL_PI_PAYLOAD__\n',1)[1]
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  infos=z.infolist();assert len({i.filename.lower() for i in infos})==len(infos)
  for i in infos:clean_name(i.filename)
  old={i.filename[len(prefix):]:z.read(i.filename) for i in infos if not i.is_dir() and i.filename.startswith(prefix)}
  base_manifest=old.pop('SHA256SUMS.txt');verify_manifest(old,base_manifest)
  new=changes(root,old);old.update(new)
  final={prefix+n:v for n,v in old.items()}
  final[prefix+'SHA256SUMS.txt']=manifest_bytes(old)
  if haos:
   for i in infos:
    if not i.is_dir() and not i.filename.startswith(prefix):
     final[i.filename]=z.read(i.filename)
   config=(TREE/'radio_valley_live/config.yaml').read_text().replace('version: "1.2.0"','version: "1.3.0"')
   final['radio_valley_live/config.yaml']=config.encode()
  out=io.BytesIO();byname={i.filename:i for i in infos}
  with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as target:
   for n,data in sorted(final.items()):
    i=byname.get(n) or zipfile.ZipInfo(n,(2026,12,25,0,0,0))
    i.compress_type=zipfile.ZIP_DEFLATED
    if n not in byname:i.external_attr=(stat.S_IFREG|0o644)<<16
    target.writestr(i,data)
  with zipfile.ZipFile(io.BytesIO(out.getvalue())) as q:
   assert q.testzip() is None
   verify_manifest({n[len(prefix):]:q.read(n) for n in final if n.startswith(prefix) and n!=prefix+'SHA256SUMS.txt'},q.read(prefix+'SHA256SUMS.txt'))
  if header:
   h=(BASE/'release-source/work/pi-head').read_bytes().replace(b'1.2.0',b'1.3.0')
   assert h.count(b'PAYLOAD_SHA')==1
   emit('Pi-ARM64.run',h.replace(b'PAYLOAD_SHA',sha(out.getvalue()).encode())+out.getvalue(),True)
  else:emit('HAOS-Local-Addon.zip' if haos else 'Windows-x64.zip',out.getvalue())
def repack_linux():
 b=read_verified('Radio-Valley-Live-1.2.0-Linux-x64.run').split(b'\n__RVL_FILES__\n',1)[1]
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as z:
  infos=z.getmembers();assert len({i.name for i in infos})==len(infos)
  for i in infos:clean_name(i.name)
  old={i.name:z.extractfile(i).read() for i in infos if i.isfile()}
  verify_manifest(old,old.pop('SHA256SUMS.txt'))
  new=changes('linux',old);old.update(new)
  old['SHA256SUMS.txt']=manifest_bytes(old)
  out=io.BytesIO()
  with gzip.GzipFile(fileobj=out,filename='',mode='wb',mtime=0,compresslevel=7) as gz,tarfile.open(fileobj=gz,mode='w') as target:
   oldnames={i.name for i in infos}
   for i in infos:
    if i.isfile():
     data=old[i.name];i.size=len(data);target.addfile(i,io.BytesIO(data))
    else:
     assert i.isdir() or i.issym(),i.name
     if i.issym():assert '/' not in i.linkname and i.linkname not in ('.','..')
     target.addfile(i)
   for n,data in sorted(old.items()):
    if n in oldnames:continue
    i=tarfile.TarInfo(n);i.size=len(data);i.mode=0o644;i.mtime=1798156800;target.addfile(i,io.BytesIO(data))
  with tarfile.open(fileobj=io.BytesIO(out.getvalue()),mode='r:gz') as q:
   verify_manifest({i.name:q.extractfile(i).read() for i in q.getmembers() if i.isfile()},q.extractfile('SHA256SUMS.txt').read())
  h=(BASE/'release-source/work/linux-head').read_bytes().replace(b'1.2.0',b'1.3.0')
  assert h.count(b'BUNDLE_SHA')==1
  emit('Linux-x64.run',h.replace(b'BUNDLE_SHA',sha(out.getvalue()).encode())+out.getvalue(),True)
repack_zip('windows','Radio-Valley-Live-1.2.1-Windows-x64.zip','Radio Valley Live/')
repack_zip('radio_valley_live/app','Radio-Valley-Live-1.2.0-HAOS-Local-Addon.zip','radio_valley_live/app/',haos=True)
repack_zip('pi','Radio-Valley-Live-1.2.0-Pi-ARM64.run','',header=True)
repack_linux()
