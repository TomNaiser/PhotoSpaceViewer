"""Optional, offline text inference and bounded ranking of saved image vectors."""
from __future__ import annotations

import heapq
import importlib.util
import json
import os
import shlex
import sys
from pathlib import Path

import numpy as np

from .catalog import Catalog
from .embedding import MODEL_KEY
from .i18n import tr
from .model_store import ModelLoadCancelled, shared_model_cache
from .progress import PhaseProgress

# FixRes SigLIP 2 uses the Siglip architecture, not the NaFlex Siglip2 class.
TEXT_MODEL_ID = "google/siglip2-base-patch16-224"
TEXT_REVISION = "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2"
TEXT_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json",
              "special_tokens_map.json", "README.md", "model.safetensors")
TEXT_KEY = f"{TEXT_MODEL_ID}@{TEXT_REVISION}:lower:pad64:last:pool-l2-v1"


def installation_command():
    """Copyable command for this interpreter, including Windows GUI starts."""
    executable = Path(sys.executable)
    if executable.name.lower() == 'pythonw.exe':
        executable = executable.with_name('python.exe')
    arguments = ['-m', 'pip', 'install', 'transformers==5.24.0', 'tokenizers==0.23.3']
    if os.name == 'nt':
        # PowerShell's call operator is necessary for quoted executable paths.
        return "& '" + str(executable).replace("'", "''") + "' " + ' '.join(arguments)
    return shlex.join([str(executable), *arguments])


def available():
    """Inspect optional packages without importing their inference runtime."""
    return all(importlib.util.find_spec(name) is not None for name in ("transformers", "tokenizers"))


def snapshot():
    return (shared_model_cache() / ("models--" + TEXT_MODEL_ID.replace("/", "--")) /
            "snapshots" / TEXT_REVISION)


def weights_available():
    return all((snapshot() / name).is_file() for name in TEXT_FILES)


def check_cancel(cancel):
    if cancel():
        raise ModelLoadCancelled(tr('Textsuche abgebrochen.'))


def require_packages():
    if not available():
        raise RuntimeError(tr('Textsuche ist optional. In derselben Python-Umgebung installieren: {p0}', p0=installation_command()))


def resolve_assets(download=False, progress=lambda message: None, cancel=lambda: False,
                   metrics=lambda update: None):
    require_packages()
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import LocalEntryNotFoundError
    from tqdm import tqdm

    class DownloadProgress(tqdm):
        def __init__(self, *args, **kwargs):
            kwargs["disable"] = True
            super().__init__(*args, **kwargs)
            self.report()

        def report(self):
            check_cancel(cancel)
            metrics(PhaseProgress("text_download", tr('Textmodell herunterladen'), int(self.n),
                                  int(self.total) if self.total else None, "Byte"))

        def update(self, n=1):
            self.n += n
            self.report()
            return True

    for name in TEXT_FILES:
        check_cancel(cancel)
        options = dict(revision=TEXT_REVISION, cache_dir=str(shared_model_cache()))
        try:
            hf_hub_download(TEXT_MODEL_ID, name, local_files_only=True, **options)
        except LocalEntryNotFoundError:
            if not download:
                raise RuntimeError(tr('Textmodell fehlt lokal. Zuerst »Textmodell bereitstellen« wählen.')) from None
            progress(tr('Textmodell bereitstellen: {p0}', p0=name))
            hf_hub_download(TEXT_MODEL_ID, name, local_files_only=False,
                            tqdm_class=DownloadProgress, **options)
    check_cancel(cancel)
    return snapshot()


class TextEncoder:
    key = TEXT_KEY
    image_key = MODEL_KEY

    def __init__(self, download=False, device="auto", progress=lambda message: None,
                 cancel=lambda: False, metrics=lambda update: None):
        directory = resolve_assets(download, progress, cancel, metrics)
        progress(tr('Lokalen Textencoder laden …'))
        metrics(PhaseProgress("text_load", tr('Lokalen Textencoder laden'), unit=""))
        import torch
        from safetensors import safe_open
        from transformers import AutoTokenizer, SiglipTextConfig, SiglipTextModel

        self.torch = torch
        torch.set_num_threads(4)
        self.device = "cuda" if device == "auto" and torch.cuda.is_available() else device
        if self.device == "auto":
            self.device = "cpu"
        if self.device not in ("cpu", "cuda"):
            raise ValueError(tr('Ungültiges Gerät für die Textsuche.'))
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        config = SiglipTextConfig.from_dict(json.loads((directory / "config.json").read_text(encoding="utf-8"))["text_config"])
        # Build no random 1.1-GB parameter copy; map only text tensors. Never
        # instantiate the duplicate vision tower contained in the download.
        with torch.device("meta"):
            self.model = SiglipTextModel(config)
        with safe_open(str(directory / "model.safetensors"), framework="pt", device="cpu") as weights:
            state = {}
            for key in weights.keys():
                check_cancel(cancel)
                if key.startswith("text_model."):
                    state[key.removeprefix("text_model.")] = weights.get_tensor(key)
            self.model.load_state_dict(state, strict=True, assign=True)
        self.model.embeddings.position_ids = torch.arange(config.max_position_embeddings).expand((1, -1))
        self.model.to(device=self.device, dtype=self.dtype).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(str(directory), local_files_only=True,
                                                      trust_remote_code=False)
        check_cancel(cancel)
        progress(tr('Textmodell bereit · {p0}', p0=self.device))

    def encode(self, query, cancel=lambda: False):
        query = validate_query(query)
        check_cancel(cancel)
        # Fixed-length unmasked text is the training contract, including EOS
        # padding. Do not pass the tokenizer's padding attention mask.
        inputs = self.tokenizer([query.lower()], padding="max_length", truncation=True,
                                max_length=64, return_tensors="pt")
        with self.torch.inference_mode():
            output = self.model(input_ids=inputs["input_ids"].to(self.device)).pooler_output.float()
            features = self.torch.nn.functional.normalize(output, dim=-1)
        check_cancel(cancel)
        return features[0].cpu().numpy().astype(np.float32)


