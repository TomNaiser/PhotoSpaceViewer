import numpy as np
from PIL import Image
import pytest

from atlas import map_metadata as mm
from atlas.catalog import Catalog
from atlas.embedding import MODEL_KEY
from atlas.free_layout import prepare_free_view, current
from atlas.layout import _interpolator
from atlas.layout_settings import normalize, DEFAULTS
from atlas.pipeline import run
from atlas.text_search import similar_images


def picture(path, date='2024:01:01 12:00:00', gps=True, color='red'):
    exif = Image.Exif()
    if date:
        exif[0x8769] = {36867: date}
    if gps:
        exif[0x8825] = {1: 'N', 2: (48, 0, 0), 3: 'E', 4: (11, 0, 0)}
    Image.new('RGB', (24, 20), color).save(path, exif=exif)


def features(image=(1, 0), day=0, gps=(0, 0)):
    return np.array([*image, int(day is not None), day or 0, int(gps is not None),
                     *(np.radians(gps) if gps else (0, 0))], dtype=np.float32)


def test_distances_are_weighted_bounded_and_handle_dateline_and_missing_data():
    settings = normalize({'time_weight': 100, 'location_weight': 100})
    metric = mm.metric(mm.specification(settings, 0), 2)
    a = features(day=0, gps=(0, 179.99))
    close = features(day=.01, gps=(0, -179.99))
    far = features(day=10, gps=(0, 0))
    assert 0 <= metric(a, close) < metric(a, far) <= 1
    assert metric(a, close) == pytest.approx(metric(close, a))
    assert metric(a, a) == 0
    # Missing GPS/time contribute neither a false Null Island nor a fake date.
    unknown = features(image=(0, 1), day=None, gps=None)
    assert metric(a, unknown) == pytest.approx(np.sqrt(.5))
    assert np.isfinite(metric(features(gps=(90, 0)), features(gps=(-90, 180))))


def test_only_valid_exif_is_indexed_and_bad_time_does_not_hide_gps(tmp_path, monkeypatch):
    source, project = tmp_path/'photos', tmp_path/'project'
    source.mkdir()
    for name, date, gps in [('valid', '2024:01:01 12:00:00', True),
                            ('unknown', None, False), ('bad-date', 'bad-date', True)]:
        picture(source/(name+'.png'), date, gps)
    settings = normalize({'time_weight': 100, 'location_weight': 100})
    with Catalog(project) as c:
        for path in sorted(source.glob('*.png')):
            stat = path.stat()
            c.db.execute('INSERT INTO images(path,size,mtime) VALUES (?,?,?)',
                         (str(path), stat.st_size, stat.st_mtime_ns))
        c.db.commit()
        mm.prepare(c, settings)
        rows = c.db.execute('SELECT i.id,d.captured,g.latitude FROM images i '
            'LEFT JOIN image_dates d ON d.id=i.id LEFT JOIN image_locations g ON g.id=i.id ORDER BY i.id').fetchall()
        assert rows[0]['captured'] is None and rows[0]['latitude'] == 48
        assert rows[1]['captured'] is None and rows[1]['latitude'] is None
        assert rows[2]['captured'] == '2024-01-01T12:00:00'
        block, origin = mm.values(c, [r['id'] for r in rows])
        assert np.isfinite(block).all() and origin > 0
        assert list(block[:, 0]) == [0, 0, 1] and list(block[:, 2]) == [1, 0, 1]
        monkeypatch.setattr(mm.Image, 'open', lambda *_: pytest.fail('Read disabled metadata'))
        mm.prepare(c, DEFAULTS)


class ConstantEncoder:
    key = MODEL_KEY
    device = 'cpu'
    def encode(self, images):
        result = np.zeros((len(images), 768), dtype=np.float32)
        result[:, 0] = 1
        return result


