import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from atlas.embedding import resolve_checkpoint, ModelLoadCancelled


@pytest.fixture(autouse=True)
def isolated_shared_model_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("BILDERATLAS_MODEL_CACHE", str(tmp_path / "shared-models"))


def test_cached_weights_never_request_network_even_on_setup(tmp_path, monkeypatch):
    import huggingface_hub
    calls, messages = [], []
    def download(*args, **kwargs):
        calls.append(kwargs["local_files_only"])
        assert kwargs["local_files_only"], "Cached model must stay offline"
        return str(tmp_path / "model.safetensors")
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    resolve_checkpoint(tmp_path, download=True, progress=messages.append)
    assert calls == [True]
    assert any("lokal" in message.lower() for message in messages)
    assert not any("herunterladen" in message.lower() for message in messages)


def test_missing_model_needs_explicit_download(tmp_path, monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    def download(*args, **kwargs):
        assert kwargs["local_files_only"]
        raise LocalEntryNotFoundError("Missing test weights")
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    with pytest.raises(RuntimeError, match="Bildmodell herunterladen"):
        resolve_checkpoint(tmp_path)


def test_download_reports_real_byte_progress(tmp_path, monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    messages = []
    def download(*args, **kwargs):
        if kwargs["local_files_only"]:
            raise LocalEntryNotFoundError("Missing test weights")
        with kwargs["tqdm_class"](total=8*1024**2, disable=True) as progress:
            progress.update(4*1024**2)
            progress.update(4*1024**2)
        return str(tmp_path / "model.safetensors")
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    resolve_checkpoint(tmp_path, download=True, progress=messages.append)
    assert any("100 %" in message and "8,0" in message for message in messages)


def test_download_can_be_cancelled_between_chunks(tmp_path, monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    stop = threading.Event()
    def download(*args, **kwargs):
        if kwargs["local_files_only"]:
            raise LocalEntryNotFoundError("Missing test weights")
        with kwargs["tqdm_class"](total=8*1024**2, disable=True) as progress:
            progress.update(4*1024**2)
            stop.set()
            progress.update(4*1024**2)
        pytest.fail("Download continued after cancellation")
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    with pytest.raises(ModelLoadCancelled):
        resolve_checkpoint(tmp_path, download=True, cancel=stop.is_set)


@pytest.mark.parametrize("abort", [False, True])
def test_real_sdk_http_progress_and_cancellation(tmp_path, monkeypatch, abort):
    """Exercise the real SDK's HTTP/chunk seam against a loopback fixture."""
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    from huggingface_hub.file_download import http_get

    size = 24 * 1024**2
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            try:
                for _ in range(24):
                    self.wfile.write(b"x" * 1024**2)
                    self.wfile.flush()
                    time.sleep(.04)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stop, messages = threading.Event(), []
    target = tmp_path / "fixture.incomplete"

    def progress(message):
        messages.append(message)
        if abort and " %" in message and "(0 %)" not in message and "(100 %)" not in message:
            stop.set()

    def download(*args, **kwargs):
        if kwargs["local_files_only"]:
            raise LocalEntryNotFoundError("Missing test weights")
        with target.open("wb") as stream:
            http_get(f"http://127.0.0.1:{server.server_address[1]}/fixture", stream,
                     expected_size=size, tqdm_class=kwargs["tqdm_class"], _nb_retries=0)
        return str(target)

    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    try:
        if abort:
            with pytest.raises(ModelLoadCancelled):
                resolve_checkpoint(tmp_path, download=True, progress=progress, cancel=stop.is_set)
            assert 0 < target.stat().st_size < size
        else:
            resolve_checkpoint(tmp_path, download=True, progress=progress)
            assert target.stat().st_size == size
            assert any("100 %" in message for message in messages)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
