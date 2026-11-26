from pathlib import Path
import socket

import pytest
from PIL import Image
from PySide6.QtCore import QUrl

from atlas.catalog import Catalog
from atlas.desktop import LocalRequests
from scripts.verification_support import SyntheticEncoder
from atlas.pipeline import run


def test_viewer_only_accepts_its_exact_loopback_prefix():
    requests = LocalRequests()
    requests.prefix = "http://127.0.0.1:54321/secret/"
    assert requests.allows(QUrl(requests.prefix + "tile/1/2/0/0.png"))
    for url in ("https://example.com/photo.png", "http://localhost:54321/secret/",
                "http://127.0.0.1:54321/other/", "file:///C:/photos/private.jpg"):
        assert not requests.allows(QUrl(url))


def test_offline_pipeline_does_not_connect_anywhere(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Offline pipeline attempted a network connection")
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    Image.new("RGB", (32, 32)).save(source / "local.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    assert run(project, SyntheticEncoder())["encoded"] == 1
