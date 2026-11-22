from __future__ import annotations
from .i18n import tr

import hashlib
import math
import re
import tempfile
from importlib import metadata
from pathlib import Path

import numpy as np

from .progress import PhaseProgress
from .layout_settings import normalize,read as read_settings

CELL = 288
LANDMARKS = 10_000
SEED = 42
PCA_DIMENSIONS = 48
UMAP_OPTIONS = dict(min_dist=0.15, metric="euclidean", random_state=SEED, n_jobs=1,
                    init="random", n_epochs=250, compatibility_layout=False, optimizer="adam")


def _rings(x, y):
    yield x, y
    radius = 1
    while True:
        for dx in range(-radius, radius + 1):
            for dy in (-radius, radius):
                yield x + dx, y + dy
        for dy in range(-radius + 1, radius):
            for dx in (-radius, radius):
                yield x + dx, y + dy
        radius += 1


def _free_cell(desired, occupied, cursors):
    x, y = map(int, np.rint(desired / CELL))
    cursor = cursors.setdefault((x, y), _rings(x, y))
    for candidate in cursor:
        if candidate not in occupied:
            return candidate


def _reduce(features):
    from sklearn.decomposition import PCA

    if len(features) > 1 and np.max(np.std(features, axis=0), initial=0) < 1e-7:
        components = np.eye(features.shape[1], dtype=np.float32)[:1]
        return np.zeros((len(features), 1), dtype=np.float32), features[0], components
    dimensions = min(PCA_DIMENSIONS, features.shape[1], len(features) - 1)
    if dimensions < 1:
        return features, np.zeros(features.shape[1], np.float32), np.eye(features.shape[1], dtype=np.float32)
    pca = PCA(n_components=dimensions, svd_solver="randomized", random_state=SEED)
    return pca.fit_transform(features).astype(np.float32), pca.mean_, pca.components_


class LayoutCancelled(RuntimeError):
    pass


class _EpochProgress:
    """Receive UMAP's public tqdm stream in a controlled numeric format."""

    def __init__(self, metrics, cancel):
        self.metrics = metrics
        self.cancel = cancel
        self.cancelled = False

    def write(self, text):
        if self.cancelled:
            return len(text)
        if self.cancel():
            self.cancelled = True
            raise LayoutCancelled()
        match = re.fullmatch(r"\s*(\d+)/(\d+)\s*", text)
        if match:
            done, total = map(int, match.groups())
            self.metrics(PhaseProgress("optimization", tr('3/4 · Bildnachbarschaften anordnen'), done, total, "Schritte"))
        return len(text)

    def flush(self):
        pass


def _reference(features, metrics=lambda update: None, cancel=lambda: False, settings=None):
    settings=normalize(settings)
    metrics(PhaseProgress("reduction", tr('3/4 · Bildmerkmale für die Karte vorbereiten'), unit=""))
    reduced, mean, components = _reduce(features)
    if len(features) < 4 or np.max(np.std(reduced, axis=0), initial=0) < 1e-7:
        coords = np.column_stack((np.arange(len(features)), np.zeros(len(features)))).astype(np.float32)
    else:
        from umap import UMAP

        metrics(PhaseProgress("neighbors", tr('3/4 · Ähnliche Bilder suchen'), unit=""))
        stream = _EpochProgress(metrics, cancel)
        options={**UMAP_OPTIONS,"min_dist":settings["min_dist"],"spread":settings["spread"]}
        coords = UMAP(n_neighbors=min(settings["neighbors"], len(features) - 1), **options,
            tqdm_kwds={"file": stream, "bar_format": "{n}/{total}", "disable": False,
                       "mininterval": .25, "leave": True}).fit_transform(reduced)
    # Freeze this world transform along with the reference, never rescale on append.
    coords = coords - coords.mean(axis=0)
    spread = max(float(np.std(coords)), 0.1)
    coords *= CELL * max(math.sqrt(len(features)) / 4, 1) / spread
    return reduced.astype(np.float32), coords.astype(np.float32), mean, components


