"""Read bounded, owner-only local card definitions. Never import, rewrite, or execute them."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from threading import Lock

from cards import CARD_LIMIT, SCENE_LIMIT, validate_card
from private_permissions import owner_private

NAME=re.compile(r'[a-z][a-z0-9_-]{0,39}')
MAX_BYTES=12288
MAX_FILES=8
MAX_SCAN=48
REPARSE_POINT=0x400


def private_type(path, *, directory=False):
    st=path.lstat()
    expected=stat.S_ISDIR if directory else stat.S_ISREG
    if (not expected(st.st_mode) or getattr(st,'st_file_attributes',0)&REPARSE_POINT or
        (not directory and st.st_nlink!=1) or
        (hasattr(os,'geteuid') and st.st_uid!=os.geteuid()) or not owner_private(path)):
        raise ValueError('Not an ordinary owner-only path')
    return st


def decode_unique(values):
    out={}
    for key,value in values:
        if key in out:raise ValueError('Duplicate key')
        out[key]=value
    return out


def read_definition(path):
    checked=private_type(path)
    if not 1<=checked.st_size<=MAX_BYTES:raise ValueError('Size limit')
    flags=os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0)|getattr(os,'O_NONBLOCK',0)
    fd=os.open(path,flags)
    with os.fdopen(fd,'rb') as stream:
        current=os.fstat(stream.fileno())
        if (not stat.S_ISREG(current.st_mode) or getattr(current,'st_file_attributes',0)&REPARSE_POINT or
            current.st_nlink!=1 or (current.st_dev,current.st_ino,current.st_mode)!=(checked.st_dev,checked.st_ino,checked.st_mode)):
            raise ValueError('File changed before read')
        data=stream.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise ValueError('Size limit')
    return json.loads(data.decode('utf-8'),object_pairs_hook=decode_unique)


class LocalCards:
    def __init__(self,data,scenes):
        self.lock=Lock()
        self.usable=False
        self.path=Path(data).absolute()/'custom-cards'
        self.directory_status='not_initialized'
        self.loaded=[]
        self.issues=[]
        self.prepared=False
        try:
            private_type(self.path.parent,directory=True)
            self.path=self.path.parent.resolve(strict=True)/'custom-cards'
            if self.path.is_relative_to(Path(__file__).resolve().parent):
                raise ValueError('Use a separate app data directory')
            self.usable=True
        except (OSError,ValueError):
            self.directory_status='not_private'
        if self.usable:self._scan(scenes)

    def prepare_admin(self):
        with self.lock:
            if self.prepared:return
            self.prepared=True
            if self.usable and self.directory_status=='not_initialized':
                try:
                    private_type(self.path.parent,directory=True)
                    self.path.mkdir(mode=0o700,exist_ok=True)
                    private_type(self.path,directory=True)
                    self.directory_status='ready'
                except (OSError,ValueError):
                    self.directory_status='not_private'

    def _scan(self,scenes):
        try:
            private_type(self.path,directory=True)
        except FileNotFoundError:return
        except (OSError,ValueError):
            self.directory_status='not_private'
            return
        self.directory_status='ready'
        try:
            with os.scandir(self.path) as listing:
                names=[]
                for index,entry in enumerate(listing):
                    if index>=MAX_SCAN:
                        self.issues.append({'id':'folder','reason':'Folder has too many entries; no add-ons loaded.'})
                        return
                    if entry.name.lower().endswith('.json'):names.append(entry.name)
        except OSError:
            self.directory_status='unreadable';return
        key_counts=Counter(name.lower() for name in names)
        if len(names)>MAX_FILES:
            self.issues.append({'id':'folder','reason':'Keep at most 8 JSON definitions; no add-ons loaded.'});return
        for filename in sorted(names):
            name=filename[:-5]
            if not filename.endswith('.json') or not NAME.fullmatch(name):
                self.issues.append({'id':'unnamed','reason':'Invalid add-on filename.'});continue
            if key_counts[filename]>1:
                self.issues.append({'id':name,'reason':'Duplicate add-on filename.'});continue
            try:
                data=read_definition(self.path/filename)
                if (not isinstance(data,dict) or set(data)!={'schema','cards'} or type(data['schema']) is not int or
                    data['schema']!=1 or not isinstance(data['cards'],list) or not 1<=len(data['cards'])<=SCENE_LIMIT):
                    raise ValueError('Invalid schema')
                keys=set()
                rows=[]
                for row in data['cards']:
                    if (not isinstance(row,dict) or not {'key','scene','title','entity','mode','width'}<=row.keys() or
                        row.keys()-{'key','scene','title','entity','mode','width','enabled','powerCircuit'}
                        or not isinstance(row['key'],str) or not NAME.fullmatch(row['key']) or row['key'] in keys
                        or not isinstance(row['title'],str) or any(c in row['title'] for c in '<>')):
                        raise ValueError('Invalid or duplicate card')
                    keys.add(row['key'])
                    identifier=hashlib.sha256(f'rvl-local-addon/v1/{name}/{row["key"]}'.encode()).hexdigest()[:32]
                    card=validate_card({**{k:v for k,v in row.items() if k!='key'},'id':identifier,
                                        'guest':False,'enabled':row.get('enabled',True),'hideUnavailable':True},scenes)
                    rows.append(card)
                self.loaded.append((name,rows))
            except (OSError,ValueError,TypeError,RecursionError):
                self.issues.append({'id':name,'reason':'Invalid, duplicate key, unsupported, oversized, or not owner-only.'})

    def select(self,gui_rows):
        ids={card['id'] for card in gui_rows}
        scenes=Counter(card['scene'] for card in gui_rows)
        added=[]; status=[]
        for name,rows in self.loaded:
            count=0
            for card in rows:
                id=card['id']; scene=card['scene']
                if id in ids or len(ids)>=CARD_LIMIT or scenes[scene]>=SCENE_LIMIT:continue
                ids.add(id);scenes[scene]+=1;added.append(card);count+=1
            status.append({'id':name,'count':count,'skipped':len(rows)-count})
        return added,status

    def status(self,gui_rows):
        return {'directory':str(self.path),'state':self.directory_status,
                'loaded':self.select(gui_rows)[1],'issues':self.issues}
