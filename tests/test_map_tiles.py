import io
from urllib.error import HTTPError

import pytest
from PIL import Image

from atlas.location_server import TileProvider
from atlas.map_tiles import MapTileCache,cache_lifetime,USER_AGENT


class Response(io.BytesIO):
    def __init__(self,url,headers,data):
        super().__init__(data);self.url=url;self.headers=headers
    def geturl(self):return self.url


@pytest.fixture
def tile():
    buffer=io.BytesIO();Image.new('RGB',(256,256),(80,140,60)).save(buffer,format='PNG')
    return buffer.getvalue()


def test_cache_reuses_tiles_across_instances_and_preserves_identity(tmp_path,tile):
    calls=[]
    def fetch(request,timeout):
        calls.append(request)
        return Response(request.full_url,{'Cache-Control':'public,max-age=604800','ETag':'"tile-v1"'},tile)
    provider=TileProvider()
    first=MapTileCache(tmp_path,fetch).get(provider,2,1,1,'http://127.0.0.1:12345/')
    second=MapTileCache(tmp_path,fetch).get(provider,2,1,1,'http://127.0.0.1:54321/')
    assert len(calls)==1 and first.data==second.data==tile
    headers=dict(calls[0].header_items())
    assert headers['User-agent']==USER_AGENT and headers['Referer']=='http://127.0.0.1:12345/'
    assert 'Cookie' not in headers and 'Cache-control' not in headers


def test_expired_tile_is_revalidated_with_etag(tmp_path,tile):
    calls=[]
    def fetch(request,timeout):
        calls.append(dict(request.header_items()))
        if len(calls)==1:return Response(request.full_url,{'Cache-Control':'max-age=0','ETag':'"same"'},tile)
        raise HTTPError(request.full_url,304,'Not Modified',{'Cache-Control':'max-age=3600'},io.BytesIO())
    cache=MapTileCache(tmp_path,fetch);provider=TileProvider()
    cache.get(provider,2,1,1,'http://127.0.0.1/')
    result=cache.get(provider,2,1,1,'http://127.0.0.1/')
    assert result.data==tile and result.max_age==3600
    assert calls[1]['If-none-match']=='"same"'
    cache.get(provider,2,1,1,'http://127.0.0.1/')
    assert len(calls)==2


def test_no_store_and_header_case_are_respected(tmp_path,tile):
    calls=[]
    def fetch(request,timeout):
        calls.append(request)
        return Response(request.full_url,{'cache-control':'no-store'},tile)
    cache=MapTileCache(tmp_path,fetch)
    for _ in range(2):cache.get(TileProvider(),2,1,1,'http://127.0.0.1/')
    assert len(calls)==2
    assert cache_lifetime({'CACHE-CONTROL':'max-age=100','Age':'20'},0)==80
    assert cache_lifetime({},0)==604800
    assert cache_lifetime({'Expires':'Thu, 01 Jan 1970 00:01:00 GMT'},0)==60


def test_cache_budget_and_invalid_tiles(tmp_path,tile):
    def fetch(request,timeout):return Response(request.full_url,{},tile)
    cache=MapTileCache(tmp_path,fetch,budget=len(tile)+1);provider=TileProvider()
    cache.get(provider,2,1,1,'http://127.0.0.1/')
    cache.get(provider,2,2,1,'http://127.0.0.1/')
    db=cache.connection()
    assert db.execute('SELECT count(*) FROM tiles').fetchone()[0]==1
    db.close()
    with pytest.raises(ValueError):cache.get(provider,0,2,0,'http://127.0.0.1/')
