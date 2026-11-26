"""Native optional search panel; inference is owned by the main job controller."""
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QSizeF, QRectF, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtWidgets import (QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem, QMessageBox, QDoubleSpinBox, QCheckBox,
    QStyledItemDelegate, QStyleOptionViewItem, QStyle)

from . import text_search
from .i18n import tr
from .search_filter import automatic_threshold, validate_threshold

THUMBNAIL_ROLE = int(Qt.ItemDataRole.UserRole) + 1


class SearchResultsList(QListWidget):
    previewRequested = Signal(int)

    def keyPressEvent(self, event):
        super().keyPressEvent(event)
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            item = self.currentItem()
            if item is not None:
                self.previewRequested.emit(item.data(Qt.ItemDataRole.UserRole))


class SearchResultDelegate(QStyledItemDelegate):
    """Paint the complete preview with one aspect-preserving transform, also at fractional DPI."""
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if isinstance(index.data(THUMBNAIL_ROLE), QPixmap):
            # A uniform preview slot keeps filenames aligned for portraits and
            # panoramas without stretching their contents.
            option.decorationSize = self.parent().iconSize()

    def paint(self, painter, option, index):
        pixmap = index.data(THUMBNAIL_ROLE)
        if not isinstance(pixmap, QPixmap) or pixmap.isNull():
            return super().paint(painter, option, index)
        styled = QStyleOptionViewItem(option)
        self.initStyleOption(styled, index)
        style = styled.widget.style()
        box = QRectF(style.subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, styled, styled.widget))
        # Keep the native selection, text layout and decoration space. Only the
        # photo is drawn directly, avoiding QIcon's intermediate integer sizing.
        styled.icon = QIcon()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, styled, painter, styled.widget)
        size = QSizeF(pixmap.size()).scaled(box.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF(box.center().x()-size.width()/2, box.center().y()-size.height()/2,
                        size.width(), size.height())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        painter.restore()


class TextSearchDock(QDockWidget):
    def __init__(self, window):
        super().__init__(tr('Suchtreffer'), window)
        self.window = window
        self.last_result = None
        self.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.LeftDockWidgetArea)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.state = QLabel()
        self.state.setWordWrap(True)
        layout.addWidget(self.state)
        self.install = QPushButton(tr('Installation / Nachinstallation …'))
        self.install.clicked.connect(self.show_installation)
        layout.addWidget(self.install)
        self.setup = QPushButton(tr('Textmodell bereitstellen …'))
        self.setup.clicked.connect(self.prepare_model)
        layout.addWidget(self.setup)
        self.query = QLineEdit()
        self.query.setMinimumHeight(34)
        self.query.setClearButtonEnabled(True)
        self.query.setMaxLength(512)
        self.query.setPlaceholderText(tr('Zum Beispiel: Hund im Schnee'))
        self.query.returnPressed.connect(self.start_search)
        layout.addWidget(self.query)
        row = QHBoxLayout()
        self.search = QPushButton(tr('Bilder suchen'))
        self.search.setObjectName('primary')
        self.search.clicked.connect(self.start_search)
        row.addWidget(self.search)
        self.stop = QPushButton(tr('Abbrechen'))
        self.stop.clicked.connect(window.cancel)
        row.addWidget(self.stop)
        layout.addLayout(row)
        self.image_reference = None
        self.reference_label = QLabel()
        self.reference_label.setTextFormat(Qt.TextFormat.PlainText)
        self.reference_label.setWordWrap(True)
        self.reference_label.hide()
        layout.addWidget(self.reference_label)
        threshold_row = QHBoxLayout()
        threshold_row.addWidget(QLabel(tr('Mindestähnlichkeit')), 1)
        self.auto_threshold = QCheckBox(tr('Auto'))
        self.auto_threshold.setChecked(True)
        self.auto_threshold.setToolTip(tr('Bestimmt die Grenze für jede Suchphrase aus den Ähnlichkeitswerten der gesamten Sammlung. Ein Vorschlag, keine garantierte Treffererkennung.'))
        self.auto_threshold.toggled.connect(self.update_automatic_threshold)
        threshold_row.addWidget(self.auto_threshold)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(-1, 1)
        self.threshold.setDecimals(4)
        self.threshold.setSingleStep(.01)
        self.threshold.setMaximumWidth(110)
        self.threshold.setKeyboardTracking(False)
        self.threshold.setToolTip(tr('Höher: weniger Treffer. Niedriger: mehr Treffer. Eigene Änderungen schalten Auto aus. −1 zeigt alle Bilder.'))
        self.threshold.valueChanged.connect(self.change_threshold)
        threshold_row.addWidget(self.threshold)
        layout.addLayout(threshold_row)
        self.only_hits = QCheckBox(tr('Nur Suchtreffer im Atlas'))
        self.only_hits.setToolTip(tr('Zeigt alle Bilder ab der Mindestähnlichkeit. Die Liste zeigt höchstens die besten 100.'))
        self.only_hits.toggled.connect(self.apply_atlas_filter)
        layout.addWidget(self.only_hits)
        self.summary = QLabel(tr('Suchphrase links eingeben.'))
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.results = SearchResultsList()
        self.results.setToolTip(tr('Klick oder ↑/↓: auf der Karte zeigen. Doppelklick oder Enter: Original öffnen. Rechtsklick: Bildaktionen.\nÄhnlichkeit: −1 bis 1; höher passt besser. Keine Trefferwahrscheinlichkeit.'))
        self.results.setMinimumWidth(260)
        self.results.setIconSize(QSize(88, 68))
        self.results.setItemDelegate(SearchResultDelegate(self.results))
        self.results.itemClicked.connect(lambda item: window.focus_search_result(item.data(Qt.ItemDataRole.UserRole)))
        self.results.previewRequested.connect(lambda image_id: window.focus_search_result(image_id))
        self.results.itemActivated.connect(lambda item: window.image_action(item.data(Qt.ItemDataRole.UserRole), 'open'))
        self.results.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self.context_menu)
        layout.addWidget(self.results, 1)
        self.setWidget(panel)
        self.sidebar_status = QLabel(window)
        self.sidebar_status.setWordWrap(True)
        self.setup_shortcut = QPushButton(tr('Textsuche einrichten …'), window)
        self.setup_shortcut.setObjectName('primary')
        self.setup_shortcut.clicked.connect(self.open_panel)
        self.refresh()

    def open_panel(self):
        self.refresh()
        self.show()
        self.raise_()
        self.query.setFocus()

    def refresh(self):
        busy = self.window.busy()
        installed = text_search.available()
        cached = self.window.text_encoder_cache is not None
        ready = cached or text_search.weights_available()
        if self.image_reference is not None:
            self.state.setText(tr('Bildähnlichkeit funktioniert ohne Textmodell.'))
        elif not installed:
            self.state.setText(tr('Textsuche ist nicht installiert. Der Bildbetrachter funktioniert ohne diese Erweiterung.'))
        elif not ready:
            self.state.setText(tr('Erweiterung installiert. Textmodell noch nicht vorhanden (ca. 1,55 GB Download, einmalig für alle Projekte).'))
        else:
            self.state.setText(tr('Textmodell lokal verfügbar. Suchtexte und Bilder bleiben auf diesem Rechner.'))
        self.state.setVisible(not installed or not ready)
        self.query.setToolTip(tr('Beschreibe ein Motiv – auf Deutsch oder Englisch.') + '\n' +
            (tr('Textmodell lokal verfügbar. Suchtexte und Bilder bleiben auf diesem Rechner.') if ready else self.state.text()))
        if not installed:
            self.sidebar_status.setText(tr('Optionale Textsuche noch nicht installiert.'))
        elif not ready:
            self.sidebar_status.setText(tr('Suchmodell noch nicht eingerichtet.'))
        elif self.window.project is None:
            self.sidebar_status.setText(tr('Projekt öffnen, um Bilder zu suchen.'))
        else:
            self.sidebar_status.setText(tr('Textsuche bereit.'))
        self.sidebar_status.setVisible(not installed or not ready or self.window.project is None)
        self.setup_shortcut.setVisible(not installed or not ready)
        self.setup_shortcut.setEnabled(not busy)
        self.install.setVisible(not installed)
        self.setup.setVisible(installed and not ready)
        self.setup.setText(tr('Textmodell lokal laden') if ready else tr('Textmodell bereitstellen …'))
        self.setup.setEnabled(installed and not busy)
        self.search.setEnabled(installed and ready and self.window.project is not None and not busy)
        self.query.setEnabled(not busy)
        self.results.setEnabled(not busy)
        self.install.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.stop.setVisible(busy)
        self.threshold.setEnabled(not busy and self.last_result is not None)
        self.auto_threshold.setEnabled(not busy)
        self.only_hits.setEnabled(not busy and bool(self.last_result and self.last_result.get('score_set')))

    def show_installation(self):
        box = QMessageBox(self)
        box.setWindowTitle(tr('Optionale Textsuche installieren'))
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(tr('Diesen Befehl in der Konsole ausführen und PhotoSpaceViewer anschließend neu starten:\n\n{p0}\n\nDer Befehl verwendet die Python-Umgebung dieser Anwendung und installiert nur die Bibliotheken. Die Modellgewichte werden separat über »Textmodell bereitstellen« geladen.', p0=text_search.installation_command()))
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.exec()

    def prepare_model(self):
        if not text_search.weights_available():
            if QMessageBox.question(self, tr('Textmodell bereitstellen'),
                    tr('Das optionale Textmodell und der Tokenizer benötigen ca. 1,55 GB Download. Einmalig für alle Projekte herunterladen? Danach ist die Textsuche offline nutzbar.'),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
        self.window.start_job('text_download')

    def start_search(self):
        self.refresh()
        if self.search.isEnabled():
            self.open_panel()
            self.results.scrollToTop()
            self.window.start_job('text_search')

    def begin_image_search(self, image_id, name):
        self.clear_results()
        self.image_reference = image_id
        self.reference_label.setText(tr('Ähnlich zu: {p0}', p0=name))
        self.reference_label.show()
        self.summary.setText(tr('Ähnliche Bilder werden gesucht …'))
        self.show()
        self.raise_()
        self.refresh()

    def clear_results(self, refresh_atlas=True):
        self.last_result = None
        self.image_reference = None
        self.reference_label.hide()
        self.only_hits.blockSignals(True)
        self.only_hits.setChecked(False)
        self.only_hits.blockSignals(False)
        if hasattr(self.window, 'apply_search_filter'):
            self.window.apply_search_filter(None, self.threshold.value(), False, reload=refresh_atlas)
        self.results.clear()
        self.summary.setText(tr('Suchphrase links eingeben.'))
        self.summary.setToolTip('')
        self.refresh()

    def show_results(self, result):
        self.last_result = result
        self.image_reference = result.get('reference_id')
        if self.image_reference is not None:
            self.reference_label.setText(tr('Ähnlich zu: {p0}', p0=result['query']))
        self.reference_label.setVisible(self.image_reference is not None)
        self.update_automatic_threshold()
        self.refresh()

    def update_automatic_threshold(self, *_):
        if self.last_result is None:
            return
        if self.auto_threshold.isChecked():
            result = self.last_result
            if result.get('score_set') and getattr(self.window, 'server', None) is not None:
                minimum = self.window.server.search_scores.filter(result['score_set'], 0).scores.automatic_threshold
            else:
                minimum = automatic_threshold([hit['score'] for hit in result['hits']])
            self.threshold.blockSignals(True)
            self.threshold.setValue(minimum)
            self.threshold.blockSignals(False)
        self.update_threshold()

    def change_threshold(self, *_):
        self.auto_threshold.blockSignals(True)
        self.auto_threshold.setChecked(False)
        self.auto_threshold.blockSignals(False)
        self.update_threshold()

    def update_threshold(self, *_):
        if self.last_result is None:
            return
        minimum = validate_threshold(self.threshold.value())
        result = dict(self.last_result)
        result['hits'] = [hit for hit in result['hits'] if hit['score'] >= minimum]
        result['matched'] = len(result['hits'])
        if result.get('score_set') and getattr(self.window, 'server', None) is not None:
            result['matched'] = self.window.server.search_scores.filter(result['score_set'], minimum).count
        self.display_results(result)
        self.apply_atlas_filter()

    def apply_atlas_filter(self, *_):
        if not hasattr(self.window, 'apply_search_filter'):
            return
        token = self.last_result.get('score_set') if self.last_result else None
        self.window.apply_search_filter(token, self.threshold.value(), self.only_hits.isChecked() and token is not None)

    def display_results(self, result):
        self.results.clear()
        for rank, hit in enumerate(result['hits'], 1):
            score = tr('Ähnlichkeit: {p0:.4f}', p0=hit['score'])
            item = QListWidgetItem(f"{rank}. {Path(hit['path']).name}\n{score}")
            item.setData(Qt.ItemDataRole.UserRole, hit['id'])
            item.setToolTip(hit['path'] + '\n' + score)
            if hit['thumb']:
                path = (self.window.project / hit['thumb']).resolve()
                if path.is_relative_to(self.window.project.resolve()) and path.is_file():
                    pixmap = QPixmap(str(path))
                    if not pixmap.isNull():
                        item.setData(THUMBNAIL_ROLE, pixmap)
                        item.setIcon(QIcon(pixmap))
            self.results.addItem(item)
        # Recalculate the range before resetting it; deferred layout can retain
        # the previous scroll offset when replacing similarly sized result sets.
        self.results.doItemsLayout()
        self.results.scrollToTop()
        self.results.horizontalScrollBar().setValue(0)
        self.summary.setText(tr('{p0:,} Treffer · {p1} angezeigt', p0=result['matched'], p1=len(result['hits'])))
        details = tr('»{p0}« · {p1:,} Bilder durchsucht', p0=result['query'], p1=result['scanned'])
        if result['invalid']:
            details += '\n' + tr('{p0} ungültige Bildvektoren übersprungen.', p0=result['invalid'])
        self.summary.setToolTip(details)

    def context_menu(self, position):
        item = self.results.itemAt(position)
        if item:
            self.window.image_action(item.data(Qt.ItemDataRole.UserRole), 'context')
