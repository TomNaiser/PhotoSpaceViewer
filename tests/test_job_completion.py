import json
import threading
import time

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from atlas import desktop


def test_view_controls_recover_when_finished_signal_precedes_thread_exit(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setattr(desktop, 'weights_available', lambda *args: False)
    app = QApplication.instance() or QApplication([])
    window = desktop.Window()
    release = threading.Event()
    window.active_job = 'text_download'
    window.job_started = window.phase_started = time.monotonic()

    def work():
        window.events.finished.emit(json.dumps({'message': 'Completed test job'}), '')
        release.wait(3)

    window.worker = threading.Thread(target=work)
    try:
        window.worker.start()
        QTest.qWait(120)
        assert window.busy()
        release.set()
        window.worker.join(timeout=1)
        assert not window.busy()
        QTest.qWait(120)
        assert all(button.isEnabled() for button in window.view_buttons.values())
        assert not window.progress_timer.isActive()
    finally:
        release.set()
        window.worker.join(timeout=1)
        window.close()
        app.processEvents()


def test_obsolete_tile_failure_cannot_mark_new_view_as_failed(tmp_path, monkeypatch):
    from PIL import Image
    from atlas.catalog import Catalog
    from atlas.free_layout import prepare_free_view
    from atlas.pipeline import run
    from scripts.verification_support import SyntheticEncoder

    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path / 'settings'))
    source, project = tmp_path / 'images', tmp_path / 'project'
    source.mkdir()
    Image.new('RGB', (32, 24), 'red').save(source / 'generated.png')
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project, SyntheticEncoder())
    prepare_free_view(project)
    with Catalog(project) as catalog:
        catalog.set_meta('view_mode', 'free')
        catalog.db.commit()
    app = QApplication.instance() or QApplication([])
    window = desktop.Window(project)
    window.show()

    def javascript(script):
        values = []
        window.page.runJavaScript(script, values.append)
        deadline = time.monotonic() + 5
        while not values and time.monotonic() < deadline:
            QTest.qWait(10)
        assert values, 'JavaScript callback timed out'
        return values[0]

    def wait_for_view(view):
        deadline = time.monotonic() + 8
        script = ("typeof viewer!=='undefined' && !!viewer && viewer.world.getItemCount()>0 "
                  f"&& info.view==='{view}'")
        while time.monotonic() < deadline:
            if javascript(script):
                return
            QTest.qWait(25)
        raise AssertionError('View did not load')

    try:
        wait_for_view('free')
        javascript("window.previousFailure=viewer.getHandler('tile-load-failed');"
                   "window.previousViewer=viewer;true")
        window.set_view_mode('similarity')
        wait_for_view('similarity')
        notice = javascript("window.previousFailure(window.previousViewer,{});"
                            "document.getElementById('notice').textContent")
        assert not notice
        current_notice = javascript("viewer.getHandler('tile-load-failed')(viewer,{});"
                                    "document.getElementById('notice').textContent")
        assert current_notice
    finally:
        window.close()
        app.processEvents()
