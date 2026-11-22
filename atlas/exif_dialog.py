"""Native, searchable EXIF details; text only, no external resources."""
from .i18n import tr
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView,QApplication,QDialog,QHBoxLayout,QHeaderView,
    QLabel,QLineEdit,QPushButton,QTreeWidget,QTreeWidgetItem,QVBoxLayout)

from .photo_metadata import display_capture


class ExifDialog(QDialog):
    def __init__(self,path,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('EXIF anzeigen'))
        self.resize(900,620)
        layout=QVBoxLayout(self)
        self.path_label=QLabel(str(Path(path)))
        self.path_label.setTextFormat(Qt.TextFormat.PlainText)
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.path_label)
        self.summary=QLabel(tr('Bildmetadaten werden gelesen …'))
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.summary)
        self.search=QLineEdit()
        self.search.setPlaceholderText(tr('Eigenschaft oder Wert suchen …'))
        self.search.textChanged.connect(self.filter_rows)
        layout.addWidget(self.search)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels([tr('Eigenschaft'),tr('Wert'),tr('Kennung')])
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(2,240)
        layout.addWidget(self.tree,1)
        row=QHBoxLayout()
        copy=QPushButton(tr('Auswahl kopieren'))
        copy.setEnabled(False)
        self.tree.itemSelectionChanged.connect(lambda:copy.setEnabled(bool(self.tree.selectedItems())))
        copy.clicked.connect(self.copy_selection)
        row.addWidget(copy);row.addStretch()
        close=QPushButton(tr('Schließen'));close.clicked.connect(self.close)
        row.addWidget(close);layout.addLayout(row)

    def set_metadata(self,info):
        self.summary.setText(tr('Metadaten nicht verfügbar: ')+info.error if info.error else
            tr('Aufnahmedatum: {p0}\nAufnahmeort: {p1}', p0=(display_capture(info.captured)), p1=(info.location or tr('nicht vorhanden'))))
        if info.warnings:
            self.summary.setText(self.summary.text()+'\n'+ '\n'.join(info.warnings))
        elif not info.error and len(info.rows)<=3:
            self.summary.setText(self.summary.text()+tr('\nKeine auslesbaren EXIF-Angaben vorhanden.'))
        self.tree.clear();groups={}
        for group,name,value,code in info.rows:
            if group not in groups:
                node=QTreeWidgetItem(self.tree,[group])
                node.setFlags(node.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                groups[group]=node
            item=QTreeWidgetItem(groups[group],[name,value,code])
            item.setToolTip(1,value)
        self.tree.expandAll();self.filter_rows(self.search.text())

    def filter_rows(self,text):
        text=text.casefold()
        for i in range(self.tree.topLevelItemCount()):
            group=self.tree.topLevelItem(i);visible=False
            for j in range(group.childCount()):
                item=group.child(j)
                match=not text or text in ' '.join(item.text(k) for k in range(3)).casefold()
                item.setHidden(not match);visible|=match
            group.setHidden(not visible)

    def copy_selection(self):
        text='\n'.join(f'{item.text(0)}: {item.text(1)}'
            for item in self.tree.selectedItems() if item.parent() is not None)
        if text:
            QApplication.clipboard().setText(text)
