from pathlib import Path

from atlas import desktop


def test_windows_default_image_viewer(monkeypatch):
    calls = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: calls.append(path), raising=False)
    monkeypatch.setattr(desktop.os, "name", "nt")
    path = Path("D:/Fotos ü/bild mit Leerzeichen.png")
    desktop.open_original(path)
    assert calls == [str(path)]


def test_windows_explorer_receives_arguments_without_shell(monkeypatch):
    calls = []
    monkeypatch.setattr(desktop.subprocess, "Popen", lambda args: calls.append(args))
    monkeypatch.setattr(desktop.os, "name", "nt")
    path = Path("D:/Fotos ü/bild mit Leerzeichen.png")
    desktop.reveal_original(path)
    assert calls == [["explorer.exe", "/select,", str(path)]]
