from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow
import pytest
from types import SimpleNamespace

from atlas import i18n, text_search
from atlas.text_search_ui import TextSearchDock
from atlas.search_filter import SearchScoreCache


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panel(app, tmp_path, monkeypatch):
    original_language = i18n.language()
    monkeypatch.setattr(text_search, 'available', lambda: True)
    monkeypatch.setattr(text_search, 'weights_available', lambda: True)
    window = QMainWindow()
    window.project = tmp_path
    window.text_encoder_cache = None
    window.busy = lambda: False
    window.cancel = lambda: None
    window.focus_search_result = lambda image_id: None
    window.image_action = lambda image_id, action: None
    window.jobs = []
    window.start_job = window.jobs.append
    dock = TextSearchDock(window)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    window.resize(420, 600)
    window.show()
    app.processEvents()
    yield dock
    window.close()
    i18n.configure(original_language)


def results(query='first', count=100):
    return {'query':query, 'scanned':count, 'invalid':0,
        'hits':[{'id':index+1,'path':f'C:/generated/image-{index:03}.png',
                 'thumb':None,'score':.8123-index*.01} for index in range(count)]}


def scroll_to_last(panel, app):
    panel.results.setCurrentRow(panel.results.count()-1)
    panel.results.scrollToBottom()
    app.processEvents()
    bar = panel.results.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() > 0


def test_replacing_results_resets_scroll_and_selection(panel, app):
    panel.auto_threshold.setChecked(False)
    panel.show_results(results())
    app.processEvents()
    scroll_to_last(panel, app)
    panel.show_results(results('second'))
    app.processEvents()
    assert panel.results.verticalScrollBar().value() == 0
    assert panel.results.currentRow() == -1
    assert 'second' in panel.summary.toolTip()


def test_new_search_scrolls_to_top_before_work_starts(panel, app):
    panel.auto_threshold.setChecked(False)
    panel.show_results(results())
    app.processEvents()
    scroll_to_last(panel, app)
    panel.query.setText('Hund im Schnee')
    panel.start_search()
    app.processEvents()
    assert panel.window.jobs == ['text_search']
    assert panel.results.verticalScrollBar().value() == 0


def test_arrow_keys_preview_selected_results_and_enter_opens_original(panel, app):
    from PySide6.QtTest import QTest
    previews, actions = [], []
    panel.window.focus_search_result = previews.append
    panel.window.image_action = lambda image_id, action: actions.append((image_id, action))
    panel.auto_threshold.setChecked(False)
    panel.threshold.setValue(-1)
    panel.show_results(results(count=3))
    panel.results.setFocus()
    panel.results.setCurrentRow(0)
    for key in (Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Up):
        QTest.keyClick(panel.results, key)
    assert previews == [2, 3, 2]
    assert panel.results.currentRow() == 1
    QTest.keyClick(panel.results, Qt.Key.Key_Return)
    assert actions == [(2, 'open')]
    assert panel.results.hasFocus()


def test_arrow_navigation_scrolls_and_ignores_an_empty_list(panel, app):
    from PySide6.QtTest import QTest
    previews = []
    panel.window.focus_search_result = previews.append
    panel.auto_threshold.setChecked(False)
    panel.threshold.setValue(-1)
    panel.show_results(results())
    panel.results.setFocus()
    panel.results.setCurrentRow(0)
    for _ in range(40):
        QTest.keyClick(panel.results, Qt.Key.Key_Down)
    assert previews[-1] == 41
    assert panel.results.verticalScrollBar().value() > 0
    panel.clear_results()
    previews.clear()
    QTest.keyClick(panel.results, Qt.Key.Key_Down)
    QTest.keyClick(panel.results, Qt.Key.Key_Up)
    assert previews == []


@pytest.mark.parametrize('language,score', [('de','0,8123'),('en','0.8123')])
def test_each_hit_displays_its_actual_localized_similarity(panel, app, language, score):
    i18n.configure(language)
    panel.auto_threshold.setChecked(False)
    panel.threshold.setValue(-1)
    panel.show_results(results(count=100))
    app.processEvents()
    first = panel.results.item(0)
    assert score in first.text() and score in first.toolTip()
    assert '%' not in first.text()
    assert first.data(Qt.ItemDataRole.UserRole) == 1
    last = panel.results.item(99)
    assert ('-0,1777' if language=='de' else '-0.1777') in last.text()


def test_threshold_changes_use_cached_scores_and_can_restore_results(panel, app):
    panel.show_results(results())
    panel.threshold.setValue(.8)
    assert panel.results.count()==2
    panel.threshold.setValue(-1)
    assert panel.results.count()==100
    assert panel.window.jobs==[], 'Changing the threshold must not run the encoder again'