def _interpolator(reference, coords):
    k = min(8, len(reference))
    if len(reference) < 64:
        from scipy.spatial import cKDTree
        index = cKDTree(reference)
        def query(values):
            distances, neighbors = index.query(values, k=k)
            return neighbors, distances
    else:
        from pynndescent import NNDescent
        index = NNDescent(reference, n_neighbors=min(30, len(reference)-1),
                          random_state=SEED, n_jobs=4)
        index.prepare()
        query = lambda values: index.query(values, k=k)
    def interpolate(values):
        neighbors, distances = query(values)
        distances = np.asarray(distances).reshape(len(values), k)
        neighbors = np.asarray(neighbors).reshape(len(values), k)
        weights = 1 / np.maximum(distances, 1e-5) ** 2
        weights /= weights.sum(axis=1, keepdims=True)
        return (coords[neighbors] * weights[:, :, None]).sum(axis=1)
    return interpolate


def arrange(catalog, cancel=lambda: False, progress=lambda message: None, rebuild=False,
            metrics=lambda update: None, settings=None):
    """Numeric references only; all position changes publish in one transaction."""
    settings=normalize(settings) if settings is not None else read_settings(catalog)
    rows = catalog.db.execute("""SELECT id,vector,x,y FROM images
        WHERE active=1 AND vector IS NOT NULL AND model=? ORDER BY id""",
                              (catalog.meta("model"),)).fetchall()
    if not rows:
        return 0
    pending = rows if rebuild else [row for row in rows if row[2] is None]
    if not pending:
        return 0
    if cancel():
        return 0
    reference_name = catalog.meta("reference")
    reference_path = catalog.project / reference_name if reference_name else None
    new_reference=rebuild or reference_path is None or not reference_path.is_file()
    if new_reference:
        progress(tr('Referenzkarte berechnen …'))
        # Stable uniform subsample, with a bounded maximum fit size.
        rng = np.random.default_rng(SEED)
        indices = np.sort(rng.choice(len(rows), min(LANDMARKS, len(rows)), replace=False))
        features = np.stack([np.frombuffer(rows[int(i)][1], dtype=np.float32) for i in indices])
        try:
            reduced, coords, mean, components = _reference(features, metrics, cancel, settings)
        except LayoutCancelled:
            return 0
        if cancel():
            return 0
        ref_ids = np.array([rows[int(i)][0] for i in indices], dtype=np.int64)
        payload = {"features": reduced, "coords": coords, "mean": mean,
                   "components": components, "ids": ref_ids}
        signature = hashlib.sha256(reduced.tobytes() + coords.tobytes() + ref_ids.tobytes()).hexdigest()[:20]
        new_name = f"reference-{signature}.npz"
        with tempfile.NamedTemporaryFile(dir=catalog.project, suffix=".npz", delete=False) as handle:
            temporary = Path(handle.name)
            try:
                np.savez_compressed(handle, **payload)
            except Exception:
                handle.close()
                temporary.unlink(missing_ok=True)
                raise
        temporary.replace(catalog.project / new_name)
    else:
        with np.load(reference_path, allow_pickle=False) as data:
            payload = {key: data[key] for key in data.files}
        new_name = reference_name
    anchors = dict(zip(map(int, payload["ids"]), payload["coords"]))
    interpolate = None
    occupied = set() if rebuild else {(round(row[2] / CELL), round(row[3] / CELL))
                                      for row in rows if row[2] is not None}
    # Include cells of temporarily invalidated/failed images, keeping identities stable.
    if not rebuild:
        occupied.update((round(x / CELL), round(y / CELL)) for x, y in catalog.db.execute(
            "SELECT x,y FROM images WHERE x IS NOT NULL"))
    updates = []
    raw_updates=[]
    cursors = {}
    metrics(PhaseProgress("placement", tr('3/4 · Bilder auf der Karte platzieren'), 0, len(pending)))
    for start in range(0, len(pending), 2048):
        if cancel():
            return 0
        batch = pending[start:start + 2048]
        features = np.stack([np.frombuffer(row[1], dtype=np.float32) for row in batch])
        reduced = (features - payload["mean"]) @ payload["components"].T
        if all(row[0] in anchors for row in batch):
            targets = np.stack([anchors[row[0]] for row in batch])
        else:
            if interpolate is None:
                progress(tr('Suchindex für neue Bilder aufbauen …'))
                metrics(PhaseProgress("index", tr('3/4 · Zuordnung neuer Bilder vorbereiten'), unit=""))
                interpolate = _interpolator(payload["features"], payload["coords"])
            targets = interpolate(reduced)
        for row, target in zip(batch, targets):
            target=anchors.get(row[0],target)
            raw_updates.append((row[0],float(target[0]),float(target[1])))
            cell = _free_cell(target, occupied, cursors)
            occupied.add(cell)
            updates.append((cell[0] * CELL, cell[1] * CELL, row[0]))
        progress(tr('Kartenplätze: {p0:,} / {p1:,}', p0=(min(start + 2048, len(pending))), p1=(len(pending))))
        metrics(PhaseProgress("placement", tr('3/4 · Bilder auf der Karte platzieren'),
                              min(start + 2048, len(pending)), len(pending)))
    if cancel():
        return 0
    try:
        metrics(PhaseProgress("saving", tr('4/4 · Kartenpositionen speichern'), unit=""))
        if rebuild:
            catalog.db.execute("UPDATE images SET x=NULL,y=NULL")
        if new_reference:
            catalog.db.execute("DELETE FROM projection_points")
            catalog.set_meta("projection_generation",catalog.meta("projection_generation",0)+1)
        catalog.db.executemany("INSERT OR REPLACE INTO projection_points VALUES (?,?,?)",raw_updates)
        catalog.db.executemany("UPDATE images SET x=?,y=? WHERE id=?", updates)
        catalog.set_meta("reference", new_name)
        catalog.set_meta("layout_settings",settings)
        catalog.set_meta("projection", {"method": "landmark-umap-ann-grid", "seed": SEED,
            "landmarks": len(payload["ids"]), "cell": CELL, "umap": {**UMAP_OPTIONS,"min_dist":settings["min_dist"],"spread":settings["spread"]},
            "n_neighbors": min(settings["neighbors"], len(payload["ids"]) - 1), "pca_dimensions": len(payload["components"]),
            "ann_neighbors": 8, "versions": {name: metadata.version(name) for name in
                ("umap-learn", "numpy", "scikit-learn", "pynndescent")}})
        catalog.refresh_bounds()
        catalog.bump_revision()
    except Exception:
        catalog.db.rollback()
        raise
    return len(updates)


