"""One local, versioned weight cache shared by every PhotoSpaceViewer project."""
from __future__ import annotations
from .i18n import tr

import os
import tempfile
from pathlib import Path

from filelock import FileLock

from .progress import PhaseProgress

MODEL_ID = "timm/vit_base_patch16_siglip_224.v2_webli"
MODEL_REVISION = "4c3661e5ac879a276ddc5ddc6d3f0ecc78fd5d82"


class ModelLoadCancelled(RuntimeError):
    pass


def shared_model_cache():
    override = os.environ.get("BILDERATLAS_MODEL_CACHE")
    if override:
        return Path(override).expanduser().resolve()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return (base / "Bilderatlas" / "models").resolve()


def snapshot_checkpoint(cache):
    # Hugging Face's revision-addressed snapshot layout; no refs/main needed
    # because the application always requests the full pinned commit hash.
    return Path(cache) / ("models--" + MODEL_ID.replace("/", "--")) / "snapshots" / MODEL_REVISION / "model.safetensors"


def weights_available(legacy_cache=None):
    return snapshot_checkpoint(shared_model_cache()).is_file() or (
        legacy_cache is not None and snapshot_checkpoint(legacy_cache).is_file())


def adopt_checkpoint(source, progress=lambda message: None, cancel=lambda: False,
                     metrics=lambda update: None):
    """Atomically copy old project weights once; never delete or edit them."""
    source = Path(source).resolve()
    destination = snapshot_checkpoint(shared_model_cache())
    if destination.is_file():
        return str(destination)
    if cancel():
        raise ModelLoadCancelled(tr('Modellbereitstellung abgebrochen.'))
    destination.parent.mkdir(parents=True, exist_ok=True)
    progress(tr('Vorhandenes KI-Modell einmalig in den gemeinsamen lokalen Cache übernehmen …'))
    with FileLock(str(destination.parent / "migration.lock"), timeout=30):
        if destination.is_file():
            return str(destination)
        before = source.stat()
        total, done = before.st_size, 0
        temporary = None
        try:
            with source.open("rb") as incoming, tempfile.NamedTemporaryFile(
                    dir=destination.parent, suffix=".tmp", delete=False) as outgoing:
                temporary = Path(outgoing.name)
                metrics(PhaseProgress("model_migration", tr('Vorhandenes KI-Modell lokal übernehmen'), 0, total, "Byte"))
                for chunk in iter(lambda: incoming.read(4 * 1024**2), b""):
                    if cancel():
                        raise ModelLoadCancelled(tr('Modellbereitstellung abgebrochen.'))
                    outgoing.write(chunk)
                    done += len(chunk)
                after = source.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or done != total:
                    raise RuntimeError(tr('Lokale Modellgewichte wurden während der Übernahme geändert.'))
            if cancel():
                raise ModelLoadCancelled(tr('Modellbereitstellung abgebrochen.'))
            temporary.replace(destination)
            metrics(PhaseProgress("model_migration", tr('KI-Modell projektübergreifend verfügbar'), done, total, "Byte"))
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    progress(tr('Vorhandenes KI-Modell projektübergreifend verfügbar. Kein Download nötig.'))
    return str(destination)
