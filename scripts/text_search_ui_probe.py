"""Real Qt/WebChannel search controls with synthetic vectors, no model download."""
import json
import os
from pathlib import Path
import socket
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from atlas import desktop, i18n, text_search
from atlas.catalog import Catalog
from atlas.embedding import ColorEncoder, MODEL_KEY
from atlas.pipeline import run
from atlas.free_layout import prepare_free_view
from atlas.folder_layout import prepare_folder_view
from atlas.recent_projects import RecentProjects

root = Path('.atlas-work/text-ui').resolve()
desktop.RecentProjects = lambda: RecentProjects(root / 'recent-projects.ini')
source, project = root / 'generated', root / 'project'
source.mkdir(parents=True, exist_ok=True)
for index in range(6):
    Image.new('RGB', (180,120), (30+index*35, 80, 200-index*20)).save(source / f'Bild ü {index}.png')
with Catalog(project) as c:
    c.add_root(source)
run(project, ColorEncoder(), rebuild=True)
prepare_free_view(project)
prepare_folder_view(project)
with Catalog(project) as c:
    rows = c.db.execute('SELECT id FROM images ORDER BY id').fetchall()
    for row in rows:
        vector = np.zeros(768, dtype=np.float32)
        vector[row['id'] % 2] = 1
        c.db.execute('UPDATE images SET model=?,vector=? WHERE id=?', (MODEL_KEY,vector.tobytes(),row['id']))
    c.set_meta('model', MODEL_KEY)
    c.db.commit()
    geometry = c.db.execute('SELECT id,x,y FROM images ORDER BY id').fetchall()
    before = [tuple(row) for row in geometry]

real_connect = socket.socket.connect
def local_only(sock, address):
    if isinstance(address,tuple) and address[0] not in ('127.0.0.1','::1','localhost'):
        raise AssertionError('External network request during UI probe')
    return real_connect(sock,address)
socket.socket.connect = local_only
calls, opened = [], []
class Encoder:
    device = 'cpu'
    def __init__(self, **options):
        assert options['download'] is False
        calls.append('load')
    def encode(self, query, cancel):
        assert not cancel()
        vector = np.zeros(768,dtype=np.float32)
        vector[0],vector[2] = .8,.6
        return vector
desktop.TextEncoderProcess = Encoder
text_search.weights_available = lambda: True
text_search.available = lambda: True
desktop.open_original = lambda path: opened.append(str(path))