def test_map_filter_counts_all_matches_beyond_the_display_limit_and_clears(panel, app):
    cache=SearchScoreCache()
    scores={index+1:round(.9-index*.001,4) for index in range(250)}
    token=cache.put(scores)
    panel.window.server=SimpleNamespace(search_scores=cache)
    requests=[]
    panel.window.apply_search_filter=lambda *args,**kwargs: requests.append((args,kwargs))
    found=results()
    for hit in found['hits']:
        hit['score']=scores[hit['id']]
    found.update(score_set=token,scanned=250)
    panel.show_results(found)
    panel.only_hits.setChecked(True)
    panel.threshold.setValue(.8)
    assert panel.results.count()==100 and '101' in panel.summary.text()
    assert requests[-1][0]==(token,.8,True)
    panel.threshold.setValue(.85)
    assert panel.results.count()==51
    panel.only_hits.setChecked(False)
    assert requests[-1][0]==(token,.85,False)
    panel.clear_results()
    assert panel.last_result is None and not panel.only_hits.isChecked()
    assert not panel.only_hits.isEnabled()


def test_auto_uses_whole_collection_recomputes_and_allows_manual_override(panel, app):
    cache=SearchScoreCache()
    panel.window.server=SimpleNamespace(search_scores=cache)
    requests=[]
    panel.window.apply_search_filter=lambda *args,**kwargs: requests.append(args)
    # The best 100 alone cannot reveal the clearly separated background.
    scores={index:.8 if index<=150 else .1 for index in range(1,1001)}
    found=results()
    for hit in found['hits']:
        hit['score']=scores[hit['id']]
    found.update(score_set=cache.put(scores),scanned=1000)
    panel.show_results(found)
    assert panel.auto_threshold.isChecked()
    assert .1 < panel.threshold.value() < .8
    assert panel.results.count()==100 and '150' in panel.summary.text()
    panel.only_hits.setChecked(True)
    assert requests[-1]==(found['score_set'],panel.threshold.value(),True)
    panel.threshold.setValue(.9)
    assert not panel.auto_threshold.isChecked() and panel.results.count()==0
    panel.show_results(found)
    assert panel.threshold.value()==.9, 'Explicit manual mode survives another search'
    panel.auto_threshold.setChecked(True)
    assert panel.results.count()==100
    # A new phrase gets its own cutoff, including negative similarities.
    other=results('other')
    for hit in other['hits']:
        hit['score']=-.1
    other.update(score_set=cache.put({index:-.1 if index<=150 else -.8 for index in range(1,1001)}),scanned=1000)
    panel.show_results(other)
    assert -.8 < panel.threshold.value() < -.1
    assert requests[-1]==(other['score_set'],panel.threshold.value(),True)
    assert panel.window.jobs==[]


def test_ready_panel_has_compact_summary_and_tooltip_help(panel, app):
    panel.show_results(results())
    assert panel.state.isHidden()
    assert len(panel.summary.text()) < 45 and '\n' not in panel.summary.text()
    assert 'first' in panel.summary.toolTip()
    assert panel.results.toolTip() and panel.query.toolTip()


@pytest.mark.parametrize('size', [(160, 80), (80, 160), (120, 80), (160, 120), (100, 100), (800, 40), (40, 800)])
def test_result_thumbnail_preserves_source_aspect_ratio(panel, app, size):
    import numpy as np
    from PySide6.QtGui import QImage, QColor
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor(10, 240, 20))
    path = panel.window.project/'thumbnail.png'
    assert image.save(str(path))
    found = results(count=1)
    panel.window.setStyleSheet('QListWidget { background:#111b25; border:1px solid #334454; border-radius:4px; padding:7px; }')
    found['hits'][0]['thumb'] = path.name
    panel.auto_threshold.setChecked(False)
    panel.threshold.setValue(-1)
    panel.show_results(found)
    app.processEvents()
    rendered = panel.results.viewport().grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    pixels = np.frombuffer(rendered.constBits(), dtype=np.uint8).reshape(rendered.height(), rendered.bytesPerLine())
    pixels = pixels[:, :rendered.width()*4].reshape(rendered.height(), rendered.width(), 4)
    yy, xx = np.where((pixels[:, :, 1]>220) & (pixels[:, :, 0]<30) & (pixels[:, :, 2]<40))
    assert len(xx), 'The actual list delegate must paint the thumbnail'
    painted_width, painted_height = xx.max()-xx.min()+1, yy.max()-yy.min()+1
    # Allow one device pixel of raster rounding, including thin panoramas.
    error = abs(painted_width*size[1]-painted_height*size[0])/max(size)
    assert error <= 1, (size, painted_width, painted_height)


def test_image_results_work_without_text_extension_and_show_reference(panel, app, monkeypatch):
    monkeypatch.setattr(text_search, 'available', lambda: False)
    monkeypatch.setattr(text_search, 'weights_available', lambda: False)
    panel.begin_image_search(500, 'reference <photo>.png')
    assert not panel.reference_label.isHidden()
    assert 'reference <photo>.png' in panel.reference_label.text()
    assert panel.reference_label.textFormat() == Qt.TextFormat.PlainText
    assert not panel.search.isEnabled()
    found = results('reference <photo>.png')
    found['reference_id'] = 500
    panel.auto_threshold.setChecked(False)
    panel.threshold.setValue(-1)
    panel.show_results(found)
    assert panel.results.count() == 100
    assert panel.image_reference == 500
    assert 'ohne Textmodell' in panel.state.text()
    panel.show_results(results('new text query'))
    assert panel.reference_label.isHidden() and panel.image_reference is None
    panel.clear_results()
    assert panel.reference_label.isHidden() and panel.image_reference is None