def validate_query(query):
    if not isinstance(query, str) or not query.strip() or len(query) > 512:
        raise ValueError(tr('Bitte einen Suchtext mit 1 bis 512 Zeichen eingeben.'))
    return query.strip()


def rank_vectors(catalog, query, limit=100, cancel=lambda: False, metrics=lambda update: None, collect_scores=False,
                 exclude_id=None):
    """Read at most 256 vectors at once and keep only the requested best hits."""
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError(tr('Die Trefferzahl muss zwischen 1 und 200 liegen.'))
    query = np.asarray(query, dtype=np.float32)
    norm = np.linalg.norm(query)
    if query.shape != (768,) or not np.isfinite(query).all() or not np.isfinite(norm) or norm < 1e-12:
        raise ValueError(tr('Ungültiger Suchvektor.'))
    query = query / norm
    parameters = (MODEL_KEY,)
    condition = "active=1 AND model=? AND vector IS NOT NULL"
    if exclude_id is not None:
        condition += " AND id<>?"
        parameters += (exclude_id,)
    total = catalog.db.execute(f"SELECT count(*) FROM images WHERE {condition}", parameters).fetchone()[0]
    if not total and exclude_id is None:
        raise ValueError(tr('Keine passenden SigLIP-2-Bildmerkmale vorhanden. Zuerst mit KI-Semantik kartieren.'))
    cursor = catalog.db.execute(f"SELECT id,path,thumb,vector FROM images WHERE {condition} ORDER BY id", parameters)
    best, scanned, invalid = [], 0, 0
    all_scores = {} if collect_scores else None
    while batch := cursor.fetchmany(256):
        check_cancel(cancel)
        rows, vectors = [], []
        for row in batch:
            blob = row["vector"]
            if not isinstance(blob, bytes) or len(blob) != 768 * 4:
                invalid += 1
                continue
            vector = np.frombuffer(blob, dtype=np.float32)
            norm = np.linalg.norm(vector)
            if not np.isfinite(vector).all() or norm < 1e-12 or not np.isfinite(norm):
                invalid += 1
                continue
            rows.append(row)
            vectors.append(vector / norm)
        if vectors:
            scores = np.stack(vectors) @ query
            for row, score in zip(rows, scores):
                if all_scores is not None:
                    all_scores[row['id']] = float(score)
                hit = (float(score), -row["id"], row)
                if len(best) < limit:
                    heapq.heappush(best, hit)
                elif hit[:2] > best[0][:2]:
                    heapq.heapreplace(best, hit)
        scanned += len(batch)
        metrics(PhaseProgress("text_search", tr('Gespeicherte Bildmerkmale durchsuchen'), scanned, total))
    check_cancel(cancel)
    hits = [{"id": row["id"], "path": row["path"], "thumb": row["thumb"], "score": score}
            for score, _, row in sorted(best, key=lambda item: item[:2], reverse=True)]
    result = {"hits": hits, "scanned": scanned, "invalid": invalid}
    if all_scores is not None:
        result['scores'] = all_scores
    return result


def similar_images(project, image_id, limit=100, cancel=lambda: False,
                   metrics=lambda update: None, collect_scores=False):
    """Compare saved image vectors only; no model, photo decode or project writes."""
    check_cancel(cancel)
    if isinstance(image_id, bool) or not isinstance(image_id, int) or image_id < 1:
        raise ValueError(tr('Ungültiges Referenzbild.'))
    with Catalog(project, readonly=True) as catalog:
        row = catalog.image(image_id)
        if row is None:
            raise ValueError(tr('Referenzbild nicht mehr im Projekt vorhanden.'))
        blob = row['vector']
        if row['model'] != MODEL_KEY or not isinstance(blob, bytes) or len(blob) != 768 * 4:
            raise ValueError(tr('Für dieses Bild fehlen passende KI-Merkmale. Zuerst die Bilderkarte aktualisieren.'))
        result = rank_vectors(catalog, np.frombuffer(blob, dtype=np.float32), limit,
                              cancel, metrics, collect_scores, exclude_id=image_id)
        result.update(query=Path(row['path']).name, reference_id=image_id, image_model=MODEL_KEY)
    return result


def search(project, encoder, query, limit=100, cancel=lambda: False, metrics=lambda update: None, collect_scores=False):
    query = validate_query(query)
    with Catalog(project, readonly=True) as catalog:
        if not catalog.db.execute("SELECT 1 FROM images WHERE active=1 AND model=? AND vector IS NOT NULL LIMIT 1",
                                  (MODEL_KEY,)).fetchone():
            raise ValueError(tr('Keine passenden SigLIP-2-Bildmerkmale vorhanden. Zuerst mit KI-Semantik kartieren.'))
        features = encoder.encode(query, cancel)
        result = rank_vectors(catalog, features, limit, cancel, metrics, collect_scores)
    result.update(query=query, text_model=TEXT_KEY, image_model=MODEL_KEY)
    return result
