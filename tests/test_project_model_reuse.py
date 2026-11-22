from pathlib import Path
from types import SimpleNamespace, MethodType

import pytest

from atlas import desktop
from atlas.embedding import MODEL_ID, MODEL_REVISION, resolve_checkpoint


def legacy_weights(root):
    path = root / ("models--" + MODEL_ID.replace("/", "--")) / "snapshots" / MODEL_REVISION / "model.safetensors"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"synthetic weights for cache lookup only")
    return path


def test_switch_projects_reuses_downloaded_weights_offline(tmp_path, monkeypatch):
    import huggingface_hub
    monkeypatch.setenv("BILDERATLAS_MODEL_CACHE", str(tmp_path / "shared-models"))
    first, second = tmp_path / "project-a/models", tmp_path / "project-b/models"
    original = legacy_weights(first)
    sdk = huggingface_hub.hf_hub_download

    def offline_only(*args, **kwargs):
        assert kwargs["local_files_only"], "Project switch must not download again"
        return sdk(*args, **kwargs)

    monkeypatch.setattr(huggingface_hub, "hf_hub_download", offline_only)
    resolve_checkpoint(first)
    reused = resolve_checkpoint(second)
    assert Path(reused).read_bytes() == original.read_bytes()
    assert original.exists(), "Legacy project must remain unchanged"


class _Text:
    def __init__(self):
        self.text = ""

    def setText(self, value):
        self.text = value

    def setToolTip(self, value):
        pass


class _WindowHarness:
    """Use the real project-switch controller with inert UI/HTTP adapters."""

    def __getattr__(self, name):
        method = getattr(desktop.Window, name)
        return MethodType(method, self)


def test_project_switch_keeps_loaded_encoder(tmp_path, monkeypatch):
    class Server:
        url = "http://127.0.0.1:12345/local-test/"
        def __init__(self, project):
            pass
        def close(self):
            pass
    monkeypatch.setattr(desktop, "MapServer", Server)
    encoder = object()
    window = _WindowHarness()
    window.worker = window.server = None
    window.encoder_cache = ("siglip", "auto", encoder)
    window.project_label = _Text()
    window.status = _Text()
    window.download_button = _Text()
    window.roots_list = SimpleNamespace(clear=lambda: None, addItems=lambda items: None)
    window.model = SimpleNamespace(setCurrentIndex=lambda index: None, currentData=lambda: "siglip")
    window.device = SimpleNamespace(currentData=lambda: "auto")
    window.page, window.requests = SimpleNamespace(), SimpleNamespace()
    window.web = SimpleNamespace(setUrl=lambda url: None)
    window.load_project(tmp_path / "project-a")
    window.load_project(tmp_path / "project-b")
    assert window.encoder_cache == ("siglip", "auto", encoder)
    window.events = SimpleNamespace(progress=SimpleNamespace(emit=lambda value: None),
                                    metrics=SimpleNamespace(emit=lambda value: None))
    monkeypatch.setattr(desktop, "SiglipEncoder", lambda *args, **kwargs: pytest.fail("Model reinitialized after project switch"))
    assert window.get_encoder("siglip", "auto") is encoder
    window.get_encoder("color", "auto")
    assert window.get_encoder("siglip", "auto") is encoder


def test_shared_weights_survive_without_old_project_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("BILDERATLAS_MODEL_CACHE", str(tmp_path / "shared-models"))
    source = legacy_weights(tmp_path / "project-a/models")
    expected = source.read_bytes()
    resolve_checkpoint(tmp_path / "project-a/models")
    assert source.read_bytes() == expected
    source.unlink()  # Remove only the generated test file, not an actual project.
    assert Path(resolve_checkpoint(tmp_path / "project-b/models")).read_bytes() == expected


def test_cancelled_migration_keeps_source_and_publishes_no_partial_file(tmp_path, monkeypatch):
    import threading
    from atlas.model_store import adopt_checkpoint, snapshot_checkpoint, ModelLoadCancelled

    shared = tmp_path / "shared-models"
    monkeypatch.setenv("BILDERATLAS_MODEL_CACHE", str(shared))
    source = legacy_weights(tmp_path / "old/models")
    expected = source.read_bytes()
    stop = threading.Event()
    with pytest.raises(ModelLoadCancelled):
        adopt_checkpoint(source, cancel=stop.is_set, metrics=lambda update: stop.set())
    assert source.read_bytes() == expected
    assert not snapshot_checkpoint(shared).exists()
    assert not list(shared.rglob("*.tmp"))
