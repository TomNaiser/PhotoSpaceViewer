import hashlib
import shutil
import threading
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace

import numpy as np
import pytest
from filelock import FileLock, Timeout
from PIL import Image

from atlas.catalog import Catalog, separated
from scripts.verification_support import SyntheticEncoder
from atlas.pipeline import run, scan


def photo(path, color=(90, 140, 200), size=(96, 64)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)
    return path


def snapshot(directory):
    return {str(p.relative_to(directory)): (p.stat().st_size, p.stat().st_mtime_ns,
            hashlib.sha256(p.read_bytes()).hexdigest()) for p in directory.rglob("*") if p.is_file()}


@pytest.fixture
def atlas(tmp_path):
    source, project = tmp_path / "Fotos ü", tmp_path / "project"
    source.mkdir()
    with Catalog(project) as catalog:
        catalog.add_root(source)
    return source, project


def test_recursive_unicode_corrupt_and_source_unchanged(atlas):
    source, project = atlas
    photo(source / "eins" / "ä.png")
    photo(source / "zwei" / "ä.png", (220, 40, 80))
    (source / "defekt.jpg").write_bytes(b"not an image")
    (source / "ignoriert.txt").write_text("ignore")
    before = snapshot(source)
    report = run(project, SyntheticEncoder())
    assert report["encoded"] == 2 and report["failed"] == 1
    assert report["total"]["mapped"] == 2
    assert snapshot(source) == before
    with Catalog(project, readonly=True) as catalog:
        rows = catalog.db.execute("SELECT path,error FROM images ORDER BY path").fetchall()
        assert len(rows) == 3
        assert sum(bool(row[1]) for row in rows) == 1


def test_resume_reuse_change_delete_and_add_stable(atlas):
    source, project = atlas
    a = photo(source / "a.png")
    b = photo(source / "b.png", (250, 100, 50))
    run(project, SyntheticEncoder())
    with Catalog(project) as catalog:
        old = {row[0]: tuple(row[1:]) for row in catalog.db.execute("SELECT path,id,x,y FROM images")}
    assert run(project, SyntheticEncoder())["reused"] == 2
    photo(a, (30, 180, 30), (128, 100))
    b.unlink()
    photo(source / "neu" / "c.png", (40, 40, 210))
    report = run(project, SyntheticEncoder())
    assert report["encoded"] == 2 and report["scan"]["removed"] == 1
    with Catalog(project) as catalog:
        current = catalog.db.execute("SELECT id,x,y FROM images WHERE path=?", (str(a.resolve()).lower(),)).fetchone()
        # Windows canonicalization is case-insensitive; POSIX is not.
        if current is None:
            current = catalog.db.execute("SELECT id,x,y FROM images WHERE path=?", (str(a.resolve()),)).fetchone()
        assert tuple(current) == old[next(path for path in old if Path(path).name == "a.png")]
        assert catalog.summary()["mapped"] == 2
        assert catalog.db.execute("SELECT count(*) FROM bounds").fetchone()[0] == 2


def test_add_source_preserves_all_existing_positions(atlas, tmp_path):
    source, project = atlas
    photo(source / "a.png")
    run(project, SyntheticEncoder())
    with Catalog(project) as catalog:
        old = tuple(catalog.db.execute("SELECT id,x,y FROM images").fetchone())
        second = tmp_path / "Weitere Fotos"
        photo(second / "x.png", (200, 40, 60))
        catalog.add_root(second)
    assert run(project, SyntheticEncoder())["encoded"] == 1
    with Catalog(project) as catalog:
        assert tuple(catalog.db.execute("SELECT id,x,y FROM images WHERE id=?", (old[0],)).fetchone()) == old
        assert len(catalog.roots()) == 2


@pytest.mark.parametrize("kind", ["same", "nested-project", "nested-source"])
def test_source_project_overlap_rejected(tmp_path, kind):
    source = tmp_path / "source"
    project = source if kind == "same" else source / "cache" if kind == "nested-project" else tmp_path
    with pytest.raises(ValueError):
        separated(source, project)


