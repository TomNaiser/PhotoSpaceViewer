"""Small, user-local project history; never stored in photo directories."""
import os
from pathlib import Path

from PySide6.QtCore import QSettings

from .catalog import canonical


class RecentProjects:
    LIMIT = 12

    def __init__(self, path=None):
        if path is None:
            local = Path(os.environ.get("LOCALAPPDATA", Path.home()/".local"/"share"))
            path = local/"Bilderatlas"/"recent-projects.ini"
        self.settings = QSettings(str(path), QSettings.Format.IniFormat)

    def paths(self):
        self.settings.sync()
        values = self.settings.value("projects", [])
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, (list, tuple)):
            return []
        # Do not stat entries here: disconnected drives should remain in the
        # history and must not delay opening the menu.
        unique = {}
        for value in values:
            if isinstance(value, str) and value and Path(value).is_absolute():
                unique.setdefault(os.path.normcase(value), value)
        return list(unique.values())[:self.LIMIT]

    def remember(self, project):
        path = str(canonical(project))
        values = [path]+[p for p in self.paths() if os.path.normcase(p)!=os.path.normcase(path)]
        self.settings.setValue("projects", values[:self.LIMIT])
        self.settings.sync()
        return self.settings.status() == QSettings.Status.NoError

    def clear(self):
        self.settings.remove("projects")
        self.settings.sync()
