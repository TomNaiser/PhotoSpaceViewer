"""Record declared runtime licenses and hashes of original license notices."""
import hashlib
import argparse
from importlib.metadata import distribution
import json
from pathlib import Path
import tomllib

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--text', action='store_true', help='Include the optional text-search dependency closure')
args = parser.parse_args()
pending = list(config['project']['dependencies'])
if args.text:
    pending.extend(config['project']['optional-dependencies']['text'])
packages = {}
while pending:
    requirement = Requirement(pending.pop())
    if requirement.marker and not requirement.marker.evaluate({'extra': ''}):
        continue
    name = canonicalize_name(requirement.name)
    if name in packages:
        continue
    dist = distribution(requirement.name)
    license_text = dist.metadata.get('License-Expression') or dist.metadata.get('License') or ''
    notices = []
    sboms = []
    for file in dist.files or []:
        if '.dist-info/' in str(file) and file.name.lower().startswith(('license', 'copying', 'notice')):
            path = dist.locate_file(file)
            if path.is_file():
                notices.append({'path': str(file), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        if args.text and '.dist-info/sboms/' in str(file) and file.suffix == '.json':
            path = dist.locate_file(file)
            document = json.loads(path.read_text(encoding='utf-8'))
            sboms.append({'path': str(file), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'component_count': len(document.get('components', [])),
                'license_expressions': sorted({entry['expression'] for item in document.get('components', [])
                    for entry in item.get('licenses', []) if 'expression' in entry})})
    packages[name] = {'name': dist.metadata['Name'], 'version': dist.version,
                      'metadata_license_first_line': license_text.splitlines()[0] if license_text else None,
                      'license_classifiers': [v for v in dist.metadata.get_all('Classifier', []) if v.startswith('License')],
                      'license_files': notices}
    if sboms:
        packages[name]['sboms'] = sboms
    pending.extend(dist.requires or [])

destination = ROOT / 'docs' / ('TEXT_DEPENDENCY_LICENSES.json' if args.text else 'DEPENDENCY_LICENSES.json')
report = {
    'date': '2026-11-23' if args.text else '2026-11-22',
    'scope': ('Declared default Windows runtime plus optional text-search dependency closure. ' if args.text else 'Declared default Windows runtime dependency closure; excludes optional extras. ') + 'Excludes test/build tools. Metadata is evidence, not a complete legal inventory of every native subcomponent.',
    'packages': [packages[name] for name in sorted(packages)],
    'heif_status': 'No HEIC decoder is required, bundled, built or downloaded. Optional user-installed extensions are outside this default dependency inventory and retain their own license terms.',
}
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'{len(packages)} runtime package records in {destination.name}; no HEIC decoder in the required dependency closure.')
