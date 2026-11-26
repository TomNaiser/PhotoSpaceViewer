"""Optional user-installed reader; the standard application needs no codec."""
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest

from atlas import heic
from atlas.catalog import Catalog, canonical
from scripts.verification_support import SyntheticEncoder
from atlas.imaging import load_rgb
from atlas.photo_metadata import read_metadata
from atlas.pipeline import run, run_folder_import
from atlas.timeline import prepare_dates

FIXTURES = Path(__file__).parent / 'fixtures'


def test_fresh_application_import_and_png_work_without_any_heic_provider(tmp_path):
    photo = tmp_path / 'image.png'
    Image.new('RGB', (12, 17), (10, 80, 150)).save(photo)
    script = '''import sys
sys.modules['pillow_heif'] = None
sys.modules['pi_heif'] = None
from atlas import heic
from atlas.desktop import Window
from atlas.imaging import load_rgb
assert not heic.available()
assert load_rgb(sys.argv[1]).size == (12, 17)
print('PASS')
'''
    result = subprocess.run([sys.executable, '-c', script, str(photo)],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'PASS'


@pytest.fixture
def mixed_project(tmp_path):
    source, project = tmp_path / 'Fotos ü', tmp_path / 'project'
    source.mkdir()
    Image.new('RGB', (32, 40), (30, 70, 150)).save(source / 'normal.png')
    shutil.copyfile(FIXTURES / 'synthetic-metadata.heic', source / 'Aufnahme.HEIC')
    with Catalog(project) as catalog:
        catalog.add_root(source)
    return source, project


@pytest.mark.parametrize('mode', ['similarity', 'folders'])
def test_missing_decoder_defers_heic_without_image_errors(mixed_project, monkeypatch, mode):
    source, project = mixed_project
    monkeypatch.setattr(heic, 'READER', None)
    messages = []
    if mode == 'folders':
        report = run_folder_import(project, progress=messages.append)
        assert report['prepared'] == 1
    else:
        report = run(project, SyntheticEncoder(), progress=messages.append)
        assert report['encoded'] == 1
    assert report['skipped_heic'] == 1 and report['failed'] == 0
    assert len([message for message in messages if 'HEIC-Dateien übersprungen' in message]) == 1
    with Catalog(project) as catalog:
        row = catalog.db.execute('SELECT * FROM images WHERE path=?', (str(canonical(source/'Aufnahme.HEIC')),)).fetchone()
        assert row['active'] == 1 and row['error'] is None and row['thumb'] is None
    assert 'HEIC-Unterstützung' in read_metadata(source / 'Aufnahme.HEIC').error
    with pytest.raises(OSError, match='HEIC-Unterstützung'):
        load_rgb(source / 'Aufnahme.HEIC')


def test_metadata_index_defers_heic_and_retries_after_install(mixed_project, monkeypatch):
    _, project = mixed_project
    monkeypatch.setattr(heic, 'READER', None)
    run_folder_import(project)
    assert prepare_dates(project)['skipped_heic'] == 1
    with Catalog(project) as catalog:
        image_id = catalog.db.execute("SELECT id FROM images WHERE path LIKE '%.HEIC'").fetchone()['id']
        assert catalog.db.execute('SELECT * FROM image_dates WHERE id=?', (image_id,)).fetchone() is None
    # Simulate an available extension; actual extraction is covered below.
    monkeypatch.setattr(heic, 'READER', 'user_installed_reader')
    monkeypatch.setattr('atlas.timeline.capture_time', lambda path: '2020-05-06T07:08:09')
    assert prepare_dates(project)['skipped_heic'] == 0
    with Catalog(project) as catalog:
        row = catalog.db.execute('SELECT captured,error FROM image_dates WHERE id=?', (image_id,)).fetchone()
        assert row['captured'] == '2020-05-06T07:08:09' and row['error'] is None


@pytest.mark.skipif(not heic.available(), reason='HEIC reader is installed separately by the user')
def test_real_user_reader_preserves_pixels_and_metadata():
    actual = np.asarray(load_rgb(FIXTURES / 'synthetic-metadata.heic'))
    with Image.open(FIXTURES / 'synthetic-metadata-reference.png') as image:
        expected = np.asarray(image)
    np.testing.assert_allclose(actual, expected, atol=1)
    info = read_metadata(FIXTURES / 'synthetic-metadata.heic')
    assert info.captured == '2020-05-06T07:08:09'
    np.testing.assert_allclose(info.coordinates, (48 + 8/60 + 15/3600, 11 + 34/60 + 30/3600))


@pytest.mark.skipif(not heic.available(), reason='HEIC reader is installed separately by the user')
def test_cached_heic_survives_removal_and_pending_files_resume(mixed_project, monkeypatch):
    _, project = mixed_project
    with monkeypatch.context() as context:
        context.setattr(heic, 'READER', None)
        assert run_folder_import(project)['skipped_heic'] == 1
    assert run_folder_import(project)['prepared'] == 1
    prepare_dates(project)
    with Catalog(project) as catalog:
        before = [tuple(row) for row in catalog.db.execute('SELECT * FROM folder_positions ORDER BY id')]
        dates = [tuple(row) for row in catalog.db.execute('SELECT * FROM image_dates ORDER BY id')]
    monkeypatch.setattr(heic, 'READER', None)
    report = run_folder_import(project)
    assert report['prepared'] == 0 and report['reused'] == 2 and report['failed'] == 0
    prepare_dates(project)
    with Catalog(project) as catalog:
        assert [tuple(row) for row in catalog.db.execute('SELECT * FROM folder_positions ORDER BY id')] == before
        assert [tuple(row) for row in catalog.db.execute('SELECT * FROM image_dates ORDER BY id')] == dates
        assert catalog.db.execute('SELECT count(*) FROM images WHERE active=1').fetchone()[0] == 2
