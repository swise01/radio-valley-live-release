"""Independent Windows scoped LAN planning; validates only, never edits firewall."""
import json
import stat
import ssl
from pathlib import Path
from private_permissions import owner_private
from server import scoped_network, scoped_tls

KEYS={'wallboard':'wallboardLanRequested','admin':'adminLanRequested'}

def guarded(path):
    path=Path(path)
    for p in (path,*path.parents):
        info=p.lstat()
        if p.is_symlink() or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400):
            raise ValueError('Network configuration cannot use reparse points.')
    return path

def read_object(path, limit=8192):
    with guarded(path).open('rb') as obj:
        if not owner_private(path):
            raise ValueError('Network configuration must be owner-only.')
        bits=obj.read(limit+1)
    if len(bits)>limit:
        raise ValueError('Network configuration is too large.')
    row=json.loads(bits)
    if not isinstance(row,dict):raise ValueError('Invalid network configuration.')
    return row

def install_scope_flags(data):
    try:
        flags=read_object(Path(data)/'tray-settings.json')
    except FileNotFoundError:
        return None
    if not set(KEYS.values()).intersection(flags):
        return None
    if any(type(flags.get(key)) is not bool for key in KEYS.values()) or flags.get('shareTvRequested') is not False:
        raise ValueError('Invalid independent installer scope preferences.')
    return {name:flags[key] for name,key in KEYS.items()}

def certificate_handshake(server_context, hostname, trust_context=None):
    """Verify hostname, date and chain using memory only, never connect to a host."""
    ca=trust_context or ssl.create_default_context()
    ci,co,si,so=(ssl.MemoryBIO() for _ in range(4))
    client=ca.wrap_bio(ci,co,server_hostname=hostname)
    service=server_context.wrap_bio(si,so,server_side=True)
    left=right=False
    for turn in range(32):
        for endpoint,finished in ((client,left),(service,right)):
            if finished:continue
            try:
                endpoint.do_handshake()
            except (ssl.SSLWantReadError,ssl.SSLWantWriteError):
                pass
            else:
                if endpoint is client:left=True
                else:right=True
        if left and right:return
        if co.pending:si.write(co.read())
        if so.pending:ci.write(so.read())
    raise ValueError('Certificate negotiation did not complete.')


def make_plan(data, flags, port, executable, get_networks, require_scope, read_rule, select, rule_query, admin_port=8781, certificate_probe=None, verify_http=None, verify_admin=None):
    """Returns exact argv and canonical links. Caller must stop on failed revalidation."""
    if set(flags)!=set(KEYS) or any(type(on) is not bool for on in flags.values()):
        raise ValueError('Independent Admin and Wallboard decisions are required.')
    if type(port) is not int or not 1024<=port<=65535 or port==admin_port:
        raise ValueError('Invalid Wallboard port.')
    argv=['--data',str(data),'--loopback-owned','--require-owner','--single-wallboard',
          '--viewer-port',str(port),'--admin-port',str(admin_port)]
    links={'admin':f'http://127.0.0.1:{admin_port}/','wallboard':f'http://127.0.0.1:{port}/'}
    if not any(flags.values()):return argv,links
    directory=guarded(Path(data)/'network-tls')
    config=read_object(directory/'scopes.json')
    if not set(config)<=set(KEYS) or not {name for name,active in flags.items() if active}<=set(config):
        raise ValueError('Provision exactly the explicitly approved LAN services.')
    rows=get_networks()
    for role,active in flags.items():
        if not active:continue
        item=config[role]
        http=role=='wallboard' and isinstance(item,dict) and set(item)=={'ip','cidr','interface'}
        generated=role=='admin' and isinstance(item,dict) and set(item)=={'ip','cidr','host','interface','fingerprint'}
        if not isinstance(item,dict) or (not generated and not http and set(item)!={'ip','cidr','host','interface'}) or any(type(v) is not str for v in item.values()):
            raise ValueError('Invalid LAN scope fields.')
        ip,cidr=require_scope(item['ip'],item['cidr'])
        cidr=str(cidr)
        if select(rows,ip)!=(ip,cidr,item['interface']):
            raise ValueError('Approved Private adapter or subnet changed.')
        if generated:
            from scripts.admin_https import inspect_pair
            if verify_admin is None or item['host']!=ip:raise ValueError('Admin verification required.')
            args=inspect_pair(directory,ip,item['fingerprint'])
        elif not http:
            args=[item['host'],str(guarded(directory/(role+'-fullchain.pem'))),str(guarded(directory/(role+'-key.pem')))]
            tls=scoped_tls(*args)
            if certificate_probe:certificate_probe(tls,args[0])
        service,service_port=('admin',admin_port) if role=='admin' else ('tv',port)
        if generated:
            verify_admin(dict(ip=ip,cidr=cidr,interface=item['interface'],port=admin_port))
        elif http and verify_http is not None:
            verify_http(dict(item,port=port))
        else:
            for store in ('ActiveStore','PersistentStore'):
                _,query,_=rule_query(ip,cidr,executable,service_port,store=store,service=service,**({"interface":item["interface"]} if http else {}))
                if read_rule(query)!=0:
                    raise ValueError('The required exact Private firewall rule is not verified.')
        links[role]=('http://'+ip if http else 'https://'+item['host'])+':'+str(service_port)+'/'
        if role=='admin':
            argv+=['--split-admin-tls',ip,cidr,*args]
        else:
            argv+=['--windows-tv-lan',ip,'--windows-tv-subnet',cidr]+(['--wallboard-http'] if http else ['--wallboard-tls',*args])
    return argv,links
