"""Serve installed assets or a developer build cache; never download at runtime."""
from pathlib import Path


WEB = Path(__file__).parent / 'web'
GENERATED = frozenset({'openseadragon.min.js', 'leaflet.js', 'leaflet.css'})


def read_asset(relative):
    if relative == 'vendor/qwebchannel.js':
        # Use the matching resource from the separately installed Qt package.
        from PySide6 import QtWebChannel  # Registers its Qt resource.
        from PySide6.QtCore import QFile, QIODevice
        resource = QFile(':/qtwebchannel/qwebchannel.js')
        if not resource.open(QIODevice.OpenModeFlag.ReadOnly):
            raise OSError('Qt WebChannel resource is unavailable.')
        return bytes(resource.readAll())
    if relative.startswith('vendor/') and relative[7:] in GENERATED:
        installed = WEB / relative
        if installed.is_file():
            return installed.read_bytes()
        developer = WEB.parents[1] / '.atlas-work' / 'web-assets' / relative[7:]
        if developer.is_file():
            return developer.read_bytes()
        raise FileNotFoundError('Browser dependencies missing. Run: python scripts/prepare_web_assets.py')
    # Callers supply only paths from their fixed endpoint allowlists.
    return (WEB / relative).read_bytes()
