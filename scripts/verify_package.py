"""Check source/wheel boundaries and the built browser dependency receipt."""
import argparse
from email.parser import BytesParser
import hashlib
import json
import posixpath
import re
from pathlib import Path
import tarfile
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

PUBLIC_DOCUMENTS = frozenset({
    'docs/INSTALLATION.md', 'docs/INSTALLATION.en.md', 'docs/PRIVACY.md', 'docs/PRIVACY.en.md',
    'docs/THIRD_PARTY.md',
    'docs/PLAN.md', 'docs/RESEARCH.md', 'docs/DEPENDENCY_LICENSES.json',
    'docs/TEXT_DEPENDENCY_LICENSES.json', 'docs/images/README.md', 'docs/images/overview.png',
    'docs/images/similarity-map.png', 'docs/images/similarity-detail.png', 'docs/images/map-settings.png',
})


def verify_document_links(files):
    """All local links in shipped Markdown must resolve inside the source archive."""
    for name, data in files.items():
        if not name.endswith('.md'):
            continue
        for target in re.findall(r'\]\(([^)]+)\)', data.decode('utf-8-sig')):
            target = target.strip('<>')
            parsed = urlsplit(target)
            if parsed.scheme or not parsed.path:
                continue
            relative = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(parsed.path)))
            if relative not in files:
                raise ValueError(f'Broken documentation link in {name}: {target}')


def verify(directory):
    directory = Path(directory)
    wheels = list(directory.glob('photospaceviewer-*.whl'))
    sources = list(directory.glob('photospaceviewer-*.tar.gz'))
    if len(wheels) != 1 or len(sources) != 1:
        raise ValueError('Expected exactly one PhotoSpaceViewer source archive and wheel in the output directory.')
    with tarfile.open(sources[0]) as source:
        names = source.getnames()
        root = names[0].split('/')[0]
        files = {member.name[len(root) + 1:]: source.extractfile(member).read()
                 for member in source.getmembers() if member.isfile()}
        documents = {name for name in files if name.startswith('docs/')}
        if documents != PUBLIC_DOCUMENTS:
            raise ValueError('Source archive documentation differs from the public allowlist: '
                             + ', '.join(sorted(documents ^ PUBLIC_DOCUMENTS)))
        verify_document_links(files)
        dependencies = json.load(source.extractfile(root + '/build-support/web-dependencies.json'))
        for required in ('build_support.py', 'MANIFEST.in', 'pyproject.toml',
                         'README.md', 'README.de.md', 'README.en.md', 'llms.txt',
                         'Start-PhotoSpaceViewer.cmd', 'Start-Bilderatlas.cmd',
                         'scripts/build_package.py', 'scripts/verify_package.py', 'docs/INSTALLATION.md',
                         'SECURITY.md'):
            if root + '/' + required not in names:
                raise ValueError('Missing source build input: ' + required)
        if any('/atlas/web/vendor/' in name and name.endswith(('.js', '.css')) for name in names):
            raise ValueError('Source archive contains third-party browser program files.')
        if any('/References/' in name or '/.atlas-work/' in name for name in names):
            raise ValueError('Source archive contains private working or reference data.')
    with ZipFile(wheels[0]) as wheel:
        names = wheel.namelist()
        for required in ('atlas/web_assets.py', 'atlas/web/app.js', 'atlas/locales/de.json',
                         'atlas/locales/en.json', 'atlas/web/vendor/PHOTOSPACEVIEWER_LICENSE.txt',
                         'atlas/text_search.py', 'atlas/text_search_ui.py', 'atlas/text_process.py',
                         'atlas/text_worker.py', 'atlas/search_filter.py', 'atlas/web/vendor/TEXT_SEARCH_LICENSE.txt'):
            if required not in names:
                raise ValueError('Missing application file: ' + required)
        receipt = json.loads(wheel.read('atlas/web/vendor/THIRD_PARTY_BUILD.json'))
        if receipt.keys() != dependencies.keys():
            raise ValueError('Unexpected browser dependency set.')
        for name, specification in dependencies.items():
            record = receipt[name]
            for key in ('version', 'url', 'sha256', 'license'):
                if specification[key] != record[key]:
                    raise ValueError('Build receipt differs from source manifest: ' + name)
            if record['files'].keys() != specification['files'].keys():
                raise ValueError('Unexpected browser dependency file set: ' + name)
            for filename, expected in record['files'].items():
                if hashlib.sha256(wheel.read('atlas/web/vendor/' + filename)).hexdigest() != expected:
                    raise ValueError('Built browser file checksum mismatch: ' + filename)
        if 'atlas/web/vendor/qwebchannel.js' in names or any(name.endswith(('.dll', '.pyd', '.exe')) for name in names):
            raise ValueError('Wheel contains copied Qt bridge or native binaries.')
        if 'atlas/demo.py' in names or any(name.startswith(('scripts/', 'tests/')) for name in names):
            raise ValueError('Wheel contains developer-only verification helpers.')
        metadata = BytesParser().parsebytes(wheel.read(next(name for name in names if name.endswith('.dist-info/METADATA'))))
        if metadata['Name'] != 'photospaceviewer':
            raise ValueError('Unexpected application package name.')
        entry_points = wheel.read(next(name for name in names if name.endswith('.dist-info/entry_points.txt'))).decode()
        for command in ('photospaceviewer', 'bilderatlas'):
            if f'{command} = atlas.__main__:main' not in entry_points:
                raise ValueError('Missing application command: ' + command)
        if any('heif' in value.lower() for value in metadata.get_all('Requires-Dist', [])):
            raise ValueError('Unexpected HEIC dependency.')
        if 'text' not in metadata.get_all('Provides-Extra', []):
            raise ValueError('Optional text-search extra is missing.')
        for package in ('transformers', 'tokenizers'):
            requirements = [value for value in metadata.get_all('Requires-Dist', []) if value.startswith(package)]
            if len(requirements) != 1 or 'extra == "text"' not in requirements[0]:
                raise ValueError('Text dependency is not optional: ' + package)
        if any(name.endswith(('.safetensors', '.onnx', '.bin')) for name in names):
            raise ValueError('Wheel unexpectedly bundles model weights.')
    print('Verified: source build inputs, pinned browser files, licenses and locales; no native binaries or HEIC dependency.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    verify(parser.parse_args().directory)
