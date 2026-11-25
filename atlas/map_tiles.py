"""On-demand HTTPS map tiles with bounded, provider-aware local HTTP caching."""
from .i18n import tr
import hashlib
import io
import os
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,HTTPRedirectHandler,build_opener

from PIL import Image

from . import __version__

USER_AGENT=f'PhotoSpaceViewer/{__version__} (desktop geographic viewer)'


@dataclass
class CachedTile:
    data: bytes
    mime: str
    max_age: int


def cache_lifetime(headers,now):
    headers={key.lower():value for key,value in headers.items()}
    control=headers.get('cache-control','').lower()
    directives={part.strip().split('=',1)[0]:part.strip().split('=',1)[1].strip('"') if '=' in part else ''
                for part in control.split(',')}
    if 'no-store' in directives:return None
    if 'no-cache' in directives:return 0
    if 'max-age' in directives:
        try:return max(0,int(directives['max-age'])-int(headers.get('age','0')))
        except ValueError:pass
    if headers.get('expires'):
        try:return max(0,int(parsedate_to_datetime(headers['expires']).timestamp()-now))
        except (ValueError,TypeError,OverflowError):pass
    # Provider policy fallback when no usable HTTP lifetime is available.
    return 7*24*3600


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):
        raise HTTPError(request.full_url,code,tr('Kartenweiterleitung nicht erlaubt'),headers,fp)


class MapTileCache:
    def __init__(self,directory=None,opener=None,budget=256*1024**2):
        self.directory=Path(directory) if directory is not None else Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'Bilderatlas'/'map-cache'
        self.path=self.directory/'tiles.sqlite'
        self.opener=opener or build_opener(RejectRedirects()).open
        self.budget=budget
        self.locks=[threading.Lock() for _ in range(16)]
        self.prune_lock=threading.Lock()

    def connection(self):
        self.directory.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=15)
        db.execute('''CREATE TABLE IF NOT EXISTS tiles
            (key TEXT PRIMARY KEY,data BLOB NOT NULL,mime TEXT NOT NULL,expires REAL NOT NULL,
             etag TEXT,modified TEXT,used REAL NOT NULL)''')
        return db

    def get(self,provider,z,x,y,referrer):
        url=provider.url.format(z=z,x=x,y=y)
        if not provider.allows(url):raise ValueError(tr('Ungültige Kartenkachel'))
        key=hashlib.sha256(url.encode()).hexdigest()
        with self.locks[hash(key)%len(self.locks)]:
            now=time.time()
            with closing(self.connection()) as db,db:
                old=db.execute('SELECT data,mime,expires,etag,modified FROM tiles WHERE key=?',(key,)).fetchone()
                if old and old[2]>now:
                    db.execute('UPDATE tiles SET used=? WHERE key=?',(now,key))
                    return CachedTile(old[0],old[1],int(old[2]-now))
            headers={'User-Agent':USER_AGENT,'Referer':referrer}
            if old:
                if old[3]:headers['If-None-Match']=old[3]
                if old[4]:headers['If-Modified-Since']=old[4]
            request=Request(url,headers=headers)
            try:
                with self.opener(request,timeout=8) as response:
                    # Do not follow a provider redirect to a different host or
                    # tracking endpoint. The configured endpoint is the limit.
                    if response.geturl()!=url:
                        raise ValueError(tr('Unerwartete Weiterleitung des Kartenanbieters'))
                    data=response.read(2*1024**2+1)
                    if len(data)>2*1024**2:raise ValueError(tr('Kartenkachel zu groß'))
                    response_headers={key.lower():value for key,value in response.headers.items()}
                with Image.open(io.BytesIO(data)) as image:
                    if image.width>1024 or image.height>1024 or image.format not in ('PNG','JPEG','WEBP'):
                        raise ValueError(tr('Nicht unterstützte Kartenkachel'))
                    mime=Image.MIME[image.format];image.verify()
            except HTTPError as error:
                if error.code!=304 or old is None:
                    error.close();raise
                data,mime=old[:2]
                response_headers={key.lower():value for key,value in error.headers.items()}
                if old[3]:response_headers.setdefault('etag',old[3])
                if old[4]:response_headers.setdefault('last-modified',old[4])
                error.close()
            ttl=cache_lifetime(response_headers,now)
            with closing(self.connection()) as db,db:
                if ttl is None:
                    db.execute('DELETE FROM tiles WHERE key=?',(key,))
                else:
                    db.execute('INSERT OR REPLACE INTO tiles VALUES (?,?,?,?,?,?,?)',
                        (key,data,mime,now+ttl,response_headers.get('etag'),response_headers.get('last-modified'),now))
            if ttl is not None:self.prune()
            return CachedTile(data,mime,ttl or 0)

    def prune(self):
        with self.prune_lock,closing(self.connection()) as db,db:
            total=db.execute('SELECT coalesce(sum(length(data)),0) FROM tiles').fetchone()[0]
            if total<=self.budget:return
            for key,size in db.execute('SELECT key,length(data) FROM tiles ORDER BY used').fetchall():
                db.execute('DELETE FROM tiles WHERE key=?',(key,));total-=size
                if total<=self.budget:break
            # Return deleted payload pages to the OS at a bounded cache size.
            db.commit();db.execute('VACUUM')
