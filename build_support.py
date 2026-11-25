"""Build-time only: obtain pinned browser distributions, never image data."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
from urllib.request import HTTPRedirectHandler, Request, build_opener

from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'build-support' / 'web-dependencies.json'
LIMIT = 12_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, url):
        raise OSError('Dependency download redirected; refusing an unpinned source.')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(data)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def download(url):
    request = Request(url, headers={'User-Agent': 'PhotoSpaceViewer-build/0.1'})
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise OSError('Dependency download exceeds the size limit.')
    return data


def prepare_web_assets(destination, cache=None, offline=None):
    """Only whitelisted members are read, no archive paths are extracted."""
    destination = Path(destination)
    cache = Path(cache or os.environ.get('BILDERATLAS_BUILD_CACHE', ROOT / '.atlas-work' / 'provider-downloads'))
    offline = os.environ.get('BILDERATLAS_BUILD_OFFLINE') == '1' if offline is None else offline
    dependencies = json.loads(MANIFEST.read_text(encoding='utf-8'))
    receipt = {}
    for name, specification in dependencies.items():
        archive = cache / f"{name}-{specification['version']}.tgz"
        data = archive.read_bytes() if archive.exists() else None
        if data is None or digest(data) != specification['sha256']:
            if offline:
                raise OSError(f'Missing or invalid build cache: {archive}. Prepare it online first.')
            print(f"Obtaining {name} {specification['version']} from {specification['url']}", flush=True)
            data = download(specification['url'])
            if digest(data) != specification['sha256']:
                raise OSError(f'SHA-256 mismatch for {name}; build aborted.')
            atomic_write(archive, data)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as source:
            for filename, member_name in specification['files'].items():
                member = source.getmember(member_name)
                if not member.isfile() or member.size > LIMIT or Path(filename).name != filename:
                    raise OSError(f'Unexpected dependency archive member: {member_name}')
                content = source.extractfile(member).read()
                files[filename] = content
        for filename, content in files.items():
            atomic_write(destination / filename, content)
        receipt[name] = {key: specification[key] for key in ('version', 'url', 'sha256', 'license')}
        receipt[name]['files'] = {filename: digest(content) for filename, content in files.items()}
    atomic_write(destination / 'THIRD_PARTY_BUILD.json',
                 (json.dumps(receipt, indent=2) + '\n').encode('utf-8'))
    return receipt


class WebBuild(build_py):
    def run(self):
        super().run()
        # Older local builds may still contain our former Qt source copy.
        (Path(self.build_lib) / 'atlas' / 'web' / 'vendor' / 'qwebchannel.js').unlink(missing_ok=True)
        destination = ROOT / '.atlas-work' / 'web-assets' if self.editable_mode else Path(self.build_lib) / 'atlas' / 'web' / 'vendor'
        prepare_web_assets(destination)