app = QApplication.instance() or QApplication([])
def wait_for(predicate, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if predicate():
            return
        QTest.qWait(20)
    raise AssertionError('Timed out waiting for Qt state')

def javascript(window, expression):
    result = []
    window.page.runJavaScript(expression, result.append)
    wait_for(lambda: bool(result))
    return result[0]

report = {'scope': 'real Qt/WebChannel controls; fake text encoder and generated vectors; not a semantic quality test', 'languages': {}}
for language in ('de','en'):
    i18n.configure(language)
    i18n.configure_qt(app)
    window = desktop.Window(project)
    window.show()
    app.processEvents()
    assert window.search_dock.isHidden()
    assert window.search_dock.query.isVisible(), 'Search phrase must be visible without opening a panel'
    assert window.search_dock.query.parentWidget() is window.sidebar.widget()
    assert window.analysis_options.isHidden() and window.log.isHidden()
    assert window.cancel_button.isHidden() and window.progress.isHidden()
    # Model preparation is a separate action, while the color demo needs none.
    original_weights = desktop.weights_available
    desktop.weights_available = lambda *args: False
    window.set_view_mode('similarity')
    window.refresh_view_controls()
    assert window.download_button.isVisible() and not window.update_button.isEnabled()
    window.analysis_options_toggle.click()
    assert window.analysis_options.isVisible()
    window.model.setCurrentIndex(1)
    assert window.update_button.isEnabled() and window.download_button.isHidden()
    window.model.setCurrentIndex(0)
    assert not window.update_button.isEnabled() and window.download_button.isVisible()
    window.analysis_options_toggle.click()
    desktop.weights_available = original_weights
    window.refresh_view_controls()
    wait_for(lambda: javascript(window, 'Boolean(window.focusAtlasBounds && viewer && viewer.world.getItemCount())'))
    panel = window.search_dock
    panel.query.setText('Hund im Schnee' if language == 'de' else 'dog in the snow')
    panel.query.setFocus()
    QTest.keyClick(panel.query, Qt.Key.Key_Return)
    wait_for(lambda: not window.busy() and panel.results.count() == 3)
    assert panel.auto_threshold.isChecked() and .39 < panel.threshold.value() < .41
    assert panel.state.isHidden() and len(panel.summary.text()) < 45
    assert not panel.isHidden(), 'Searching from the sidebar must open the results'
    QTest.qWait(100)
    wait_for(lambda: panel.results.isEnabled())
    assert panel.results.item(0).data(Qt.ItemDataRole.UserRole) == 2
    assert ('Treffer' if language=='de' else 'results') in panel.summary.text()
    viewport_before=json.loads(javascript(window,'JSON.stringify([viewer.viewport.getCenter().x,viewer.viewport.getCenter().y,viewer.viewport.getZoom()])'))
    panel.threshold.setValue(.5)
    assert not panel.auto_threshold.isChecked()
    assert panel.results.count()==3
    panel.only_hits.setChecked(True)
    wait_for(lambda: javascript(window,'Boolean(info && info.searchActive && info.mapped===3 && viewer && viewer.world.getItemCount())'))
    viewport_after=json.loads(javascript(window,'JSON.stringify([viewer.viewport.getCenter().x,viewer.viewport.getCenter().y,viewer.viewport.getZoom()])'))
    np.testing.assert_allclose(viewport_before,viewport_after,atol=1e-8)
    panel.threshold.setValue(.9)
    assert panel.results.count()==0
    wait_for(lambda: javascript(window,'Boolean(info && info.searchActive && info.mapped===0 && !viewer)'))
    panel.threshold.setValue(.5)
    wait_for(lambda: javascript(window,'Boolean(info && info.searchActive && info.mapped===3 && viewer && viewer.world.getItemCount())'))
    panel.only_hits.setChecked(False)
    wait_for(lambda: javascript(window,'Boolean(info && !info.searchActive && info.mapped===6 && viewer && viewer.world.getItemCount())'))
    panel.only_hits.setChecked(True)
    for mode in ('similarity','free','folders'):
        window.set_view_mode(mode)
        wait_for(lambda: javascript(window, f'Boolean(info && info.view === {json.dumps(mode)} && info.searchActive && info.mapped===3 && viewer && viewer.world.getItemCount())'))
        assert javascript(window,'Boolean(info.searchActive && info.mapped===3)')
        window.focus_search_result(2)
        assert javascript(window, 'Boolean(viewer && viewer.viewport)')
    # A selected global search result must also reveal an image hidden by time.
    javascript(window, "timelineInitialized=true;timelineFilter={enabled:true,start:'2099-01-01T00:00:00',end:'2099-01-02T00:00:00',include_unknown:false};reloadAtlas();true")
    wait_for(lambda: javascript(window, 'Boolean(info && info.dateFilter.enabled && !viewer)'))
    window.focus_search_result(2)
    wait_for(lambda: javascript(window, 'Boolean(!timelineFilter.enabled && viewer && viewer.world.getItemCount())'))
    panel.results.itemActivated.emit(panel.results.item(0))
    assert opened
    window.set_view_mode('similarity')
    wait_for(lambda: javascript(window, 'Boolean(info && info.view === "similarity" && viewer && viewer.world.getItemCount())'))
    window.sidebar.verticalScrollBar().setValue(0)
    QTest.qWait(500)
    window.repaint()
    window.sidebar.widget().repaint()
    panel.auto_threshold.setChecked(True)
    assert .39 < panel.threshold.value() < .41
    wait_for(lambda: javascript(window, 'Boolean(info && info.searchActive && info.mapped===3 && viewer && viewer.world.getItemCount())'))
    QTest.qWait(100)
    window.grab().save(str(root / f'{language}.png'))
    window.sidebar.grab().save(str(root / f'{language}-sidebar.png'))
    loaded = window.text_encoder_cache
    window.load_project(root / ('empty-' + language))
    assert window.text_encoder_cache is loaded and panel.results.count() == 0
    assert not panel.only_hits.isChecked()
    # Optional packages absent: viewer remains usable and installation is offered.
    text_search.available = lambda: False
    panel.refresh()
    assert panel.install.isEnabled() and not panel.search.isEnabled() and not panel.setup.isEnabled()
    assert panel.setup_shortcut.isVisible()
    text_search.available = lambda: True
    panel.refresh()
    window.load_project(project)
    window.search_dock.show()
    report['languages'][language] = {'passed':True,'model_loads':len(calls),'missing_extra':True,'views':3,'date_filter_reveal':True}
    window.close()
    app.processEvents()
with Catalog(project,readonly=True) as c:
    assert [tuple(row) for row in c.db.execute('SELECT id,x,y FROM images ORDER BY id')] == before
report['passed'] = True
(root / 'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2),flush=True)
