"""Record declared runtime licenses and hashes of original license notices."""
import hashlib
from importlib.metadata import distribution
import json
from pathlib import Path
import tomllib

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
pending = list(config['project']['dependencies'])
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
    for file in dist.files or []:
        if '.dist-info/' in str(file) and file.name.lower().startswith(('license', 'copying', 'notice')):
            path = dist.locate_file(file)
            if path.is_file():
                notices.append({'path': str(file), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    packages[name] = {'name': dist.metadata['Name'], 'version': dist.version,
                      'metadata_license_first_line': license_text.splitlines()[0] if license_text else None,
                      'license_classifiers': [v for v in dist.metadata.get_all('Classifier', []) if v.startswith('License')],
                      'license_files': notices}
    pending.extend(dist.requires or [])

destination = ROOT / 'docs' / 'DEPENDENCY_LICENSES.json'
report = {
    'date': '2026-11-22',
    'scope': 'Declared default Windows runtime dependency closure; excludes test/build tools and optional extras. Metadata is evidence, not a complete legal inventory of every native subcomponent.',
    'packages': [packages[name] for name in sorted(packages)],
    'heif_status': 'No HEIC decoder is required, bundled, built or downloaded. Optional user-installed extensions are outside this default dependency inventory and retain their own license terms.',
}
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'{len(packages)} standard runtime package records; no HEIC decoder in the required dependency closure.')