def test_metadata_layout_reuses_vectors_and_frozen_reference_when_appending(tmp_path):
    source, project = tmp_path/'photos', tmp_path/'project'
    source.mkdir()
    for i in range(8):
        picture(source/f'{i}.png', '2024:01:01 12:00:00' if i<4 else '2024:03:01 12:00:00', color=(i*25, 0, 0))
    with Catalog(project) as c:
        c.add_root(source)
    report = run(project, ConstantEncoder())
    assert report['encoded'] == 8 and report['failed'] == 0, report
    before_search = similar_images(project, 1)
    with Catalog(project, readonly=True) as c:
        vectors = dict(c.db.execute('SELECT id,vector FROM images'))
    settings = normalize({'time_weight': 60, 'location_weight': 40, 'neighbors': 3})
    stop = False
    def metadata_read(update):
        nonlocal stop
        if update.stage == 'map_metadata' and update.completed:
            stop = True
    with Catalog(project, readonly=True) as c:
        old_grid = [tuple(r) for r in c.db.execute('SELECT id,x,y FROM images ORDER BY id')]
    result = prepare_free_view(project, settings=settings, cancel=lambda: stop, metrics=metadata_read)
    assert result['cancelled']
    with Catalog(project, readonly=True) as c:
        assert [tuple(r) for r in c.db.execute('SELECT id,x,y FROM images ORDER BY id')] == old_grid
        assert normalize(c.meta('layout_settings')) == DEFAULTS
    prepare_free_view(project, settings=settings)
    with Catalog(project, readonly=True) as c:
        assert current(c)
        assert dict(c.db.execute('SELECT id,vector FROM images')) == vectors
        grid = dict((r[0], (r[1], r[2])) for r in c.db.execute('SELECT id,x,y FROM images'))
        assert all(x is not None and y is not None for x, y in grid.values()), grid
        free = list(c.db.execute('SELECT id,x,y FROM free_positions ORDER BY id'))
        with np.load(project/c.meta('reference'), allow_pickle=False) as ref:
            spec = ref['map_metadata'].copy()
        assert c.meta('projection')['umap']['metric'] == 'image-time-location-v1'
    assert similar_images(project, 1) == before_search
    picture(source/'new.png', '2024:01:01 15:00:00')
    run(project, ConstantEncoder())
    prepare_free_view(project)
    with Catalog(project, readonly=True) as c:
        for image_id, x, y in c.db.execute('SELECT id,x,y FROM images WHERE id<=8'):
            assert (x, y) == grid[image_id]
        assert [tuple(r) for r in c.db.execute('SELECT id,x,y FROM free_positions WHERE id<=8 ORDER BY id')] == [tuple(r) for r in free]
        with np.load(project/c.meta('reference'), allow_pickle=False) as ref:
            np.testing.assert_array_equal(ref['map_metadata'], spec)


@pytest.mark.parametrize('count', [8, 65])
def test_both_interpolation_paths_use_the_same_metadata_metric(count):
    rng = np.random.default_rng(42)
    data = rng.normal(size=(count, 7)).astype(np.float32)
    data[:, 2] = 1
    data[:, 4] = 0
    metric = mm.metric(mm.specification(normalize({'time_weight': 80}), 0), 2)
    coords = rng.normal(size=(count, 2)).astype(np.float32)
    interpolate = _interpolator(data, coords, metric)
    result = interpolate(data[:3])
    assert result.shape == (3, 2) and np.isfinite(result).all()
    np.testing.assert_allclose(result, coords[:3], atol=1e-3)


@pytest.mark.parametrize('key,value', [('time_weight', -1), ('location_weight', 101),
    ('time_window_hours', 0), ('location_range_km', .01), ('time_weight', True)])
def test_bad_metadata_settings_are_rejected(key, value):
    with pytest.raises(ValueError):
        normalize({key: value})


def test_metadata_read_resumes_after_cancel_and_invalidates_stale_entries(tmp_path, monkeypatch):
    settings = normalize({'time_weight': 50, 'location_weight': 50})
    source = tmp_path/'Fotos ü'
    source.mkdir()
    with Catalog(tmp_path/'project') as c:
        for i in range(3):
            path = source/f'{i}.png'
            picture(path)
            stat = path.stat()
            c.db.execute('INSERT INTO images(path,size,mtime) VALUES (?,?,?)',
                         (str(path), stat.st_size, stat.st_mtime_ns))
        c.db.commit()
        original_open = mm.Image.open
        reads = []
        def tracked_open(path):
            reads.append(path)
            return original_open(path)
        monkeypatch.setattr(mm.Image, 'open', tracked_open)
        updates = []
        mm.prepare(c, settings, cancel=lambda: len(reads) == 1, metrics=updates.append)
        assert c.db.execute('SELECT count(*) FROM image_locations').fetchone()[0] == 1
        assert updates[-1].completed == 1
        mm.prepare(c, settings)
        assert len(reads) == 3
        block, _ = mm.values(c, [1, 2, 3])
        assert (block[:, (0, 2)] == 1).all()
        c.db.execute('UPDATE images SET mtime=mtime+1 WHERE id=1')
        c.db.commit()
        block, _ = mm.values(c, [1])
        assert not block.any()
        mm.prepare(c, settings)
        assert c.db.execute('SELECT error FROM image_locations WHERE id=1').fetchone()[0]
        assert not mm.values(c, [1])[0].any()
