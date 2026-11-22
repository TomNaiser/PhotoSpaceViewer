import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import string
from urllib.request import urlopen

import pytest

from atlas import i18n
from atlas.catalog import Catalog
from atlas.heic import MISSING_MESSAGE
from atlas.location_server import LocationServer, TileProvider
from atlas.photo_metadata import display_capture, gps_location, read_metadata, LABELS, GPS_LABELS
from atlas.progress import PhaseProgress
from atlas.server import MapServer


@pytest.fixture(autouse=True)
def language_scope():
    original = i18n.language()
    i18n.configure('de')
    yield
    i18n.configure(original)


def fields(message):
    return Counter((name, specification, conversion) for _, name, specification, conversion
                   in string.Formatter().parse(message) if name is not None)


def test_catalogues_cover_marked_messages_and_preserve_format_fields():
    source = i18n.catalogue('de')
    for code in i18n.LANGUAGES:
        catalogue = i18n.catalogue(code)
        assert catalogue.keys() == source.keys()
        for key, value in catalogue.items():
            assert isinstance(value, str) and value
            assert fields(value) == fields(key), (code, key)
    for path in (Path(__file__).resolve().parents[1] / 'atlas').glob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'tr':
                if node.args and isinstance(node.args[0], ast.Constant):
                    assert node.args[0].value in source, (path, node.lineno)
    assert MISSING_MESSAGE in source
    assert all(label in source for label in (*LABELS.values(), *GPS_LABELS.values()))


def test_saved_choice_is_atomic_validated_and_loaded_on_next_start(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    path.write_text('{"another_setting": 4}', encoding='utf-8')
    i18n.save_language('en', path)
    assert json.loads(path.read_text()) == {'another_setting': 4, 'language': 'en'}
    assert i18n.language() == 'de'  # A running job keeps its current language.
    monkeypatch.setattr(i18n, 'settings_path', lambda: path)
    i18n.initialize()
    assert i18n.language() == 'en' and i18n.tr('Neues Projekt') == 'New project'
    with pytest.raises(ValueError):
        i18n.save_language('../unknown', path)
    assert i18n.preferred_language(path) == 'en'
    assert not list(tmp_path.glob('*.tmp'))
    path.write_text('{"language": "unknown"}')
    assert i18n.preferred_language(path) == 'de'
    path.write_text('broken')
    assert i18n.preferred_language(path) == 'de'


def test_numbers_dates_metadata_and_worker_progress_follow_language():
    assert i18n.number(1234.5, ',.1f') == '1.234,5'
    assert display_capture('2020-05-04T13:12:11') == '04.05.2020 13:12:11'
    i18n.configure('en')
    assert i18n.number(1234.5, ',.1f') == '1,234.5'
    assert display_capture('2020-05-04T13:12:11') == '2020-05-04 13:12:11'
    assert display_capture(None) == 'not available'
    assert gps_location({1:'N',2:(48,0,0),3:'E',4:(11,0,0)}) == '48.000000° N · 11.000000° E'
    with ThreadPoolExecutor(max_workers=1) as pool:
        value = pool.submit(lambda: PhaseProgress('embedding', 'test', 1200, 2400).details(10, 5)).result()
    assert '1,200 / 2,400 images' in value and 'Elapsed' in value and 'remaining' in value
    assert '1.5 / 3.0 MiB' in PhaseProgress('download', 'test', 1572864, 3145728, 'Byte').details(1, 1)
    path = 'Aufnahmeort/Schließen.jpg'
    assert i18n.tr('Quelle nicht verfügbar: {p0}', p0=path) == 'Source unavailable: ' + path


def test_exif_labels_are_translated_but_original_values_are_preserved(tmp_path):
    from PIL import Image
    path = tmp_path / 'Bäume.jpg'
    exif = Image.Exif()
    exif[271] = 'Hersteller aus Deutschland'
    Image.new('RGB', (12, 17)).save(path, exif=exif)
    i18n.configure('en')
    info = read_metadata(path)
    assert info.error is None
    assert any(label == 'Camera manufacturer' and value == 'Hersteller aus Deutschland'
               for _, label, value, _ in info.rows)
    assert any(value.endswith('Bäume.jpg') for _, _, value, _ in info.rows)


@pytest.mark.parametrize('kind', ['atlas', 'location', 'custom_location'])
def test_both_local_viewers_serve_the_same_language_without_private_data(tmp_path, kind):
    i18n.configure('en')
    project = tmp_path / 'private project name'
    if kind == 'atlas':
        with Catalog(project):
            pass
        server = MapServer(project)
    else:
        provider = TileProvider('https://example.test/{z}/{x}/{y}.png', 'Example', 'Aufnahmeort',
                                'https://example.test/license') if kind == 'custom_location' else None
        server = LocationServer((48.1, 11.5), provider=provider)
    try:
        with urlopen(server.url + 'i18n.js', timeout=5) as response:
            data = response.read().decode()
            assert 'javascript' in response.headers['Content-Type']
        assert '"language": "en"' in data and 'New project' in data
        assert str(project) not in data and '48.1' not in data
        with urlopen(server.url, timeout=5) as response:
            assert 'src="i18n.js"' in response.read().decode()
        if kind != 'atlas':
            with urlopen(server.url + 'config', timeout=5) as response:
                settings = json.load(response)
            expected = 'Aufnahmeort' if kind == 'custom_location' else '© OpenStreetMap contributors'
            assert settings['attribution'] == expected
    finally:
        server.close()
