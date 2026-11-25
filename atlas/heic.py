"""Use an optional, user-installed HEIC reader; never obtain or install one."""
from importlib import import_module
from pathlib import Path
from .i18n import tr

EXTENSIONS = frozenset({'.heic', '.heif', '.heics', '.heifs', '.hif'})
PROVIDER_URL = 'https://pypi.org/project/pillow-heif/'
MISSING_MESSAGE = ('HEIC-Unterstützung fehlt. Installiere bei Bedarf selbst eine passende '
                   'Erweiterung vom Drittanbieter und starte PhotoSpaceViewer neu. '
                   'Hinweise unter Hilfe → HEIC-Unterstützung.')


def _reader():
    errors = []
    for name in ('pillow_heif', 'pi_heif'):
        try:
            reader = import_module(name)
            reader.register_heif_opener(thumbnails=False)
            return name, None
        except (ImportError, OSError, ValueError, RuntimeError, AttributeError, TypeError) as error:
            errors.append(f'{name}: {error}')
    return None, '\n'.join(errors)


READER, ERROR = _reader()


def available():
    return READER is not None


def requires_reader(path):
    return Path(path).suffix.lower() in EXTENSIONS


def require_reader(path):
    if requires_reader(path) and not available():
        raise OSError(tr(MISSING_MESSAGE))


def readable_rows(rows):
    """Defer unsupported files without removing their catalogue entries."""
    if available():
        return rows, 0
    readable = [row for row in rows if not requires_reader(row['path'])]
    return readable, len(rows) - len(readable)
