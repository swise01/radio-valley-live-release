"""Owner-only Windows adapter choices. Never binds until TempestControl opens."""
import hashlib
import ipaddress
import json
from pathlib import Path
from private_permissions import owner_private
from tempest_windows import WindowsScope, inventory

def adapter_choices():
    rows=inventory()
    result=[]
    for row in rows:
        try:
            cidr=str(ipaddress.IPv4Network((row['Address'],row['Prefix']),strict=False))
            scope=WindowsScope.approved(rows,row['Interface'],row['Address'],cidr)
        except (TypeError,ValueError,KeyError):continue
        result.append(({'interface':scope.interface,'address':str(scope.address),'cidr':str(scope.network)},scope))
    return result

def identity(choice):
    return hashlib.sha256(json.dumps(choice,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class WindowsTempestAdmin:
    def __init__(self,directory):
        self.root=Path(directory)
        self.choice=None
        self.invalid=False
        self.message=''
        self.pending=False
        self.worker_running=False
        self.generation=0
        self.options=[]
    def cancel_check(self):
        self.generation+=1
        self.pending=False
        self.options=[]
    def controller(self,choice,scope,active=False):
        from tempest_udp import TempestControl
        folder=self.root/'tempest-windows'
        folder.mkdir(mode=0o700,exist_ok=True)
        if folder.is_symlink() or not folder.is_dir() or not owner_private(folder):
            raise ValueError('Tempest settings must remain owner-only.')
        control=TempestControl(folder,scope,active=active,scope_id=identity(choice))
        self.choice=choice
        self.invalid=False
        self.message=''
        return control
    def resume(self, options=None):
        from tempest_udp import TempestControl
        pin=self.root/'tempest-windows'/'tempest-station.json'
        legacy=not pin.exists() and not pin.is_symlink()
        if legacy:pin=self.root/'tempest-windows-adapter.json'
        if pin.is_symlink() or not pin.is_file() or not owner_private(pin) or pin.stat().st_size>1024:
            raise ValueError
        saved=json.loads(pin.read_text(encoding='utf-8'))
        if not isinstance(saved,dict):raise ValueError
        key=identity(saved) if legacy else saved.get('scope')
        for choice,scope in adapter_choices() if options is None else options:
            if identity(choice)!=key:continue
            if not legacy:return self.controller(choice,scope,active=True)
            folder=self.root/('tempest-scope-'+key)
            if folder.is_symlink() or not owner_private(folder):raise ValueError
            self.choice=choice
            return TempestControl(folder,scope,active=True)
        raise ValueError('Saved station network unavailable.')
