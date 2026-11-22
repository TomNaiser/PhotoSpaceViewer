from __future__ import annotations
from .i18n import tr, number

import os
import time
from pathlib import Path
import numpy as np

from .progress import PhaseProgress
from .model_store import MODEL_ID, MODEL_REVISION, ModelLoadCancelled, shared_model_cache, adopt_checkpoint

MODEL_KEY = f"{MODEL_ID}@{MODEL_REVISION}:rgb-exif-bg101720:decode512:timm-transform:pool-l2-v1"


def _check_cancel(cancel):
    if cancel():
        raise ModelLoadCancelled(tr('Modellbereitstellung abgebrochen.'))


def resolve_checkpoint(cache_dir=None, download=False, progress=lambda message: None, cancel=lambda: False,
                       metrics=lambda update: None):
    """Local lookup first; only an explicit setup may access the model host."""
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    _check_cancel(cancel)
    metrics(PhaseProgress("model_cache", tr('Lokale Modellgewichte prüfen'), unit=""))
    progress(tr('Lokale Modellgewichte prüfen …'))
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    shared = shared_model_cache()
    candidates = [shared]
    if cache_dir is not None and os.path.normcase(str(Path(cache_dir).resolve())) != os.path.normcase(str(shared)):
        candidates.append(Path(cache_dir))
    for candidate in candidates:
        try:
            checkpoint = hf_hub_download(MODEL_ID, "model.safetensors", revision=MODEL_REVISION,
                                        cache_dir=str(candidate), local_files_only=True)
        except LocalEntryNotFoundError:
            continue
        _check_cancel(cancel)
        if candidate != shared:
            return adopt_checkpoint(checkpoint, progress, cancel, metrics)
        progress(tr('Modellgewichte lokal gefunden. Kein Download nötig.'))
        return checkpoint
    if not download:
        raise RuntimeError(tr('KI-Modell fehlt lokal. Zuerst »KI-Modell bereitstellen« ausführen (einmaliger Download für alle Projekte).'))
    options = dict(revision=MODEL_REVISION, cache_dir=str(shared))

    from tqdm import tqdm

    class DownloadProgress(tqdm):
        def __init__(self, *args, **kwargs):
            _check_cancel(cancel)
            kwargs["disable"] = True  # The UI/CLI callback owns the presentation.
            self._started = time.monotonic()
            self._reported = -float("inf")
            super().__init__(*args, **kwargs)
            self._initial_bytes = self.n
            self._report(force=True)

        def _report(self, force=False):
            _check_cancel(cancel)
            now = time.monotonic()
            if not force and now - self._reported < 0.25:
                return
            self._reported = now
            metrics(PhaseProgress("download", tr('KI-Modell herunterladen'), int(self.n),
                                  int(self.total) if self.total else None, "Byte"))
            done = number(self.n / 1024**2, '.1f')
            speed = (self.n - self._initial_bytes) / max(now - self._started, .01) / 1024**2
            rate = number(speed, '.1f')
            if self.total:
                total = number(self.total / 1024**2, '.1f')
                percent = min(100, int(self.n * 100 / self.total))
                progress(tr('KI-Modell herunterladen: {p0} / {p1} MiB ({p2} %) · {p3} MiB/s', p0=(done), p1=(total), p2=(percent), p3=(rate)))
            else:
                progress(tr('KI-Modell herunterladen: {p0} MiB · {p1} MiB/s', p0=(done), p1=(rate)))

        def update(self, n=1):
            _check_cancel(cancel)
            # tqdm's disabled mode does not increment n; keep it accurate for
            # both HTTP resume and the SDK's absolute Xet progress callbacks.
            self.n += n
            self._report(force=bool(self.total and self.n >= self.total))
            return True

    _check_cancel(cancel)
    metrics(PhaseProgress("connection", tr('Download-Verbindung aufbauen'), unit=""))
    progress(tr('Modell-Download verbinden … Abbrechen ist möglich.'))
    checkpoint = hf_hub_download(MODEL_ID, "model.safetensors", local_files_only=False,
                                tqdm_class=DownloadProgress, **options)
    _check_cancel(cancel)
    progress(tr('Modell-Download abgeschlossen.'))
    return checkpoint


class ColorEncoder:
    """Explicitly non-semantic, offline demo and pipeline diagnostic."""

    key = "demo:rgb-histogram-8x3:exif-bg101720:l2-v1"
    device = "CPU · Farbdemo (keine KI-Semantik)"

    def encode(self, images):
        vectors = []
        for image in images:
            pixels = np.asarray(image.resize((64, 64))).reshape(-1, 3)
            hist = np.concatenate([np.histogram(pixels[:, i], bins=8, range=(0, 256))[0]
                                   for i in range(3)]).astype(np.float32)
            vectors.append(hist / max(np.linalg.norm(hist), 1e-12))
        return np.asarray(vectors, dtype=np.float32)


class SiglipEncoder:
    key = MODEL_KEY

    def __init__(self, cache_dir=None, download=False, device="auto", progress=lambda message: None,
                 cancel=lambda: False, metrics=lambda update: None):
        checkpoint = resolve_checkpoint(cache_dir, download, progress, cancel, metrics)
        metrics(PhaseProgress("model_libraries", tr('KI-Bibliotheken initialisieren'), unit=""))
        progress(tr('KI-Bibliotheken initialisieren …'))
        import torch
        import timm

        _check_cancel(cancel)
        self.torch = torch
        torch.set_num_threads(4)
        self.device = "cuda" if device == "auto" and torch.cuda.is_available() else device
        if self.device == "auto":
            self.device = "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        progress(tr('Lokales KI-Modell aufbauen …'))
        metrics(PhaseProgress("model_build", tr('Lokales KI-Modell aufbauen'), unit=""))
        self.model = timm.create_model("vit_base_patch16_siglip_224.v2_webli", pretrained=False, num_classes=0)
        _check_cancel(cancel)
        progress(tr('Modellgewichte vom Datenträger laden …'))
        metrics(PhaseProgress("model_weights", tr('Modellgewichte vom Datenträger laden'), unit=""))
        timm.models.load_checkpoint(self.model, checkpoint, use_ema=False, strict=True)
        self.processor = timm.data.create_transform(**timm.data.resolve_model_data_config(self.model), is_training=False)
        _check_cancel(cancel)
        progress(tr('Modell auf GPU übertragen …') if self.device == "cuda" else tr('CPU-Modell vorbereiten …'))
        metrics(PhaseProgress("model_device", tr('Modell auf GPU übertragen') if self.device == "cuda" else tr('CPU-Modell vorbereiten'), unit=""))
        self.model.to(device=self.device, dtype=self.dtype).eval()
        _check_cancel(cancel)
        progress(tr('Modell bereit · {p0}', p0=(self.device)))
        metrics(PhaseProgress("model_ready", tr('Modell bereit · {p0}', p0=(self.device)), 1, 1, ""))

    def encode(self, images):
        torch = self.torch
        pixels = torch.stack([self.processor(image) for image in images]).to(device=self.device, dtype=self.dtype)
        try:
            with torch.inference_mode():
                features = self.model(pixels).float()
                features = torch.nn.functional.normalize(features, dim=-1)
            return features.cpu().numpy().astype(np.float32)
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            if len(images) <= 1:
                raise RuntimeError(tr('GPU-Speicher belegt. Andere GPU-Anwendungen schließen oder CPU wählen.'))
            middle = len(images) // 2
            return np.concatenate((self.encode(images[:middle]), self.encode(images[middle:])))
