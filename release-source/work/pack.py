import stat,hashlib,io,tarfile,gzip,zipfile,os,json,struct,re,sys
from pathlib import Path as F
out=F(sys.argv[1] if len(sys.argv)>1 else 'deliverables')
out.mkdir(exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def selected(p):
 return not any(s in p.parts for s in ('turtledemo','__pycache__','.DS_Store')) and p.suffix!='.pyc'
def files(root):
 return {p.relative_to(root).as_posix():p for p in sorted(root.rglob('*')) if selected(p) and not p.is_symlink() and p.is_file()}
def inventory(root):
 index=files(root)
 assert not any(n.lower().endswith(('.pfx','.key','.ics','.pem','.log','.p12','.sqlite')) or '/tests/' in n or n.startswith(('data/','tests/','private-data/')) for n in index)
 for n,p in index.items():
  b=p.read_bytes()
  if 'runtime/' not in n and 'vendor/' not in n:
   assert not re.search(rb'/(Users|private/tmp)/|BEGIN (RSA |EC )?PRIVATE KEY-----\s+[A-Za-z0-9+/]{30,}|\.localdomain\b',b),n
  if n.startswith('viewer/'):assert b==(F('tree/linux')/n).read_bytes()
 (root/'SHA256SUMS.txt').write_text(''.join(sha(index[n].read_bytes())+'  '+n+'\n' for n in sorted(index) if n!='SHA256SUMS.txt'))
 print(root,len(files(root)),'files')
def makezip(root,prefix):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for n,p in sorted(files(root).items()):
   i=zipfile.ZipInfo(prefix+n,(2026,12,16,0,0,0))
   i.create_system=3
   i.external_attr=(stat.S_IFREG|(0o755 if n in ('start','kiosk','runtime/go2rtc/go2rtc') else 0o644))<<16
   z.writestr(i,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
 return b.getvalue()
def put(name,b):
 p=out/('Radio-Valley-Live-1.1.0-'+name)
 p.write_bytes(b)
 if name.endswith('.run'):p.chmod(0o755)
 print(p,len(b),sha(b),flush=True)
def run(header,marker,b):
 h=F('work/'+header).read_bytes()
 assert h.count(marker)==1 and h.endswith(b'\n')
 return h.replace(marker,sha(b).encode())+b
w,pi,l,h=map(F,('tree/windows','tree/pi','tree/linux','tree/radio_valley_live'))
for root in [w,pi,l,h/'app']:inventory(root)
put('Windows-x64.zip',makezip(w,'Radio Valley Live/'))
put('HAOS-Local-Addon.zip',makezip(h,'radio_valley_live/'))
put('Pi-ARM64.run',run('pi-head',b'PAYLOAD_SHA',makezip(pi,'')))
b=io.BytesIO()
with gzip.GzipFile(fileobj=b,filename='',mode='wb',mtime=0,compresslevel=7) as gz,tarfile.open(fileobj=gz,mode='w') as tar:
 for p in sorted(l.rglob('*')):
  if not selected(p):continue
  n=p.relative_to(l).as_posix()
  i=tarfile.TarInfo(n)
  i.mtime=1797379200
  if p.is_symlink():
   assert p.resolve(strict=True).is_relative_to(l.resolve()) and not os.path.isabs(os.readlink(p))
   i.type=tarfile.SYMTYPE;i.linkname=os.readlink(p);i.mode=0o777
  elif p.is_dir():i.type=tarfile.DIRTYPE;i.mode=0o755
  else:
   i.mode=0o755 if n in ('start','runtime/go2rtc/go2rtc','runtime/python/bin/python3.13') or p.stat().st_mode&0o111 else 0o644
   i.size=p.stat().st_size
   with p.open('rb') as f:tar.addfile(i,f)
   continue
  tar.addfile(i)
put('Linux-x64.run',run('linux-head',b'BUNDLE_SHA',b.getvalue()))
