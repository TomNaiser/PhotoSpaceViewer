"""Isolated local map UI. Configuration contains coordinates, never photo paths."""
from .i18n import tr
from .i18n import javascript as translation_script
import json
import math
import os
import re
import secrets
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,urlunparse
from .map_tiles import MapTileCache
from .web_assets import read_asset

WEB=Path(__file__).parent/'web'


def coordinates(value):
    if not isinstance(value,(tuple,list)) or len(value)!=2:
        raise ValueError(tr('Keine gültigen GPS-Koordinaten vorhanden.'))
    lat,lon=map(float,value)
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90<=lat<=90 or not -180<=lon<=180:
        raise ValueError(tr('GPS-Koordinaten außerhalb des gültigen Bereichs.'))
    return lat,lon


@dataclass(frozen=True)
class TileProvider:
    url: str='https://tile.openstreetmap.org/{z}/{x}/{y}.png'
    name: str='OpenStreetMap'
    attribution: str='© OpenStreetMap-Mitwirkende'
    license_url: str='https://www.openstreetmap.org/copyright'

    def __post_init__(self):
        for marker in ('{z}','{x}','{y}'):
            if self.url.count(marker)!=1:raise ValueError(tr('Die Kartenadresse benötigt {z}, {x} und {y}.'))
        if set(re.findall(r'\{[^{}]+\}',self.url))!={'{z}','{x}','{y}'}:
            raise ValueError(tr('Die Kartenadresse unterstützt nur die Platzhalter {z}, {x} und {y}.'))
        if any(ch.isspace() or ch in '<>"\'' for ch in self.url) or len(self.url)>2048:
            raise ValueError(tr('Ungültige Kartenadresse.'))
        parsed=urlparse(self.url)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise ValueError(tr('Der Kartenanbieter muss eine HTTPS-Adresse ohne Benutzerkennwort verwenden.'))
        legal=urlparse(self.license_url)
        if legal.scheme!='https' or not legal.hostname or legal.username or legal.password:
            raise ValueError(tr('Eine gültige HTTPS-Quellenangabe ist erforderlich.'))
        if not self.attribution.strip():raise ValueError(tr('Der Quellenhinweis darf nicht leer sein.'))

    @classmethod
    def configured(cls):
        url=os.environ.get('BILDERATLAS_MAP_TILE_URL')
        if not url:return cls()
        attribution=os.environ.get('BILDERATLAS_MAP_ATTRIBUTION','')
        license_url=os.environ.get('BILDERATLAS_MAP_LICENSE_URL','')
        if not attribution or not license_url:
            raise ValueError(tr('Für eigene Kartenanbieter Quellenhinweis und Lizenzadresse konfigurieren.'))
        return cls(url,os.environ.get('BILDERATLAS_MAP_NAME',tr('Eigener Kartenanbieter')),attribution,license_url)

    @property
    def origin(self):
        parsed=urlparse(self.url)
        return urlunparse((parsed.scheme,parsed.netloc,'','','',''))

    def allows(self,url):
        pattern=re.escape(self.url)
        for marker in ('{z}','{x}','{y}'):
            key=marker[1:-1]
            pattern=pattern.replace(re.escape(marker),f'(?P<{key}>\\d{{1,10}})')
        match=re.fullmatch(pattern,url)
        if not match:return False
        z,x,y=(int(match.group(key)) for key in ('z','x','y'))
        return 0<=z<=19 and 0<=x<2**z and 0<=y<2**z


class LocationServer:
    def __init__(self,point,provider=None,cache=None):
        self.point=coordinates(point)
        self.provider=provider or TileProvider.configured()
        self.cache=cache or MapTileCache()
        self.slots=threading.BoundedSemaphore(4)
        self.token=secrets.token_urlsafe(32)
        owner=self
        assets={'':('location.html','text/html; charset=utf-8'),
            'location.js':('location.js','text/javascript; charset=utf-8'),
            'location.css':('location.css','text/css; charset=utf-8'),
            'vendor/leaflet.js':('vendor/leaflet.js','text/javascript; charset=utf-8'),
            'vendor/leaflet.css':('vendor/leaflet.css','text/css; charset=utf-8')}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def send_error(self,*args,**kwargs):
                try:super().send_error(*args,**kwargs)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
            def do_GET(self):
                prefix=f'/{owner.token}/'
                route=urlparse(self.path).path
                if self.headers.get('Host')!=f'127.0.0.1:{owner.port}' or not route.startswith(prefix):
                    self.send_error(404);return
                route=route[len(prefix):]
                cache_header='no-store'
                if route.startswith('tile/'):
                    try:
                        parts=route.split('/')
                        if len(parts)!=4 or not parts[-1].endswith('.png'):raise ValueError(tr('Kachel'))
                        z,x,y=map(int,(parts[1],parts[2],parts[3][:-4]))
                        if not owner.provider.allows(owner.provider.url.format(z=z,x=x,y=y)):raise ValueError(tr('Kachel'))
                        if not owner.slots.acquire(timeout=1):
                            self.send_error(503);return
                        try:tile=owner.cache.get(owner.provider,z,x,y,f'http://127.0.0.1:{owner.port}/')
                        finally:owner.slots.release()
                        data,mime=tile.data,tile.mime
                        cache_header=f'private,max-age={tile.max_age}' if tile.max_age else 'no-store'
                    except (ValueError,IndexError):
                        self.send_error(400);return
                    except Exception:
                        self.send_error(503);return
                elif route=='config':
                    data=json.dumps(dict(latitude=owner.point[0],longitude=owner.point[1],
                        tile_url='tile/{z}/{x}/{y}.png',provider=owner.provider.name,
                        attribution=tr(owner.provider.attribution) if owner.provider==TileProvider() else owner.provider.attribution,
                        license_url=owner.provider.license_url)).encode()
                    mime='application/json; charset=utf-8'
                elif route=='i18n.js':
                    data=translation_script();mime='text/javascript; charset=utf-8'
                elif route in assets:
                    name,mime=assets[route];data=read_asset(name)
                else:
                    self.send_error(404);return
                self.send_response(200)
                self.send_header('Content-Type',mime)
                self.send_header('Content-Length',str(len(data)))
                self.send_header('Cache-Control',cache_header)
                # Reveal neither the local session token nor GPS configuration
                # paths in the remote tile server's Referer header.
                self.send_header('Referrer-Policy','strict-origin')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Security-Policy',
                    f"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'none'")
                self.end_headers()
                try:self.wfile.write(data)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        self.http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.http.daemon_threads=True
        self.port=self.http.server_address[1]
        self.url=f'http://127.0.0.1:{self.port}/{self.token}/'
        self.thread=threading.Thread(target=lambda:self.http.serve_forever(poll_interval=.1),daemon=True,name='atlas-location-map')
        self.thread.start()

    def close(self):
        self.http.shutdown();self.http.server_close()