def test_overlapping_roots_are_coalesced(tmp_path):
    source, project = tmp_path / "photos", tmp_path / "cache"
    photo(source / "sub" / "a.png")
    with Catalog(project) as catalog:
        catalog.add_root(source / "sub")
        catalog.add_root(source)
        catalog.add_root(source / "sub")
        assert len(catalog.roots()) == 1
    assert run(project, SyntheticEncoder())["encoded"] == 1


def test_cancelled_scan_never_marks_unseen_files_deleted(atlas):
    source, project = atlas
    for name in ("a.png", "b.png"):
        photo(source / name)
    run(project, SyntheticEncoder())
    with Catalog(project) as catalog:
        calls = 0
        def cancel():
            nonlocal calls
            calls += 1
            return calls > 2
        result = scan(catalog, cancel)
        assert result["cancelled"]
        assert catalog.summary()["total"] == 2


def test_offline_root_keeps_catalog_entries(atlas):
    source, project = atlas
    photo(source / "a.png")
    run(project, SyntheticEncoder())
    source.rename(source.with_name("offline"))
    report = run(project, SyntheticEncoder())
    assert report["scan"]["errors"]
    assert report["total"]["mapped"] == 1


@pytest.mark.parametrize("root,separator,outside", [
    ("D:\\", "\\", "E:\\other.jpg"),
    ("\\\\server\\photos\\", "\\", "\\\\server\\photos-other\\other.jpg"),
    ("D:\\Photos", "\\", "D:\\Photos-other\\other.jpg"),
    ("/", "/", None),
    ("/photos", "/", "/photos-other/other.jpg"),
])
def test_scan_deactivates_missing_files_under_root(tmp_path, monkeypatch, root, separator, outside):
    import atlas.pipeline as pipeline

    class AvailableRoot:
        def __str__(self):
            return root

        def is_dir(self):
            return True

    source = AvailableRoot()
    path_type = PureWindowsPath if separator == "\\" else PurePosixPath
    missing = [str(path_type(root) / "missing.jpg"),
               str(path_type(root) / "Unterordner" / "gelöscht ü.png")]
    present = str(path_type(root) / "present.jpg")

    def walk(path, **kwargs):
        assert path is source
        return iter(())

    # Virtual filesystem availability only; exercise the real scan and SQLite
    # reconciliation without scanning a real drive or contacting a UNC share.
    monkeypatch.setattr(pipeline, "os", SimpleNamespace(sep=separator, walk=walk))
    monkeypatch.setattr(pipeline, "separated", lambda *_: None)
    monkeypatch.setattr(pipeline, "reparse", lambda _: False)
    monkeypatch.setattr(pipeline.uuid, "uuid4", lambda: SimpleNamespace(hex="current-scan"))
    with Catalog(tmp_path / "project") as catalog:
        monkeypatch.setattr(catalog, "roots", lambda: [source])
        records = [(missing[0], None), (missing[1], "previous-scan"), (present, "current-scan")]
        if outside:
            records.append((outside, None))
        catalog.db.executemany("INSERT INTO images(path,size,mtime,seen) VALUES (?,1,1,?)", records)
        catalog.db.commit()
        report = scan(catalog)
        assert report["removed"] == 2
        states = dict(catalog.db.execute("SELECT path,active FROM images"))
        assert all(states[path] == 0 for path in missing)
        assert states[present] == 1
        if outside:
            assert states[outside] == 1


def test_cancelled_embedding_can_resume_without_reencoding(atlas):
    source, project = atlas
    for i in range(3):
        photo(source / f"{i}.png", (i*60, 100, 150))
    cancel = threading.Event()
    def progress(message):
        if message.startswith("Bildanalyse"):
            cancel.set()
    report = run(project, SyntheticEncoder(), cancel.is_set, progress, batch_size=1)
    assert report["cancelled"] and report["encoded"] == 1
    resumed = run(project, SyntheticEncoder())
    assert resumed["encoded"] == 2 and resumed["reused"] == 1
    assert resumed["total"]["mapped"] == 3


