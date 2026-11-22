"""Dependency acquisition is build-time only, bounded and checksum verified."""
import hashlib
import io
import json
from pathlib import Path
import socket
import tarfile

import pytest

import build_support as build
from atlas.web_assets import read_asset


@pytest.fixture
def distribution(tmp_path, monkeypatch):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for name, data in [('package/main.js', b'/* synthetic library */'), ('package/LICENSE', b'synthetic license')]:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    data = stream.getvalue()
    manifest = tmp_path / 'dependencies.json'
    manifest.write_text(json.dumps({'example': dict(version='1', url='https://example.invalid/package.tgz',
        sha256=hashlib.sha256(data).hexdigest(), license='MIT',
        files={'example.js': 'package/main.js', 'LICENSE.txt': 'package/LICENSE'})}))
    monkeypatch.setattr(build, 'MANIFEST', manifest)
    return data, tmp_path / 'cache', tmp_path / 'output'


def test_first_build_obtains_dependency_and_next_build_is_offline(distribution, monkeypatch):
    data, cache, output = distribution
    calls = []
    monkeypatch.setattr(build, 'download', lambda url: calls.append(url) or data)
    receipt = build.prepare_web_assets(output, cache, offline=False)
    assert len(calls) == 1
    assert (output / 'example.js').read_bytes() == b'/* synthetic library */'
    assert (output / 'LICENSE.txt').read_bytes() == b'synthetic license'
    assert json.loads((output / 'THIRD_PARTY_BUILD.json').read_text()) == receipt
    monkeypatch.setattr(build, 'download', lambda url: pytest.fail('Offline build contacted the network'))
    assert build.prepare_web_assets(output, cache, offline=True) == receipt


def test_download_checksum_mismatch_aborts_without_installing(distribution, monkeypatch):
    _, cache, output = distribution
    monkeypatch.setattr(build, 'download', lambda url: b'corrupted distribution')
    with pytest.raises(OSError, match='SHA-256'):
        build.prepare_web_assets(output, cache, offline=False)
    assert not output.exists() and not list(cache.glob('*.tgz'))


def test_offline_build_rejects_missing_or_corrupt_cache(distribution, monkeypatch):
    _, cache, output = distribution
    monkeypatch.setattr(build, 'download', lambda url: pytest.fail('Offline build contacted the network'))
    with pytest.raises(OSError, match='build cache'):
        build.prepare_web_assets(output, cache, offline=True)
    cache.mkdir()
    (cache / 'example-1.tgz').write_bytes(b'corrupt')
    with pytest.raises(OSError, match='build cache'):
        build.prepare_web_assets(output, cache, offline=True)
    assert not output.exists()


def test_archive_cannot_choose_output_paths(distribution, monkeypatch):
    data, cache, output = distribution
    config = json.loads(build.MANIFEST.read_text())
    config['example']['files'] = {'../escape.js': 'package/main.js'}
    build.MANIFEST.write_text(json.dumps(config))
    monkeypatch.setattr(build, 'download', lambda url: data)
    with pytest.raises(OSError, match='Unexpected'):
        build.prepare_web_assets(output, cache, offline=False)
    assert not (output.parent / 'escape.js').exists()


def test_download_rejects_oversized_responses_and_redirects(monkeypatch):
    class Response(io.BytesIO):
        pass
    class Opener:
        def open(self, *args, **kwargs):
            return Response(b'x' * 12)
    monkeypatch.setattr(build, 'LIMIT', 10)
    monkeypatch.setattr(build, 'build_opener', lambda *_: Opener())
    with pytest.raises(OSError, match='size limit'):
        build.download('https://example.invalid/package.tgz')
    with pytest.raises(OSError, match='redirected'):
        build.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.invalid')


def test_qt_bridge_comes_from_installed_qt_without_network(monkeypatch):
    monkeypatch.setattr(socket.socket, 'connect', lambda *_: pytest.fail('Qt asset attempted a network request'))
    script = read_asset('vendor/qwebchannel.js')
    assert b'QWebChannel' in script and b'LGPL-3.0-only' in script
    assert not (Path(__file__).resolve().parents[1] / 'atlas/web/vendor/qwebchannel.js').exists()


def test_repository_contains_no_browser_library_program_files():
    root = Path(__file__).resolve().parents[1]
    assert not list((root / 'atlas/web/vendor').glob('*.js'))
    assert not list((root / 'atlas/web/vendor').glob('*.css'))
    config = json.loads((root / 'build-support/web-dependencies.json').read_text())
    assert set(config) == {'openseadragon', 'leaflet'}
    assert all(value['url'].startswith('https://registry.npmjs.org/') and len(value['sha256']) == 64
               for value in config.values())
