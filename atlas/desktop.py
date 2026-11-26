from __future__ import annotations
from .i18n import tr

import json
import os
import subprocess
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot, Qt
from PySide6.QtGui import QAction, QActionGroup, QCursor, QDesktopServices
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QButtonGroup, QComboBox, QDockWidget,QDoubleSpinBox,QFormLayout,QSpinBox,QFileDialog, QHBoxLayout, QLabel,QLineEdit,
    QListWidget, QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget, QScrollArea, QToolButton)

from . import __author__, __version__
from .catalog import Catalog
from .embedding import SiglipEncoder, ModelLoadCancelled
from .pipeline import run, run_folder_import
from .server import MapServer
from .progress import PhaseProgress
from .model_store import weights_available
from .folder_layout import current as folder_layout_current, prepare_folder_view
from .free_layout import current as free_layout_current,prepare_free_view
from .layout_settings import DEFAULTS,read as read_settings,normalize
from .recent_projects import RecentProjects
from .timeline import DateFilter,prepare_dates
from .photo_metadata import PhotoMetadata,read_metadata,display_capture
from .exif_dialog import ExifDialog
from .location_map import LocationMapDialog
from . import heic
from . import i18n
from . import text_search
from .text_search_ui import TextSearchDock
from .text_process import TextEncoderProcess