def test_model_change_requires_explicit_rebuild(atlas):
    source, project = atlas
    photo(source / "a.png")
    run(project, SyntheticEncoder())
    encoder = SyntheticEncoder()
    encoder.key = "other-test-model"
    with pytest.raises(ValueError, match="Anderes Bildmodell"):
        run(project, encoder)
    assert run(project, encoder, rebuild=True)["encoded"] == 1


def test_two_importers_excluded(atlas):
    _, project = atlas
    with FileLock(str(project / "import.lock")):
        with pytest.raises(Timeout):
            run(project, SyntheticEncoder())


def test_symlinks_skipped_when_platform_permits(atlas, tmp_path):
    source, project = atlas
    target = photo(tmp_path / "outside" / "a.png")
    try:
        (source / "link.png").symlink_to(target)
    except OSError:
        pytest.skip("Windows-Symlinkrechte fehlen")
    assert run(project, SyntheticEncoder())["encoded"] == 0


def test_changed_during_read_is_retried(atlas, monkeypatch):
    import atlas.pipeline as pipeline
    source, project = atlas
    path = photo(source / "a.png")
    original = pipeline.fingerprint
    def change(path):
        digest = original(path)
        photo(path, (240, 20, 40), (123, 65))
        return digest
    monkeypatch.setattr(pipeline, "fingerprint", change)
    assert run(project, SyntheticEncoder())["failed"] == 1
    monkeypatch.setattr(pipeline, "fingerprint", original)
    assert run(project, SyntheticEncoder())["encoded"] == 1


def test_reappearing_file_keeps_reserved_cell(atlas):
    source, project = atlas
    path = photo(source / "a.png")
    data = path.read_bytes()
    run(project, SyntheticEncoder())
    with Catalog(project) as catalog:
        previous = tuple(catalog.db.execute("SELECT x,y FROM images").fetchone())
    path.unlink()
    photo(source / "new.png")
    run(project, SyntheticEncoder())
    path.write_bytes(data)
    run(project, SyntheticEncoder())
    with Catalog(project) as catalog:
        coordinates = [tuple(row) for row in catalog.db.execute("SELECT x,y FROM images WHERE active=1")]
        assert len(coordinates) == len(set(coordinates)) == 2
        assert previous in coordinates


def test_parallel_duplicate_thumbnails_are_atomic(atlas):
    source, project = atlas
    for i in range(12):
        photo(source / f"{i}.png")
    report = run(project, SyntheticEncoder())
    assert report["encoded"] == 12 and report["failed"] == 0
    assert len(list((project / "thumbs").glob("*.jpg"))) == 1
    assert not list((project / "thumbs").glob("*.tmp"))


def test_completed_duplicate_thumbnail_is_not_replaced_while_read(tmp_path):
    from atlas.imaging import thumbnail
    image=Image.new("RGB",(32,32),(30,130,180))
    target=tmp_path/"thumbnail.jpg"
    thumbnail(image,target)
    before=target.stat().st_mtime_ns
    with target.open("rb") as reader:
        thumbnail(image,target)
        assert reader.read()
    assert target.stat().st_mtime_ns==before


def test_large_image_limit_is_per_file(atlas, monkeypatch):
    import atlas.imaging as imaging
    source, project = atlas
    photo(source / "small.png", size=(2, 2))
    photo(source / "large.png", size=(10, 10))
    monkeypatch.setattr(imaging, "MAX_PIXELS", 50)
    report = run(project, SyntheticEncoder())
    assert report["encoded"] == 1 and report["failed"] == 1


@pytest.mark.parametrize("extension", ["png", "jpg", "webp", "avif", "heic", "gif", "tiff", "bmp"])
def test_supported_formats(atlas, extension):
    source, project = atlas
    if extension == "heic":
        from atlas.heic import available
        if not available():
            pytest.skip('HEIC reader is installed separately by the user')
        # The application ships a decoder, so use our pre-generated image.
        shutil.copyfile(Path(__file__).parent / "fixtures" / "synthetic.heic", source / "format.heic")
    else:
        photo(source / f"format.{extension}", size=(64, 80))
    report = run(project, SyntheticEncoder())
    assert report["encoded"] == 1 and report["failed"] == 0
