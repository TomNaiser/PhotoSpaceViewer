"""Check source/wheel boundaries and the built browser dependency receipt."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import tarfile
from zipfile import ZipFile


def verify(directory):
    directory = Path(directory)
    wheels = list(directory.glob('bilderatlas-*.whl'))
    sources = list(directory.glob('bilderatlas-*.tar.gz'))
    if len(wheels) != 1 or len(sources) != 1:
        raise ValueError('Expected exactly one Bilderatlas source archive and wheel in the output directory.')
    with tarfile.open(sources[0]) as source:
        names = source.getnames()
        root = names[0].split('/')[0]
        dependencies = json.load(source.extractfile(root + '/build-support/web-dependencies.json'))
        for required in ('build_support.py', 'MANIFEST.in', 'pyproject.toml',
                         'scripts/build_package.py', 'scripts/verify_package.py', 'docs/INSTALLATION.md'):
            if root + '/' + required not in names:
                raise ValueError('Missing source build input: ' + required)
        if any('/atlas/web/vendor/' in name and name.endswith(('.js', '.css')) for name in names):
            raise ValueError('Source archive contains third-party browser program files.')
        if any('/References/' in name or '/.atlas-work/' in name for name in names):
            raise ValueError('Source archive contains private working or reference data.')
    with ZipFile(wheels[0]) as wheel:
        names = wheel.namelist()
        for required in ('atlas/web_assets.py', 'atlas/web/app.js', 'atlas/locales/de.json',
                         'atlas/locales/en.json', 'atlas/web/vendor/BILDERATLAS_LICENSE.txt'):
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
        metadata = BytesParser().parsebytes(wheel.read(next(name for name in names if name.endswith('.dist-info/METADATA'))))
        if any('heif' in value.lower() for value in metadata.get_all('Requires-Dist', [])):
            raise ValueError('Unexpected HEIC dependency.')
    print('Verified: source build inputs, pinned browser files, licenses and locales; no native binaries or HEIC dependency.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    verify(parser.parse_args().directory)