def open_original(path):
    if os.name == "nt":
        os.startfile(str(path))
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def reveal_original(path):
    if os.name == "nt":
        subprocess.Popen(["explorer.exe", "/select,", str(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))


class LocalPage(QWebEnginePage):
    def __init__(self, profile, parent):
        super().__init__(profile, parent)
        self.allowed = None

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        if url.toString() == "about:blank":
            return True
        if self.allowed is None and url.scheme() == "data":
            return True
        return self.allowed is not None and url.toString().startswith(self.allowed)

    def javaScriptConsoleMessage(self, level, message, line, source):
        # Useful in smoke tests; paths/images never leave the local process.
        if "Error" in str(level):
            if self.allowed:
                message=message.replace(self.allowed,tr('[lokaler Kartenserver]/'))
                source=source.replace(self.allowed,tr('[lokaler Kartenserver]/'))
            print(f"Viewer: {message} ({source}:{line})", flush=True)


class LocalRequests(QWebEngineUrlRequestInterceptor):
    """The map renderer may access its own loopback server, never the Internet."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.prefix = None

    def allows(self, url):
        if url.scheme() in ("about", "data", "blob"):
            return True
        return self.prefix is not None and url.toString().startswith(self.prefix)

    def interceptRequest(self, info):
        if not self.allows(info.requestUrl()):
            info.block(True)


class Bridge(QObject):
    fullscreenChanged = Signal(bool)
    timelineProgress = Signal(int,int)
    timelineReady = Signal()

    def __init__(self, window):
        super().__init__(window)
        self.window = window

    @Slot(int, str)
    def imageAction(self, image_id, action):
        self.window.image_action(image_id, action)

    @Slot()
    def toggleFullscreen(self):
        self.window.fullscreen_action.toggle()

    @Slot()
    def exitFullscreen(self):
        self.window.fullscreen_action.setChecked(False)

    @Slot(result=bool)
    def isFullscreen(self):
        return self.window.fullscreen_action.isChecked()

    @Slot()
    def prepareTimeline(self):
        self.window.start_job('dates')

    @Slot()
    def cancelTimeline(self):
        if self.window.busy() and self.window.current_progress and self.window.current_progress.stage=='dates':
            self.window.cancel()

    @Slot(bool)
    def setTimelineVisibility(self,visible):
        self.window.timeline_toggle.setChecked(visible)

    @Slot(str,result=bool)
    def setTimelineFilter(self,payload):
        if self.window.project is None:
            return False
        try:
            value=DateFilter.from_values(json.loads(payload)).values()
            with Catalog(self.window.project) as c:
                c.set_meta('timeline_filter',value);c.db.commit()
            return True
        except (ValueError,TypeError):
            return False


class Events(QObject):
    progress = Signal(str)
    metrics = Signal(object)
    finished = Signal(str, str)
    metadata_ready = Signal(int,object)


class Window(QMainWindow):
    def __init__(self, project=None):
        super().__init__()
        self.setWindowTitle(tr('PhotoSpaceViewer · lokale Bilderkarte'))
        self.resize(1420, 900)
        self.project = None
        self.server = None
        self.worker = None
        self.cancel_event = threading.Event()
        self.closing = False
        self.events = Events(self)
        self.events.progress.connect(self.on_progress)
        self.events.metrics.connect(self.on_metrics)
        self.events.finished.connect(self.on_finished)
        self.events.metadata_ready.connect(self.on_metadata_ready)
        self.metadata_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='atlas-metadata')
        self.metadata_future=None
        self.metadata_closed=False
        self.metadata_sequence=0
        self.metadata_menu=None
        self.metadata_menu_request=0
        self.metadata_menu_fields=None
        self.exif_dialog=None
        self.location_dialog=None
        self.metadata_dialog_request=0
        self.encoder_cache = None
        self.text_encoder_cache = None
        self.image_search_id = None
        self.view_mode = "similarity"
        self.recent_projects = RecentProjects()
        self.job_started = None
        self.phase_started = None
        self.current_progress = None
        self.progress_timer = QTimer(self)
        self.progress_timer.setInterval(500)
        self.progress_timer.timeout.connect(self.refresh_progress)
        self.job_completion_timer = QTimer(self)
        self.job_completion_timer.setInterval(25)
        self.job_completion_timer.timeout.connect(self.restore_job_controls)
        self.web = QWebEngineView(self)
        self.profile = QWebEngineProfile(self)
        self.profile.setHttpAcceptLanguage(i18n.LANGUAGES[i18n.language()]['locale'])
        self.profile.setHttpCacheMaximumSize(64 * 1024**2)
        self.requests = LocalRequests(self.profile)
        self.profile.setUrlRequestInterceptor(self.requests)
        self.page = LocalPage(self.profile, self.web)
        self.web.setPage(self.page)
        self.channel = QWebChannel(self.page)
        self.bridge = Bridge(self)
        self.channel.registerObject("native", self.bridge)
        self.page.setWebChannel(self.channel)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        side = QWidget()
        self.sidebar = QScrollArea()
        self.sidebar.setWidgetResizable(True)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar.setWidget(side)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(20, 22, 20, 20)
        title = QLabel("PhotoSpaceViewer")
        title.setObjectName("title")
        title.setToolTip(tr('Deine Bilder. Dein Kartenraum.'))
        layout.addWidget(title)
        project_row = QHBoxLayout()
        new_button = QPushButton(tr('Neues Projekt'))
        new_button.clicked.connect(self.new_project)
        open_button = QPushButton(tr('Öffnen …'))
        self.open_menu = QMenu(open_button)
        self.open_menu.setToolTipsVisible(True)
        self.open_menu.aboutToShow.connect(self.refresh_open_menu)
        open_button.setMenu(self.open_menu)
        self.open_button = open_button
        project_row.addWidget(new_button)
        project_row.addWidget(open_button)
        layout.addLayout(project_row)
        self.project_label = QLabel(tr('Noch kein Projekt geöffnet'))
        self.project_label.setWordWrap(True)
        layout.addWidget(self.project_label)
        layout.addSpacing(18)
        layout.addWidget(QLabel(tr('FOTOORDNER')))
        self.roots_list = QListWidget()
        self.roots_list.setMinimumHeight(65)
        self.roots_list.setMaximumHeight(100)
        layout.addWidget(self.roots_list)
        self.add_button = QPushButton(tr('+ Ordner hinzufügen …'))
        self.add_button.clicked.connect(self.add_root)
        layout.addWidget(self.add_button)
        layout.addSpacing(18)
        self.mapping_title = QLabel(tr('BILDER ANORDNEN'))
        self.mapping_title.setObjectName('section-title')
        layout.addWidget(self.mapping_title)
        self.download_button = QPushButton(tr('Bildmodell herunterladen …'))
        self.download_button.setObjectName('primary')
        self.download_button.setToolTip(tr('Lädt das Bildmodell einmalig für alle Projekte. Bilder bleiben lokal.'))
        self.download_button.clicked.connect(lambda: self.start_job("download"))
        layout.addWidget(self.download_button)
        self.update_button = QPushButton(tr('Bilderkarte aktualisieren'))
        self.update_button.setObjectName("primary")
        self.update_button.setToolTip(tr('Neue und geänderte Bilder analysieren und auf der Karte anordnen.'))
        self.update_button.clicked.connect(lambda: self.start_job("update"))
        layout.addWidget(self.update_button)
        self.analysis_options_toggle = QToolButton()
        self.analysis_options_toggle.setText(tr('Bildanalyse-Einstellungen'))
        self.analysis_options_toggle.setCheckable(True)
        self.analysis_options_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.analysis_options_toggle.setArrowType(Qt.ArrowType.RightArrow)
        layout.addWidget(self.analysis_options_toggle)
        self.analysis_options = QWidget()
        options = QVBoxLayout(self.analysis_options)
        options.setContentsMargins(0, 4, 0, 4)
        options.addWidget(QLabel(tr('Bildmodell: SigLIP 2')))
        options.addWidget(QLabel(tr('Berechnung')))
        self.device = QComboBox()
        self.device.addItem(tr('Automatisch (GPU / CPU)'), "auto")
        self.device.addItem(tr('Nur Prozessor'), "cpu")
        self.device.setToolTip(tr('Automatisch: verwendet wenn möglich die Grafikkarte, sonst den Prozessor.'))
        options.addWidget(self.device)
        self.rebuild_button = QPushButton(tr('Karte neu anordnen …'))
        self.rebuild_button.setToolTip(tr('Ähnlichkeitskarten aus gespeicherten Merkmalen neu berechnen; keine erneute Bildanalyse und kein Modellladen.'))
        self.rebuild_button.clicked.connect(self.rebuild)
        options.addWidget(self.rebuild_button)
        layout.addWidget(self.analysis_options)
        self.analysis_options.hide()
        self.analysis_options_toggle.toggled.connect(self.analysis_options.setVisible)
        self.analysis_options_toggle.toggled.connect(lambda checked: self.analysis_options_toggle.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow))
        layout.addSpacing(14)
        search_title = QLabel(tr('BILDER SUCHEN'))
        search_title.setObjectName('section-title')
        search_title.setToolTip(tr('Beschreibe ein Motiv – auf Deutsch oder Englisch.'))
        layout.addWidget(search_title)
        self.search_dock = TextSearchDock(self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.search_dock)
        self.search_dock.hide()
        # The phrase belongs beside the daily actions, not in a hidden panel.
        layout.addWidget(self.search_dock.sidebar_status)
        layout.addWidget(self.search_dock.query)
        layout.addWidget(self.search_dock.search)
        layout.addWidget(self.search_dock.setup_shortcut)
        layout.addSpacing(12)
        self.cancel_button = QPushButton(tr('Abbrechen'))
        self.cancel_button.clicked.connect(self.cancel)
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        layout.addWidget(self.cancel_button)
        self.phase_label = QLabel(tr('Fortschritt'))
        self.phase_label.setWordWrap(True)
        layout.addWidget(self.phase_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat(tr('Bereit'))
        self.progress.setFixedHeight(22)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.progress_details = QLabel("")
        self.progress_details.setWordWrap(True)
        self.progress_details.hide()
        layout.addWidget(self.progress_details)
        self.status = QLabel(tr('Projekt auswählen, dann Fotoordner ergänzen.'))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(300)
        self.log.setMinimumHeight(90)
        self.log.setMaximumHeight(140)
        self.log_toggle = QToolButton()
        self.log_toggle.setText(tr('Aktivitätsverlauf'))
        self.log_toggle.setCheckable(True)
        self.log_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.log_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.log_toggle.toggled.connect(self.log.setVisible)
        self.log_toggle.toggled.connect(lambda checked: self.log_toggle.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow))
        layout.addWidget(self.log_toggle)
        layout.addWidget(self.log)
        self.log.hide()
        layout.addStretch(1)
        note = QLabel(tr('Alles lokal. Originale bleiben unverändert.'))
        self.note = note
        note.setWordWrap(True)
        note.setObjectName("note")
        layout.addWidget(note)
        splitter = QSplitter()
        self.splitter = splitter
        splitter.addWidget(self.sidebar)
        splitter.addWidget(self.web)
        splitter.setSizes([310, 1110])
        self.sidebar.setMinimumWidth(300)
        self.sidebar.setMaximumWidth(420)
        self.setCentralWidget(splitter)
        toolbar = self.addToolBar(tr('Ansicht'))
        self.view_toolbar = toolbar
        toolbar.setMovable(False)
        def toolbar_group(title):
            group=QWidget()
            column=QVBoxLayout(group)
            column.setContentsMargins(12,7,12,9)
            column.setSpacing(5)
            label=QLabel(title)
            label.setObjectName('toolbar-group-title')
            column.addWidget(label)
            row=QHBoxLayout()
            row.setContentsMargins(0,0,0,0)
            row.setSpacing(4)
            column.addLayout(row)
            toolbar.addWidget(group)
            return row
        view_row=toolbar_group(tr('Kartenansicht'))
        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        self.view_buttons = {}
        for mode,text,help_text in (
            ('similarity',tr('Bildraster'),tr('Ähnliche Bilder liegen nebeneinander auf gleichmäßig angeordneten Bildplätzen.')),
            ('free',tr('Ähnlichkeitskarte'),tr('Ähnliche Bilder bilden Gruppen. Die Anordnung zeigt ihre Nachbarschaften.')),
            ('folders',tr('Ordnerstruktur'),tr('Bilder nach ihren Ordnern und Unterordnern anzeigen. Größere Flächen enthalten mehr Bilder.'))):
            button = QPushButton(text)
            button.setToolTip(help_text)
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False,mode=mode:self.set_view_mode(mode))
            self.view_group.addButton(button)
            view_row.addWidget(button)
            self.view_buttons[mode] = button
        self.view_buttons["similarity"].setChecked(True)
        filter_row=toolbar_group('Filter')
        self.timeline_toggle=QPushButton(tr('Zeitraum'))
        self.timeline_toggle.setCheckable(True)
        self.timeline_toggle.setEnabled(False)
        self.timeline_toggle.setToolTip(tr('Bilder nach ihrem Aufnahmezeitpunkt eingrenzen.'))
        self.timeline_toggle.clicked.connect(lambda: self.page.runJavaScript('window.toggleAtlasTimeline && window.toggleAtlasTimeline()'))
        filter_row.addWidget(self.timeline_toggle)
        self.search_toggle = QPushButton(tr('Suchtreffer'))
        self.search_toggle.setCheckable(True)
        self.search_toggle.toggled.connect(self.search_dock.setVisible)
        self.search_dock.visibilityChanged.connect(self.search_toggle.setChecked)
        filter_row.addWidget(self.search_toggle)
        settings_row=toolbar_group(tr('Einstellungen'))
        self.expert_dock=QDockWidget(tr('Karteneinstellungen'),self)
        self.expert_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea|Qt.DockWidgetArea.LeftDockWidgetArea)
        panel=QWidget()
        form=QFormLayout(panel)
        self.expert_fields={}
        heading=QLabel(tr('Gruppierung der Bilder'))
        heading.setObjectName('settings-section-title')
        form.addRow(heading)
        for key,label,bounds,step in (
            ("neighbors",tr('Vergleichsbilder'),(2,200),1),
            ("min_dist",tr('Auflockerung'),(0.,1.),.05),
            ("spread",tr('Streuung'),(.1,10.),.1),
            ('time_weight',tr('Zeit-Einfluss (%)'),(0,100),10),
            ('time_window_hours',tr('Zeitnähe (Stunden)'),(1,876600),1),
            ('location_weight',tr('Orts-Einfluss (%)'),(0,100),10),
            ('location_range_km',tr('Ortsnähe (km)'),(.1,20000),1),
            ("gap",tr('Bildabstand'),(0,128),4),
            ("scale",tr('Kartenmaßstab'),(.25,8.),.25)):
            if key=='time_weight':
                heading=QLabel(tr('Aufnahmezeit und -ort (optional)'))
                heading.setObjectName('settings-section-title')
                form.addRow(heading)
                hint=QLabel(tr('Nur Kartenanordnung; Suchergebnisse bleiben unverändert.'))
                hint.setWordWrap(True)
                form.addRow(hint)
            elif key=='gap':
                heading=QLabel(tr('Darstellung der Ähnlichkeitskarte'))
                heading.setObjectName('settings-section-title')
                form.addRow(heading)
            field=QSpinBox() if key in ("neighbors","gap") else QDoubleSpinBox()
            field.setRange(*bounds);field.setSingleStep(step)
            field.setValue(DEFAULTS[key])
            field.setToolTip({
                "neighbors":tr('Anzahl ähnlicher Bilder, die für die Gruppierung berücksichtigt werden. Kleine Werte betonen kleine Gruppen, größere Werte breitere Zusammenhänge.'),
                "min_dist":tr('Kleine Werte bilden kompaktere Gruppen. Größere Werte verteilen die Bilder lockerer. Dies ist kein Mindestabstand zwischen den gezeichneten Bildern.'),
                "spread":tr('Bestimmt die Streuung der berechneten Anordnung im Verhältnis zur Auflockerung. Muss mindestens so groß wie die Auflockerung sein.'),
                'time_weight':tr('0: aus. 100: vergleichbarer Einfluss wie Bildinhalt. Fehlende Aufnahmezeiten werden nicht erfunden. Nur die Karte ändert sich.'),
                'time_window_hours':tr('Innerhalb dieses Zeitraums nimmt die Zeitähnlichkeit ab; größere Abstände zählen gleich weit. EXIF-Kamerazeit ohne Zeitzonenumrechnung.'),
                'location_weight':tr('0: aus. 100: vergleichbarer Einfluss wie Bildinhalt. Nur vorhandene GPS-Koordinaten; fehlende Orte erzeugen keinen gemeinsamen Standort.'),
                'location_range_km':tr('Innerhalb dieser Entfernung nimmt die Ortsähnlichkeit ab; größere Entfernungen zählen gleich weit. Kein Internet oder Geocoding nötig.'),
                "gap":tr('Mindestabstand zwischen Bildplätzen. Wächst beim Vergrößern proportional mit. Gilt für die Ähnlichkeitskarte.'),
                "scale":tr('1 entspricht dem automatisch bestimmten Maßstab. Größere Werte lassen mehr Raum zwischen den Bildern und Gruppen. Gilt für die Ähnlichkeitskarte.')
            }[key])
            form.addRow(label,field)
            self.expert_fields[key]=field
        explanation=QLabel(tr('Die Gruppierung gilt für Bildraster und Ähnlichkeitskarte. Bildabstand und Kartenmaßstab verändern nur die Ähnlichkeitskarte.\n\nÄnderungen werden erst mit »Änderungen anwenden« übernommen. Die gespeicherten Bildmerkmale werden wiederverwendet.'))
        explanation.setWordWrap(True);form.addRow(explanation)
        self.defaults_button=QPushButton(tr('Standardwerte wiederherstellen'))
        self.defaults_button.setToolTip(tr('Setzt die Eingabefelder auf die empfohlenen Werte zurück. Anschließend »Änderungen anwenden« wählen.'))
        self.defaults_button.clicked.connect(self.reset_expert_defaults)
        form.addRow(self.defaults_button)
        self.apply_expert_button=QPushButton(tr('Änderungen anwenden'))
        self.apply_expert_button.clicked.connect(self.apply_expert_settings)
        form.addRow(self.apply_expert_button)
        expert_scroll = QScrollArea()
        expert_scroll.setWidgetResizable(True)
        expert_scroll.setWidget(panel)
        self.expert_dock.setWidget(expert_scroll)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,self.expert_dock)
        self.expert_dock.hide()
        self.expert_toggle=QPushButton(tr('Karteneinstellungen'))
        self.expert_toggle.setToolTip(tr('Gruppierung und Abstände für Bildraster und Ähnlichkeitskarte einstellen.'))
        self.expert_toggle.setCheckable(True)
        self.expert_toggle.toggled.connect(self.expert_dock.setVisible)
        self.expert_dock.visibilityChanged.connect(self.expert_toggle.setChecked)
        settings_row.addWidget(self.expert_toggle)
        spacer=QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)
        display_row=toolbar_group(tr('Darstellung'))
        self.fullscreen_state = None
        self.fullscreen_action = QAction(tr('Vollbild (F11)'), self)
        self.fullscreen_action.setCheckable(True)
        self.fullscreen_action.setShortcut("F11")
        self.fullscreen_action.toggled.connect(self.set_atlas_fullscreen)
        self.addAction(self.fullscreen_action)
        self.fullscreen_button=QPushButton(tr('Vollbild (F11)'))
        self.fullscreen_button.setCheckable(True)
        self.fullscreen_button.setToolTip(tr('Karte bildschirmfüllend anzeigen. Mit F11 oder Escape zurückkehren.'))
        self.fullscreen_button.clicked.connect(lambda: self.fullscreen_action.trigger())
        self.fullscreen_action.toggled.connect(self.fullscreen_button.setChecked)
        display_row.addWidget(self.fullscreen_button)
        self.exit_fullscreen_action = QAction(tr('Vollbild verlassen'), self)
        self.exit_fullscreen_action.setShortcut("Esc")
        self.exit_fullscreen_action.setEnabled(False)
        self.exit_fullscreen_action.triggered.connect(lambda: self.fullscreen_action.setChecked(False))
        self.addAction(self.exit_fullscreen_action)
        help_menu = self.menuBar().addMenu(tr('Hilfe'))
        self.heic_action = help_menu.addAction(tr('HEIC-Unterstützung …'))
        self.heic_action.triggered.connect(self.show_heic_help)
        self.text_search_action = help_menu.addAction(tr('Textsuche installieren …'))
        self.text_search_action.triggered.connect(self.search_dock.show_installation)
        help_menu.addSeparator()
        self.about_action = help_menu.addAction(tr('Über PhotoSpaceViewer …'))
        self.about_action.triggered.connect(self.show_about)
        language_menu = self.menuBar().addMenu(tr('Sprache / Language'))
        self.language_group = QActionGroup(self)
        self.language_group.setExclusive(True)
        self.language_actions = {}
        for code, specification in i18n.LANGUAGES.items():
            action = language_menu.addAction(specification['name'])
            action.setCheckable(True)
            action.setChecked(code == i18n.language())
            action.triggered.connect(lambda checked=False, code=code: self.choose_language(code))
            self.language_group.addAction(action)
            self.language_actions[code] = action
        self.setStyleSheet("""
            QMainWindow,QWidget { background:#17212c; color:#dfe8f0; font:12px 'Segoe UI'; }
            QLabel#title { color:#73d7bb; font-size:19px; font-weight:600; padding-bottom:12px; }
            QLabel#note { color:#8fa1b3; font-size:11px; }
            QLabel#toolbar-group-title { color:#9cb0bf; font-size:11px; }
            QLabel#settings-section-title { color:#72d9bf; font-weight:600; padding-top:12px; padding-bottom:5px; }
            QLabel#section-title { color:#72d9bf; font-weight:600; }
            QScrollArea { border:0; }
            QToolButton { border:0; padding:5px 0; text-align:left; color:#9cb0bf; }
            QToolBar { border:0; border-bottom:1px solid #334454; spacing:0; }
            QPushButton { background:#263747; border:1px solid #394c5f; border-radius:5px; padding:9px 7px; }
            QPushButton:hover { background:#334a5d; } QPushButton:disabled { color:#677789; background:#1c2935; }
            QPushButton:checked { border-color:#72d9bf; color:#72d9bf; background:#213e42; }
            QPushButton#primary { background:#6ad3b6; color:#10241e; font-weight:600; border:0; }
            QPushButton#primary:disabled { background:#1c2935; color:#677789; border:1px solid #334454; }
            QComboBox,QListWidget,QPlainTextEdit,QLineEdit { background:#111b25; border:1px solid #334454; border-radius:4px; padding:7px; }
            QLineEdit:focus { border-color:#72d9bf; }
            QComboBox { min-height:22px; } QProgressBar { border:0; background:#273b49; } QProgressBar::chunk { background:#72d9bf; }
            QSplitter::handle { background:#2a3c4b; width:1px; }
        """)
        self.page.setHtml(tr("<body style='background:#101720;color:#dfe8f0;font:20px Segoe UI;padding:100px'><h1>Bilder neu entdecken.</h1><p>Links ein Projekt anlegen oder öffnen.</p></body>"))
        self.device.currentIndexChanged.connect(self.refresh_view_controls)
        if project is not None:
            self.load_project(project)
        else:
            self.refresh_view_controls()

    def choose_language(self, code):
        try:
            i18n.save_language(code)
        except OSError:
            self.language_actions[i18n.language()].setChecked(True)
            QMessageBox.warning(self, tr('Sprache / Language'), tr('Die Spracheinstellung konnte nicht gespeichert werden.'))
            return
        QMessageBox.information(self, tr('Sprache gespeichert'), tr('Die Sprache wird beim nächsten Start übernommen.'))

    def show_about(self):
        vendor = Path(__file__).parent / "web" / "vendor"
        def license_link(filename, label):
            url = QUrl.fromLocalFile(str(vendor / filename)).toString()
            return f'<a href="{url}" style="color:#73d7bb">{label}</a>'
        QMessageBox.about(self, tr('Über PhotoSpaceViewer'),
            tr('<h2>PhotoSpaceViewer</h2><p>Version {p0}<br>Autor: {p1}</p><p>© 2026 Thomas Naiser · ', p0=(__version__), p1=(__author__))
            + license_link("PHOTOSPACEVIEWER_LICENSE.txt", tr('MIT-Lizenz für den eigenen Anwendungscode')) + "</p>"
            +
            tr('<p>Deine Bilder als erkundbare Karte – nach Ähnlichkeit oder Ordnerstruktur.</p><p>Bildanalyse und Speicherung erfolgen lokal. Originale bleiben unverändert.<br>Nur die optionale Straßenkarte benötigt Internetzugriff.</p><p><b>Verwendete Komponenten · Lizenztexte</b><br>')
            + license_link("OPEN_SEADRAGON_LICENSE.txt", "OpenSeadragon · BSD-3-Clause") + "<br>"
            + license_link("LEAFLET_LICENSE.txt", "Leaflet · BSD-2-Clause") + "<br>"
            + license_link("TEXT_SEARCH_LICENSE.txt", tr('Optionale Textsuche · SigLIP 2 / Transformers / Tokenizers · Apache-2.0')) + "<br>"
            + license_link("LGPL-3.0-only.txt", tr('Qt / PySide6 und Qt WebChannel · LGPL-3.0'))
            + tr('<br>HEIC-Unterstützung: optional · separat vom Drittanbieter')
            + tr('<br>Bildmodell: SigLIP 2 · Apache-2.0<br>Straßenkarte: © OpenStreetMap-Mitwirkende · ODbL</p>'))

    def show_heic_help(self):
        box = QMessageBox(self)
        box.setWindowTitle(tr('HEIC-Unterstützung'))
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(tr('HEIC-Unterstützung ist verfügbar.') if heic.available() else tr('HEIC-Unterstützung ist nicht verfügbar.'))
        box.setInformativeText(
            tr('Für HEIC-/HEIF-Fotos wird eine zusätzliche Erweiterung benötigt. Du beziehst und installierst sie selbst direkt beim Drittanbieter. PhotoSpaceViewer liefert keinen Decoder mit und lädt keinen herunter.\n\nBeachte die Lizenz- und Installationshinweise des Anbieters. Installiere die Erweiterung in derselben Python-Umgebung wie PhotoSpaceViewer und starte die Anwendung anschließend neu.\n\nOhne Erweiterung werden neue HEIC-Dateien übersprungen. Andere Bildformate sowie bereits gespeicherte Karten und Vorschaubilder bleiben nutzbar.'))
        provider = box.addButton(tr('Anbieterseite öffnen'), QMessageBox.ButtonRole.ActionRole)
        close = box.addButton(tr('Schließen'), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(close)
        box.exec()
        if box.clickedButton() is provider:
            QDesktopServices.openUrl(QUrl(heic.PROVIDER_URL))

    def set_atlas_fullscreen(self, enabled):
        if enabled:
            self.fullscreen_state = {
                "maximized": self.isMaximized(),
                "sidebar": not self.sidebar.isHidden(),
                "toolbar": not self.view_toolbar.isHidden(),
                "menubar": not self.menuBar().isHidden(),
                "expert": not self.expert_dock.isHidden(),
                "search": not self.search_dock.isHidden(),
                "sizes": self.splitter.sizes(),
            }
            self.sidebar.hide()
            self.view_toolbar.hide()
            self.menuBar().hide()
            self.expert_dock.hide()
            self.search_dock.hide()
            self.showFullScreen()
        elif self.fullscreen_state is not None:
            saved = self.fullscreen_state
            self.fullscreen_state = None
            if saved["maximized"]:
                self.showMaximized()
            else:
                self.showNormal()
            self.sidebar.setVisible(saved["sidebar"])
            self.view_toolbar.setVisible(saved["toolbar"])
            self.menuBar().setVisible(saved["menubar"])
            self.expert_dock.setVisible(saved["expert"])
            self.search_dock.setVisible(saved["search"])
            self.splitter.setSizes(saved["sizes"])
        self.exit_fullscreen_action.setEnabled(enabled)
        self.bridge.fullscreenChanged.emit(enabled)
        self.web.setFocus(Qt.FocusReason.OtherFocusReason)

    def busy(self):
        return self.worker is not None and self.worker.is_alive()

    def new_project(self):
        if self.busy():
            return
        directory = QFileDialog.getExistingDirectory(self, tr('Projektordner wählen (getrennt von Fotoquellen)'))
        if directory:
            self.load_project(directory)

    def choose_project(self):
        if self.busy():
            return
        file, _ = QFileDialog.getOpenFileName(self, tr('Gespeichertes Projekt öffnen'), filter="PhotoSpaceViewer (atlas.sqlite)")
        if file:
            self.load_project(Path(file).parent)

    def refresh_open_menu(self):
        self.open_menu.clear()
        browse = self.open_menu.addAction(tr('Projektdatei auswählen …'), self.choose_project)
        browse.setEnabled(not self.busy())
        self.open_menu.addSeparator()
        self.open_menu.addSection(tr('Zuletzt verwendete Projekte'))
        paths = self.recent_projects.paths()
        if not paths:
            self.open_menu.addAction(tr('Noch keine Projekte geöffnet')).setEnabled(False)
        for index, path in enumerate(paths, 1):
            display = self.fontMetrics().elidedText(path, Qt.TextElideMode.ElideMiddle, 500)
            label = f"{index}. {Path(path).name} — {display}".replace("&", "&&")
            action = self.open_menu.addAction(label, lambda checked=False,path=path: self.open_recent_project(path))
            action.setToolTip(path)
            action.setData(path)
            action.setEnabled(not self.busy())
        if paths:
            self.open_menu.addSeparator()
            self.open_menu.addAction(tr('Liste leeren'), self.recent_projects.clear).setEnabled(not self.busy())

    def open_recent_project(self, path):
        if self.busy():
            return
        if not (Path(path)/"atlas.sqlite").is_file():
            QMessageBox.information(self, tr('Projekt nicht gefunden'),
                tr('Die Projektdatei ist nicht erreichbar:\n{p0}\n\nFalls das Projekt auf einem anderen Laufwerk liegt, dieses zuerst verbinden. Der Eintrag bleibt in der Liste erhalten.', p0=(Path(path)/'atlas.sqlite')))
            return
        self.load_project(path)

    def load_project(self, path):
        if self.busy():
            return
        try:
            with Catalog(path) as catalog:
                roots = catalog.roots()
                view = catalog.meta("view_mode","similarity")
                view = view if view in ("similarity","free","folders") else "similarity"
                folders_ready = folder_layout_current(catalog)
                free_ready=free_layout_current(catalog)
                settings=read_settings(catalog)
            new_server = MapServer(path)
        except Exception as error:
            QMessageBox.warning(self, tr('Projekt'), str(error))
            return
        if self.server:
            self.server.close()
        self.server = new_server
        self.project = Path(path).resolve()
        if hasattr(self, 'search_dock'):
            self.search_dock.clear_results(refresh_atlas=False)
            self.search_dock.refresh()
        if hasattr(self,'metadata_menu') and self.metadata_menu is not None:
            self.metadata_menu.close()
        if hasattr(self,'exif_dialog') and self.exif_dialog is not None:
            self.exif_dialog.close()
        if hasattr(self,'location_dialog') and self.location_dialog is not None:
            self.location_dialog.close()
        self.project_label.setText(str(self.project))
        self.roots_list.clear()
        self.roots_list.addItems([str(root) for root in roots])
        self.view_mode = view
        if hasattr(self,'timeline_toggle'):
            self.timeline_toggle.setChecked(False)
        if hasattr(self,"expert_fields"):
            self.set_expert_fields(settings)
        self.refresh_view_controls()
        self.page.allowed = self.server.url
        self.requests.prefix = self.server.url
        self.web.setUrl(QUrl(self.server.url+"?view="+view))
        self.status.setText(tr('Bereit. Neue Ordner ergänzen oder Bestand aktualisieren.'))
        self.refresh_model_state()
        if hasattr(self,"recent_projects") and not self.recent_projects.remember(self.project):
            self.log.appendPlainText(tr('Die Liste zuletzt verwendeter Projekte konnte nicht gespeichert werden.'))
        if view == "folders" and not folders_ready:
            self.start_job("folder_layout")
        elif view == "free" and not free_ready:
            self.start_job("free_layout")

    def set_expert_fields(self,settings):
        for key,field in self.expert_fields.items():
            field.setValue(settings[key])

    def reset_expert_defaults(self):
        self.set_expert_fields(DEFAULTS)

    def apply_expert_settings(self):
        if self.project is None or self.busy() or self.view_mode=="folders":
            return
        try:
            normalize({key:field.value() for key,field in self.expert_fields.items()})
        except ValueError as error:
            QMessageBox.warning(self,tr('Karteneinstellungen'),str(error))
            return
        self.start_job("parameters")

    def refresh_view_controls(self, *_):
        # The controller test harness has no native toolbar widgets.
        if not hasattr(self,"view_buttons"):
            return
        self.search_dock.refresh()
        working = self.busy()
        for widget in (self.cancel_button, self.phase_label, self.progress, self.progress_details):
            widget.setVisible(working)
        for mode,button in self.view_buttons.items():
            button.setChecked(mode == self.view_mode)
            button.setEnabled(not self.busy())
        folders = self.view_mode == "folders"
        self.analysis_options_toggle.setVisible(not folders)
        self.analysis_options.setVisible(not folders and self.analysis_options_toggle.isChecked())
        self.timeline_toggle.setEnabled(self.project is not None)
        for widget in (self.device,self.download_button,self.rebuild_button):
            widget.setEnabled(not folders and not self.busy())
        self.update_button.setText(tr('Ordner aktualisieren') if folders else tr('Bilderkarte aktualisieren'))
        self.mapping_title.setText(tr('ORDNERKARTE') if folders else tr('BILDER ANORDNEN'))
        self.update_button.setToolTip(tr('Die Bildübersicht an die aktuellen Fotoordner anpassen.') if folders else
            tr('Neue und geänderte Bilder analysieren und auf der Karte anordnen.'))
        image_ready = self.refresh_model_state()
        self.update_button.setEnabled(not working and self.project is not None and image_ready)
        self.expert_dock.widget().setEnabled(not folders and not self.busy() and self.project is not None)
        self.note.setToolTip(tr('Alles lokal. Originale bleiben unverändert.\n\nOrdnerflächen richten sich nach der Bildanzahl. Ordnernamen anklicken, um hinein zu zoomen.') if folders else
            tr('Alles lokal. Originale bleiben unverändert.\n\nNahe Bilder sind ähnlich. Abstände zwischen weit entfernten Gruppen sind keine verlässliche Skala.'))

    def set_view_mode(self, mode):
        if mode not in ("similarity","free","folders") or self.busy():
            return
        self.view_mode = mode
        self.web.setFocus(Qt.FocusReason.OtherFocusReason)
        self.refresh_view_controls()
        if self.project is None:
            return
        with Catalog(self.project) as catalog:
            catalog.set_meta("view_mode",mode)
            catalog.db.commit()
            ready = folder_layout_current(catalog)
            free_ready=free_layout_current(catalog)
        if mode == "folders" and not ready:
            self.start_job("folder_layout")
        elif mode == "free" and not free_ready:
            self.start_job("free_layout")
        else:
            self.page.runJavaScript(f"window.setAtlasView && window.setAtlasView({json.dumps(mode)})")

    def refresh_model_state(self, *_):
        loaded = bool(self.encoder_cache and self.encoder_cache[:2] == ("siglip", self.device.currentData()))
        ready = loaded or weights_available(self.project / "models" if self.project else None)
        folders = self.view_mode == 'folders'
        self.download_button.setText(tr('Bildmodell herunterladen …'))
        if folders:
            message = tr('Für die Ordnerkarte ist keine KI nötig.')
        elif loaded:
            message = tr('Bildanalyse bereit.')
        elif ready:
            message = tr('Bildanalyse verfügbar · startet beim Aktualisieren.')
        else:
            message = tr('Für die Bildanalyse zuerst das Bildmodell herunterladen.')
        if hasattr(self, 'analysis_options_toggle'):
            self.analysis_options_toggle.setToolTip(message)
            self.download_button.setVisible(not ready and not folders)
        return ready or folders

    def get_encoder(self, device, download=False):
        if self.encoder_cache and self.encoder_cache[:2] == ("siglip", device):
            self.events.progress.emit(tr('KI-Modell bereits geladen; wird für dieses Projekt wiederverwendet.'))
            self.events.metrics.emit(PhaseProgress("model_ready", tr('KI-Modell bereit · wiederverwendet'), 1, 1, ""))
            return self.encoder_cache[2]
        encoder = SiglipEncoder(self.project / "models", download=download, device=device,
            progress=self.events.progress.emit, cancel=self.cancel_event.is_set,
            metrics=self.events.metrics.emit)
        self.encoder_cache = ("siglip", device, encoder)
        return encoder

    def get_text_encoder(self, device, download=False):
        if (self.text_encoder_cache and self.text_encoder_cache[0] == device and
                getattr(self.text_encoder_cache[1], 'alive', True)):
            return self.text_encoder_cache[1]
        if self.text_encoder_cache and hasattr(self.text_encoder_cache[1], 'close'):
            self.text_encoder_cache[1].close()
        encoder = TextEncoderProcess(download=download, device=device,
            progress=self.events.progress.emit, cancel=self.cancel_event.is_set,
            metrics=self.events.metrics.emit)
        self.text_encoder_cache = (device, encoder)
        return encoder

    def focus_search_result(self, image_id):
        if self.project is None or self.busy():
            return
        table = {'similarity': 'bounds', 'free': 'free_bounds', 'folders': 'folder_bounds'}[self.view_mode]
        with Catalog(self.project, readonly=True) as catalog:
            row = catalog.db.execute(f'SELECT b.x0,b.y0,b.x1,b.y1 FROM {table} b JOIN images i ON i.id=b.id WHERE b.id=? AND i.active=1', (image_id,)).fetchone()
        if row:
            self.page.runJavaScript('window.focusAtlasBounds && window.focusAtlasBounds(' + json.dumps(list(row)) + ')')
        else:
            self.status.setText(tr('Dieses Bild ist in der aktuellen Ansicht noch nicht angeordnet.'))

    def apply_search_filter(self, score_set, threshold, enabled, reload=True):
        if self.server is None:
            return
        key = self.server.search_scores.filter(score_set, threshold).request_key if enabled else None
        self.page.runJavaScript('window.setAtlasSearchFilter && window.setAtlasSearchFilter(' +
            json.dumps(key) + ',' + ('true' if reload else 'false') + ')')

    def add_root(self):
        if self.project is None:
            self.new_project()
        if self.project is None or self.busy():
            return
        directory = QFileDialog.getExistingDirectory(self, tr('Fotoordner wählen (inklusive Unterordner)'))
        if directory:
            try:
                with Catalog(self.project) as catalog:
                    catalog.add_root(directory)
                    roots = catalog.roots()
                self.roots_list.clear()
                self.roots_list.addItems([str(root) for root in roots])
                self.status.setText(tr('Ordner ergänzt. »Kartieren / Aktualisieren« starten.'))
            except Exception as error:
                QMessageBox.warning(self, tr('Fotoordner'), str(error))

    def rebuild(self):
        if QMessageBox.question(self, tr('Karte neu anordnen'), tr('Alle Bildpositionen neu berechnen? Der bisherige Kartenaufbau wird ersetzt.')) == QMessageBox.StandardButton.Yes:
            self.start_job("rebuild")

    def start_job(self, kind):
        if (self.project is None and kind != 'text_download') or self.busy():
            return
        if kind == 'text_search':
            try:
                text_search.validate_query(self.search_dock.query.text())
            except ValueError as error:
                self.status.setText(str(error))
                return
        self.cancel_event.clear()
        self.active_job = kind
        self.job_started = self.phase_started = time.monotonic()
        self.current_progress = PhaseProgress("preparing", tr('Vorbereitung'), unit="")
        self.progress_timer.start()
        self.refresh_progress()
        project, device = self.project, self.device.currentData()
        for button in (self.add_button, self.download_button, self.update_button, self.rebuild_button, self.device):
            button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setRange(0, 0)
        self.status.setText(tr('Vorbereitung …'))
        for button in self.view_buttons.values():
            button.setEnabled(False)
        selected_view = self.view_mode
        requested_settings={key:field.value() for key,field in self.expert_fields.items()}
        query = self.search_dock.query.text()
        reference_id = self.image_search_id

        def work():
            try:
                if kind == 'text_download':
                    encoder = self.get_text_encoder(device, download=True)
                    result = {'message': tr('Textsuche bereit. Suchphrase links unter »Bilder suchen« eingeben.')}
                elif kind == 'image_search':
                    found = text_search.similar_images(project, reference_id,
                        cancel=self.cancel_event.is_set, metrics=self.events.metrics.emit, collect_scores=True)
                    found['score_set'] = self.server.search_scores.put(found.pop('scores'))
                    result = {'search': found, 'message': tr('Bildsuche abgeschlossen')}
                elif kind == 'text_search':
                    with Catalog(project, readonly=True) as catalog:
                        if not catalog.db.execute('SELECT 1 FROM images WHERE active=1 AND model=? AND vector IS NOT NULL LIMIT 1', (text_search.MODEL_KEY,)).fetchone():
                            raise ValueError(tr('Keine passenden SigLIP-2-Bildmerkmale vorhanden. Zuerst mit KI-Semantik kartieren.'))
                    encoder = self.get_text_encoder(device)
                    found = text_search.search(project, encoder, query,
                        cancel=self.cancel_event.is_set, metrics=self.events.metrics.emit, collect_scores=True)
                    found['score_set'] = self.server.search_scores.put(found.pop('scores'))
                    result = {'search': found,
                        'message': tr('Textsuche abgeschlossen')}
                elif kind=='dates':
                    result=prepare_dates(project,self.cancel_event.is_set,self.events.progress.emit,self.events.metrics.emit)
                elif kind in ("free_layout","parameters","rebuild"):
                    result=prepare_free_view(project,self.cancel_event.is_set,self.events.progress.emit,
                        self.events.metrics.emit,settings=requested_settings if kind=="parameters" else None,
                        rebuild=kind=="rebuild")
                elif kind == "folder_layout":
                    result = prepare_folder_view(project,self.cancel_event.is_set,
                        self.events.progress.emit,self.events.metrics.emit)
                elif selected_view == "folders" and kind in ("update","rebuild"):
                    result = run_folder_import(project,self.cancel_event.is_set,
                        self.events.progress.emit,self.events.metrics.emit)
                elif kind == "download":
                    encoder = self.get_encoder(device, download=True)
                    result = {"message": tr('Bildanalyse bereit. Jetzt »Bilderkarte aktualisieren« wählen.')}
                else:
                    if self.cancel_event.is_set():
                        result = {"cancelled": True}
                    else:
                        encoder = self.get_encoder(device)
                        result = run(project, encoder, self.cancel_event.is_set, self.events.progress.emit,
                                     rebuild=kind == "rebuild", metrics=self.events.metrics.emit)
                        if selected_view=="free" and not result.get("cancelled"):
                            free=prepare_free_view(project,self.cancel_event.is_set,self.events.progress.emit,self.events.metrics.emit)
                            if free.get("cancelled"):
                                result["cancelled"]=True
                if kind=='update' and not result.get('cancelled'):
                    with Catalog(project,readonly=True) as c:
                        dates_indexed=c.meta('dates_revision') is not None
                    if dates_indexed:
                        dates=prepare_dates(project,self.cancel_event.is_set,self.events.progress.emit,self.events.metrics.emit)
                        if dates.get('cancelled'):
                            result['cancelled']=True
                self.events.finished.emit(json.dumps(result, ensure_ascii=False), "")
            except ModelLoadCancelled:
                message = tr('Suche abgebrochen.') if kind in ('text_search', 'image_search') else tr('Modellladen abgebrochen.')
                self.events.finished.emit(json.dumps({"cancelled": True, "message": message}), "")
            except Exception as error:
                self.events.finished.emit("", str(error))
                traceback.print_exc()

        self.worker = threading.Thread(target=work, daemon=True, name="atlas-import")
        self.worker.start()
        self.refresh_view_controls()

    def cancel(self):
        self.cancel_event.set()
        self.status.setText(tr('Abbruch angefordert. Download stoppt beim nächsten Datenpaket; laufende Modell-/Projektionsaufrufe werden noch beendet.'))
        self.cancel_button.setEnabled(False)

    def on_progress(self, message):
        if not self.cancel_event.is_set():
            self.status.setText(message)
        self.log.appendPlainText(message)

    def on_metrics(self, update):
        if update.stage=='dates':
            self.bridge.timelineProgress.emit(update.completed,update.total or 0)
        if self.current_progress is None or self.current_progress.stage != update.stage:
            self.phase_started = time.monotonic()
        self.current_progress = update
        self.refresh_progress()

    def refresh_progress(self):
        if self.current_progress is None or self.job_started is None:
            return
        now = time.monotonic()
        update = self.current_progress
        self.phase_label.setText(update.label)
        if update.percent is None:
            self.progress.setRange(0, 0)
            self.progress.setFormat("")
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(update.percent)
            self.progress.setFormat("%p %")
        self.progress_details.setText(update.details(now - self.job_started, now - self.phase_started))

    def restore_job_controls(self):
        # The result signal is queued before the Python thread returns. Keep
        # waiting for its actual exit instead of assuming a fixed delay is enough.
        if self.busy():
            self.job_completion_timer.start()
            return
        self.job_completion_timer.stop()
        for button in (self.add_button, self.download_button, self.update_button, self.rebuild_button, self.device):
            button.setEnabled(True)
        self.refresh_view_controls()

    def on_finished(self, payload, error):
        self.bridge.timelineReady.emit()
        self.progress_timer.stop()
        self.refresh_model_state()
        self.cancel_button.setEnabled(False)
        result = json.loads(payload) if payload else {}
        if 'search' in result:
            self.search_dock.show_results(result['search'])
        elif 'scan' in result or 'encoded' in result:
            self.search_dock.clear_results(refresh_atlas=False)
        if error or result.get("cancelled"):
            percent = self.current_progress.percent if self.current_progress else 0
            self.on_metrics(PhaseProgress("stopped", tr('Fehler') if error else tr('Abgebrochen'), percent or 0, 100, ""))
        else:
            self.on_metrics(PhaseProgress("done", result.get("message") or tr('Kartierung abgeschlossen'), 1, 1, ""))
        if error:
            self.status.setText(error)
            self.log.appendPlainText(error)
        else:
            text = result.get("message") or (tr('Abgebrochen. Aktualisieren setzt fort.') if result.get("cancelled") else
                tr('Fertig · {p0:,} analysiert · {p1:,} wiederverwendet · {p2:,} Bildfehler', p0=(result.get('encoded', 0)), p1=(result.get('reused', 0)), p2=(result.get('failed', 0))))
            if result.get('skipped_heic'):
                text += tr(' · {p0:,} HEIC übersprungen (Hilfe → HEIC-Unterstützung)', p0=(result['skipped_heic']))
            self.status.setText(text)
            self.log.appendPlainText(text)
            for message in result.get("scan", {}).get("errors", []):
                self.log.appendPlainText(message)
        self.restore_job_controls()
        if self.active_job not in ('text_search', 'text_download', 'image_search'):
            self.page.runJavaScript(f"window.setAtlasView && window.setAtlasView({json.dumps(self.view_mode)})")
        if self.active_job == 'image_search' and not error:
            self.search_dock.results.setFocus(Qt.FocusReason.OtherFocusReason)
        elif self.active_job in ('text_search', 'text_download') and not error:
            self.search_dock.query.setFocus(Qt.FocusReason.OtherFocusReason)
        else:
            self.web.setFocus(Qt.FocusReason.OtherFocusReason)
        if self.closing:
            QTimer.singleShot(100, self.close)

    def image_action(self, image_id, action):
        if self.project is None:
            return
        with Catalog(self.project, readonly=True) as catalog:
            row = catalog.image(image_id)
        if row is None:
            return
        path = Path(row["path"])
        try:
            if action == "open":
                open_original(path)
            elif action == "context":
                self.show_image_menu(row)
            elif action == 'exif':
                self.show_exif(row)
            elif action == 'similar' and not self.busy():
                self.image_search_id = int(row['id'])
                self.search_dock.begin_image_search(self.image_search_id, path.name)
                self.start_job('image_search')
            elif action == "reveal":
                reveal_original(path)
        except OSError as error:
            self.status.setText(str(error))

    def request_metadata(self,row,request):
        # At most one running read and one pending read. A new request discards
        # queued work from menus that have already closed.
        if self.metadata_future is not None:
            self.metadata_future.cancel()
        future=self.metadata_pool.submit(read_metadata,row['path'],row['size'],row['mtime'])
        self.metadata_future=future
        def ready(completed):
            if completed.cancelled() or self.metadata_closed:
                return
            try:
                value=completed.result()
            except Exception as exc:
                value=PhotoMetadata(error=str(exc))
            try:
                self.events.metadata_ready.emit(request,value)
            except RuntimeError:
                pass  # Window was destroyed while a file read was finishing.
        future.add_done_callback(ready)

    def show_image_menu(self,row):
        if self.metadata_menu is not None:
            self.metadata_menu.close()
        menu=QMenu(self)
        menu.setToolTipsVisible(True)
        self.metadata_menu=menu
        self.metadata_sequence+=1
        self.metadata_menu_request=self.metadata_sequence
        similar = menu.addAction(tr('Ähnliche Bilder finden'), lambda:self.image_action(row['id'], 'similar'))
        can_search = row['model'] == text_search.MODEL_KEY and isinstance(row['vector'], bytes) and len(row['vector']) == 768 * 4
        similar.setEnabled(not self.busy() and can_search)
        if not can_search:
            similar.setToolTip(tr('Für dieses Bild fehlen passende KI-Merkmale. Zuerst die Bilderkarte aktualisieren.'))
        menu.addSeparator()
        menu.addSection(tr('Aufnahmeinformationen'))
        date=menu.addAction(tr('Aufnahmedatum wird gelesen …'));date.setEnabled(False)
        place=menu.addAction(tr('Aufnahmeort wird gelesen …'));place.setEnabled(False)
        self.metadata_menu_fields=(date,place)
        menu.addSeparator()
        menu.addAction(tr('EXIF anzeigen …'),lambda:self.image_action(row['id'],'exif'))
        menu.addSeparator()
        menu.addAction(tr('Original öffnen'),lambda:self.image_action(row['id'],'open'))
        menu.addAction(tr('Im Explorer auswählen'),lambda:self.image_action(row['id'],'reveal'))
        menu.addAction(tr('Bildpfad kopieren'),lambda:QApplication.clipboard().setText(str(row['path'])))
        def closed():
            if self.metadata_menu is menu:
                self.metadata_menu=None;self.metadata_menu_fields=None
        menu.aboutToHide.connect(closed)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(QCursor.pos())
        self.request_metadata(row,self.metadata_menu_request)

    def show_exif(self,row):
        if self.exif_dialog is not None:
            self.exif_dialog.close()
        dialog=ExifDialog(row['path'],self)
        self.exif_dialog=dialog
        self.metadata_sequence+=1
        self.metadata_dialog_request=self.metadata_sequence
        def closed():
            if self.exif_dialog is dialog:
                self.exif_dialog=None
        dialog.finished.connect(closed)
        dialog.finished.connect(dialog.deleteLater)
        dialog.show()
        self.request_metadata(row,self.metadata_dialog_request)

    def on_metadata_ready(self,request,info):
        if self.metadata_menu is not None and request==self.metadata_menu_request:
            date,place=self.metadata_menu_fields
            date.setText(tr('Aufnahmedatum: ')+(display_capture(info.captured) if not info.error else tr('nicht verfügbar')))
            location=tr('Aufnahmeort: ')+(info.location or (tr('nicht verfügbar') if info.error else tr('nicht vorhanden')))
            if info.coordinates:
                location+=tr(' · Karte (Internet)')
            place.setText(self.fontMetrics().elidedText(location,Qt.TextElideMode.ElideMiddle,580).replace('&','&&'))
            place.setEnabled(info.coordinates is not None)
            place.setToolTip(info.error or (location+tr('\nKarte öffnen: Der Anbieter erhält Ihre IP-Adresse und den angeforderten Kartenausschnitt. Fotos und Bildpfade bleiben lokal.')
                if info.coordinates else location))
            if info.coordinates:
                place.triggered.connect(lambda checked=False,point=info.coordinates:self.show_location_map(point))
            date.setToolTip(info.error or tr('Aufnahmezeit aus den Bildmetadaten; kein Dateiänderungsdatum.'))
            menu=self.metadata_menu
            menu.adjustSize()
            screen=menu.screen()
            if screen is not None:
                bounds=screen.availableGeometry();position=menu.pos()
                menu.move(max(bounds.left(),min(position.x(),bounds.right()-menu.width()+1)),
                          max(bounds.top(),min(position.y(),bounds.bottom()-menu.height()+1)))
        if self.exif_dialog is not None and request==self.metadata_dialog_request:
            self.exif_dialog.set_metadata(info)

    def show_location_map(self,point):
        if self.location_dialog is not None:
            self.location_dialog.close()
        try:
            dialog=LocationMapDialog(point,self)
        except (OSError,ValueError) as error:
            QMessageBox.warning(self,tr('Aufnahmeort'),str(error));return
        self.location_dialog=dialog
        def closed():
            if self.location_dialog is dialog:self.location_dialog=None
        dialog.finished.connect(closed)
        dialog.finished.connect(dialog.deleteLater)
        dialog.show()

    def keyPressEvent(self,event):
        # Web content handles its own keys. This fallback covers unhandled keys
        # from native buttons while leaving lists and editors to Qt.
        focus=QApplication.focusWidget()
        if self.project is None or isinstance(focus,(QAbstractSpinBox,QLineEdit,QComboBox,QListWidget,QPlainTextEdit)) or event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.AltModifier|Qt.KeyboardModifier.MetaModifier):
            return super().keyPressEvent(event)
        keys={Qt.Key.Key_Left:"ArrowLeft",Qt.Key.Key_Right:"ArrowRight",Qt.Key.Key_Up:"ArrowUp",Qt.Key.Key_Down:"ArrowDown",
              Qt.Key.Key_Home:"Home",Qt.Key.Key_Plus:"+",Qt.Key.Key_Equal:"=",Qt.Key.Key_Minus:"-"}
        if event.key() in keys:
            data={"key":keys[event.key()],"shiftKey":bool(event.modifiers()&Qt.KeyboardModifier.ShiftModifier)}
            self.page.runJavaScript(f"window.handleAtlasKey && window.handleAtlasKey({json.dumps(data)})")
            event.accept()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.busy():
            self.closing = True
            self.cancel()
            event.ignore()
            return
        if self.server:
            self.server.close()
            self.server = None
        if self.location_dialog is not None:
            self.location_dialog.close()
        self.metadata_closed=True
        self.metadata_pool.shutdown(wait=False,cancel_futures=True)
        if self.text_encoder_cache and hasattr(self.text_encoder_cache[1], 'close'):
            self.text_encoder_cache[1].close()
        event.accept()


def launch(project=None):
    i18n.initialize()
    app = QApplication.instance() or QApplication([])
    i18n.configure_qt(app)
    app.setApplicationName("PhotoSpaceViewer")
    window = Window(project)
    window.show()
    return app.exec()
