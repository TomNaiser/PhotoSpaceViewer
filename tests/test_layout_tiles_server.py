import io
import json
import math
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pytest
from PIL import Image

from atlas.catalog import Catalog
from scripts.verification_support import SyntheticEncoder
from atlas.imaging import load_rgb
from atlas.layout import _free_cell, _reference
from atlas.pipeline import run
from atlas.server import MapServer
from atlas.tiles import ImageLRU, TileRenderer, manifest


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_small_collections(tmp_path, count):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    for i in range(count):
        Image.new("RGB", (60 + i, 90), (i*60, 50, 180)).save(source / f"{i}.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    report = run(project, SyntheticEncoder())
    assert report["total"]["mapped"] == count
    with Catalog(project, readonly=True) as catalog:
        rows = list(catalog.mapped())
        assert len({(row[1], row[2]) for row in rows}) == count


def test_real_umap_finite_numeric_reference():
    features = np.random.default_rng(42).normal(size=(24, 12)).astype(np.float32)
    first = _reference(features)
    second = _reference(features)
    assert np.isfinite(first[1]).all()
    np.testing.assert_allclose(first[1], second[1], rtol=0, atol=0)


def test_identical_vectors_and_many_collisions():
    reference = _reference(np.ones((8, 12), dtype=np.float32))
    assert np.isfinite(reference[1]).all()
    occupied, cursors = set(), {}
    for _ in range(10_000):
        cell = _free_cell(np.zeros(2), occupied, cursors)
        assert cell not in occupied
        occupied.add(cell)
    assert len(occupied) == 10_000


@pytest.fixture
def tiled(tmp_path):
    source, project = tmp_path / "originals", tmp_path / "project"
    source.mkdir()
    yy, xx = np.mgrid[:512, :512]
    pixels = np.stack((xx % 256, yy % 256, (xx+yy) % 256), axis=-1).astype(np.uint8)
    Image.fromarray(pixels).save(source / "pixels.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project, SyntheticEncoder())
    return project, pixels


def test_native_tile_contains_actual_original_pixels(tiled):
    project, pixels = tiled
    with Catalog(project, readonly=True) as catalog:
        info = manifest(catalog)
    assert info["nativeScale"] == 2
    data = TileRenderer(project).render(info["revision"], info["maxLevel"], 1, 1)
    actual = np.array(Image.open(io.BytesIO(data)))
    np.testing.assert_array_equal(actual, pixels[:256, :256])


def test_exif_orientation_matches_native_tiles(tmp_path):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    image = Image.new("RGB", (512, 256), (15, 40, 60))
    exif = Image.Exif(); exif[274] = 6
    image.save(source / "rotated.jpg", exif=exif)
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project, SyntheticEncoder())
    with Catalog(project, readonly=True) as catalog:
        row = catalog.db.execute("SELECT width,height FROM images").fetchone()
        assert tuple(row) == (256, 512)
        info = manifest(catalog)
    renderer = TileRenderer(project)
    data = renderer.render(info["revision"], info["maxLevel"], 1, 1)
    expected = np.asarray(load_rgb(source / "rotated.jpg"))[50, 50]
    np.testing.assert_array_equal(np.asarray(Image.open(io.BytesIO(data)))[50, 50], expected)


def test_memory_and_disk_budgets(tiled):
    project, _ = tiled
    lru = ImageLRU(300)
    for i in range(20):
        lru.get(i, lambda: Image.new("RGB", (10, 10)))
    assert lru.bytes <= 300 and len(lru.items) == 1
    renderer = TileRenderer(project, disk_budget=500)
    for i in range(3):
        (renderer.directory / f"test{i}.png").write_bytes(b"x"*300)
    renderer.prune()
    assert sum(p.stat().st_size for p in renderer.directory.glob("*.png")) <= 500


def test_http_manifest_tiles_hit_and_no_path_escape(tiled):
    project, _ = tiled
    server = MapServer(project)
    try:
        info = json.load(urlopen(server.url + "manifest"))
        assert info["mapped"] == 1
        html = urlopen(server.url).read()
        assert b"openseadragon" in html
        tile = urlopen(server.url + f"tile/{info['revision']}/{info['maxLevel']}/1/1.png").read()
        assert tile.startswith(b"\x89PNG")
        hit = json.load(urlopen(server.url + "hit?x=10&y=10"))
        assert hit["path"].endswith("pixels.png")
        for path in ("../atlas.sqlite", "bad-token/manifest"):
            url = server.url + path if path.startswith("..") else f"http://127.0.0.1:{server.port}/{path}"
            with pytest.raises(HTTPError) as error:
                urlopen(url)
            assert error.value.code == 404
        with pytest.raises(HTTPError) as error:
            urlopen(server.url + "hit?x=nan&y=0")
        assert error.value.code == 400
        with pytest.raises(HTTPError):
            urlopen(server.url + f"tile/{info['revision']}/999/0/0.png")
    finally:
        server.close()


def test_cell_bounds_fit_portrait_and_landscape(tmp_path):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    Image.new("RGB", (100, 300)).save(source / "portrait.png")
    Image.new("RGB", (300, 100)).save(source / "landscape.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project, SyntheticEncoder())
    with Catalog(project, readonly=True) as catalog:
        for row in catalog.db.execute("SELECT x0,x1,y0,y1 FROM bounds"):
            assert row[1] - row[0] <= 256.01
            assert row[3] - row[2] <= 256.01


def test_transparent_image_composites_on_map_background(tmp_path):
    path = tmp_path / "transparent.png"
    image = Image.new("RGBA", (2, 1), (255, 255, 255, 0))
    image.putpixel((1, 0), (240, 30, 70, 255))
    image.save(path)
    actual = load_rgb(path)
    assert actual.getpixel((0, 0)) == (16, 23, 32)
    assert actual.getpixel((1, 0)) == (240, 30, 70)


def test_small_original_uses_lossless_pixels_at_highest_level(tmp_path):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    yy, xx = np.mgrid[:64, :64]
    pixels = np.stack((xx*3, yy*3, (xx+yy)*2), axis=-1).astype(np.uint8)
    Image.fromarray(pixels).save(source / "small.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project, SyntheticEncoder())
    with Catalog(project, readonly=True) as catalog:
        info = manifest(catalog)
    data = TileRenderer(project).render(info["revision"], info["maxLevel"], 0, 0)
    actual = np.asarray(Image.open(io.BytesIO(data)))[128:256, 128:256]
    expected = np.repeat(np.repeat(pixels[:32, :32], 4, axis=0), 4, axis=1)
    np.testing.assert_array_equal(actual, expected)
