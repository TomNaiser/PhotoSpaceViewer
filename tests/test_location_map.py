import json
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
from PySide6.QtCore import QUrl

from atlas.desktop import LocalRequests
from atlas.location_map import MapRequests,USER_AGENT
from atlas.location_server import LocationServer,TileProvider,coordinates


def test_map_requests_are_limited_to_the_chosen_provider_and_local_assets():
    provider=TileProvider()
    requests=MapRequests();prefix='http://127.0.0.1:12345/map-secret/'
    requests.contexts[prefix]=provider
    assert requests.allows(QUrl(prefix+'config'))
    assert not requests.allows(QUrl('https://tile.openstreetmap.org/14/8718/5690.png'))
    for url in ('https://tile.openstreetmap.org/0/2/0.png','https://tile.openstreetmap.org/20/0/0.png',
                'https://tile.openstreetmap.org/14/8718/5690.png?photo=private',
                'https://tile.openstreetmap.org/script.js','https://evil.example/map.png',
                'file:///C:/private.jpg','http://127.0.0.1:12345/other/config'):
        assert not requests.allows(QUrl(url))
    atlas=LocalRequests();atlas.prefix=prefix
    assert not atlas.allows(QUrl('https://tile.openstreetmap.org/14/8718/5690.png'))
    requests.contexts.clear()
    assert not requests.allows(QUrl('https://tile.openstreetmap.org/14/8718/5690.png'))
    assert USER_AGENT.startswith('PhotoSpaceViewer/')


@pytest.mark.parametrize('point',[(float('nan'),10),(90.1,0),(0,180.1),(0,),'bad'])
def test_invalid_points_are_rejected(point):
    with pytest.raises((ValueError,TypeError)):coordinates(point)


@pytest.mark.parametrize('url',['http://tiles.example/{z}/{x}/{y}.png',
    'https://user:password@tiles.example/{z}/{x}/{y}.png','https://tiles.example/{x}/{y}.png'])
def test_unsafe_provider_configuration_is_rejected(url):
    with pytest.raises(ValueError):TileProvider(url=url)


def test_provider_can_be_configured_without_changing_source(monkeypatch):
    monkeypatch.setenv('BILDERATLAS_MAP_TILE_URL','https://maps.example/{z}/{x}/{y}.jpg')
    with pytest.raises(ValueError):TileProvider.configured()
    monkeypatch.setenv('BILDERATLAS_MAP_ATTRIBUTION','Beispielquelle')
    monkeypatch.setenv('BILDERATLAS_MAP_LICENSE_URL','https://maps.example/license')
    provider=TileProvider.configured()
    assert provider.allows('https://maps.example/1/0/1.jpg')
    assert not provider.allows('https://tile.openstreetmap.org/1/0/1.png')


def test_local_map_server_has_no_photo_endpoints_and_does_not_leak_token_in_referrer():
    server=LocationServer((48.137222,11.575556))
    try:
        response=urlopen(server.url+'config')
        config=json.load(response)
        assert config['latitude']==48.137222 and config['longitude']==11.575556
        assert set(config)=={'latitude','longitude','tile_url','provider','attribution','license_url'}
        assert response.headers['Referrer-Policy']=='strict-origin'
        assert "script-src 'self'" in response.headers['Content-Security-Policy']
        assert 'tile.openstreetmap.org' not in response.headers['Content-Security-Policy']
        assert config['tile_url']=='tile/{z}/{x}/{y}.png'
        assert b'leaflet.js' in urlopen(server.url).read()
        for route in ('../atlas.sqlite','photos','hit','bad-token/config'):
            with pytest.raises(HTTPError):urlopen(server.url+route)
    finally:server.close()