def ensure_projection_points(catalog,cancel=lambda:False,progress=lambda message:None,metrics=lambda update:None):
    """Recover unrounded coordinates in old projects from their frozen reference."""
    rows=catalog.db.execute("""SELECT i.id,i.vector FROM images i LEFT JOIN projection_points p ON p.id=i.id
        WHERE i.active=1 AND i.vector IS NOT NULL AND i.model=? AND p.id IS NULL ORDER BY i.id""",
        (catalog.meta("model"),)).fetchall()
    if not rows:
        return 0
    name=catalog.meta("reference")
    if not name or not (catalog.project/name).is_file():
        raise ValueError(tr('Projektionsreferenz fehlt. Zuerst die Ähnlichkeitskarte neu anordnen.'))
    with np.load(catalog.project/name,allow_pickle=False) as data:
        payload={key:data[key] for key in data.files}
    anchors=dict(zip(map(int,payload["ids"]),payload["coords"]))
    interpolate=None
    updates=[]
    progress(tr('Freie UMAP-Koordinaten aus der gespeicherten Referenz übernehmen …'))
    for start in range(0,len(rows),2048):
        if cancel():
            return 0
        batch=rows[start:start+2048]
        if all(r[0] in anchors for r in batch):
            targets=np.stack([anchors[r[0]] for r in batch])
        else:
            if interpolate is None:
                metrics(PhaseProgress("index",tr('Gespeicherte Nachbarschaften vorbereiten'),unit=""))
                interpolate=_interpolator(payload["features"],payload["coords"])
            features=np.stack([np.frombuffer(r[1],dtype=np.float32) for r in batch])
            targets=interpolate((features-payload["mean"])@payload["components"].T)
        for row,target in zip(batch,targets):
            target=anchors.get(row[0],target)
            updates.append((row[0],float(target[0]),float(target[1])))
        metrics(PhaseProgress("projection",tr('UMAP-Koordinaten übernehmen'),min(start+2048,len(rows)),len(rows)))
    if cancel():
        return 0
    catalog.db.executemany("INSERT OR REPLACE INTO projection_points VALUES (?,?,?)",updates)
    catalog.db.commit()
    return len(updates)
