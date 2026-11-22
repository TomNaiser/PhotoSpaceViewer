"""Shared local message catalogues for Python and the embedded viewers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import string
import tempfile

DIRECTORY = Path(__file__).parent / 'locales'
LANGUAGES = json.loads((DIRECTORY / 'languages.json').read_text(encoding='utf-8'))
_language = 'de'
_catalogues = {}


def language():
    return _language


def catalogue(code=None):
    code = code or _language
    if code not in LANGUAGES:
        raise ValueError(f'Unsupported language: {code}')
    if code not in _catalogues:
        _catalogues[code] = json.loads((DIRECTORY / f'{code}.json').read_text(encoding='utf-8'))
    return _catalogues[code]


def configure(code):
    global _language
    catalogue(code)
    _language = code


def settings_path():
    local = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local' / 'share'))
    return local / 'Bilderatlas' / 'settings.json'


def preferred_language(path=None):
    try:
        settings = json.loads(Path(path or settings_path()).read_text(encoding='utf-8'))
        code = settings.get('language', 'de')
        return code if code in LANGUAGES else 'de'
    except (OSError, ValueError, TypeError, AttributeError):
        return 'de'


def save_language(code, path=None):
    if code not in LANGUAGES:
        raise ValueError(f'Unsupported language: {code}')
    destination = Path(path or settings_path())
    try:
        settings = json.loads(destination.read_text(encoding='utf-8'))
        if not isinstance(settings, dict):
            settings = {}
    except (OSError, ValueError):
        settings = {}
    settings['language'] = code
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=destination.parent,
                                     prefix='settings-', suffix='.tmp', delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(settings, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    try:
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def initialize():
    configure(preferred_language())


def number(value, specification=','):
    text = format(value, specification)
    info = LANGUAGES[_language]
    return text.replace(',', '\0').replace('.', info['decimal']).replace('\0', info['group'])


class _Formatter(string.Formatter):
    def format_field(self, value, specification):
        if specification and isinstance(value, (int, float)):
            return number(value, specification)
        return super().format_field(value, specification)


def tr(message, **values):
    translated = catalogue().get(message, message)
    return _Formatter().vformat(translated, (), values) if values else translated


def javascript():
    """Only application text, no project paths or image metadata."""
    payload = {'language': _language, 'locale': LANGUAGES[_language]['locale'],
               'messages': catalogue()}
    header = 'window.atlasTranslationData=' + json.dumps(payload, ensure_ascii=True) + ';\n'
    return (header + (Path(__file__).parent / 'web' / 'i18n.js').read_text(encoding='utf-8')).encode('utf-8')


def configure_qt(app):
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    QLocale.setDefault(QLocale(LANGUAGES[_language]['locale']))
    translator = QTranslator(app)
    directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(f'qtbase_{_language}', directory):
        app.installTranslator(translator)
        app._atlas_translator = translator
