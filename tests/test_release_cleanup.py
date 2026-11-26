import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from atlas import text_search
from atlas.catalog import Catalog
from atlas.embedding import MODEL_KEY
from atlas.pipeline import run
from scripts.verification_support import SyntheticEncoder
from scripts.verify_package import verify_document_links


def test_legacy_colour_project_converts_to_ai_on_update_without_original_edits(tmp_path):
    source, project = tmp_path / 'Fotos ü', tmp_path / 'project'
    source.mkdir()
    photo = source / 'Bild.png'
    Image.new('RGB', (32, 24), 'red').save(photo)
    original = photo.read_bytes()
    with Catalog(project) as catalog:
        catalog.add_root(source)
    legacy = SyntheticEncoder()
    legacy.key = 'demo:rgb-histogram-8x3:exif-bg101720:l2-v1'
    run(project, legacy)

    class StubAI:
        key = MODEL_KEY
        device = 'cpu'

        def encode(self, images):
            vectors = np.zeros((len(images), 768), dtype=np.float32)
            vectors[:, 0] = 1
            return vectors

    assert run(project, StubAI())['encoded'] == 1
    with Catalog(project, readonly=True) as catalog:
        assert catalog.meta('model') == MODEL_KEY
        row = catalog.db.execute('SELECT model,vector FROM images WHERE active=1').fetchone()
        assert row['model'] == MODEL_KEY and len(row['vector']) == 768 * 4
    assert photo.read_bytes() == original
    assert run(project, StubAI())['encoded'] == 0


def test_install_command_uses_running_environment_even_for_gui_python(tmp_path, monkeypatch):
    executable = tmp_path / "Example's Python" / 'pythonw.exe'
    monkeypatch.setattr(sys, 'executable', str(executable))
    command = text_search.installation_command()
    assert str(executable.with_name('python.exe')).replace("'", "''") in command or str(executable.with_name('python.exe')) in command
    assert '-m pip install transformers==5.24.0 tokenizers==0.23.3' in command
    if sys.platform == 'win32':
        assert command.startswith("& '")


def test_packaged_manual_links_include_relative_targets_and_ignore_external_urls():
    files = {'README.md': b'[Manual](docs/guide.md#start) [Web](https://example.test) [Top](#top)',
             'docs/guide.md': b'[Back](../README.md)'}
    verify_document_links(files)
    del files['docs/guide.md']
    with pytest.raises(ValueError, match='Broken documentation link'):
        verify_document_links(files)
