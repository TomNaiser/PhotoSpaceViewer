from __future__ import annotations
from .i18n import tr

import os
import stat
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .catalog import Catalog, canonical, separated
from .imaging import fingerprint, load_rgb, thumbnail
from .layout import arrange
from .progress import PhaseProgress
from .heic import readable_rows, MISSING_MESSAGE
from .embedding import MODEL_KEY

EXTENSIONS = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".webp", ".bmp", ".tif", ".tiff",
              ".gif", ".avif", ".heic", ".heif", ".heics", ".heifs", ".hif"}


def _prepare(row, project):
    try:
        path = Path(row["path"])
        image = load_rgb(path)
        digest = fingerprint(path)
        info = path.stat()
        if (info.st_size, info.st_mtime_ns) != (row["size"], row["mtime"]):
            raise ValueError(tr('Datei während des Imports verändert; erneut aktualisieren.'))
        name = f"thumbs/{digest}.jpg"
        target = project / name
        if not target.exists():
            thumbnail(image, target)
        width, height = image.size
        image.thumbnail((512, 512))
        return image, (row, digest, name, width, height), None
    except (OSError, ValueError, ImageError) as error:
        return None, (row,), str(error)


def reparse(path: Path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) &
                                    getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def scan(catalog, cancel=lambda: False, progress=lambda message: None, metrics=lambda update: None):
    metrics(PhaseProgress("scan", tr('1/4 · Fotoordner durchsuchen')))
    token = uuid.uuid4().hex
    result = {"seen": 0, "changed": 0, "removed": 0, "errors": [], "cancelled": False}
    for root in catalog.roots():
        separated(root, catalog.project)
        if not root.is_dir() or reparse(root):
            result["errors"].append(tr('Quelle nicht verfügbar: {p0}', p0=(root)))
            continue
        complete = True

        def walk_error(error):
            nonlocal complete
            complete = False
            result["errors"].append(str(error))

        for directory, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
            if cancel():
                result["cancelled"] = True
                catalog.db.commit()
                return result
            safe_dirs = []
            for name in sorted(dirs):
                try:
                    if not reparse(Path(directory) / name):
                        safe_dirs.append(name)
                except OSError as error:
                    walk_error(error)
            dirs[:] = safe_dirs
            for name in sorted(files):
                if cancel():
                    result["cancelled"] = True
                    catalog.db.commit()
                    return result
                path = Path(directory) / name
                if path.suffix.lower() not in EXTENSIONS:
                    continue
                try:
                    if reparse(path):
                        continue
                    info = path.stat()
                    resolved = str(canonical(path))
                    before = catalog.db.execute("SELECT size,mtime,active FROM images WHERE path=?", (resolved,)).fetchone()
                    changed = before is None or tuple(before[:2]) != (info.st_size, info.st_mtime_ns)
                    if before is None:
                        catalog.db.execute("INSERT INTO images(path,size,mtime,seen) VALUES (?,?,?,?)",
                                           (resolved, info.st_size, info.st_mtime_ns, token))
                    elif changed:
                        catalog.db.execute("""UPDATE images SET size=?,mtime=?,seen=?,active=1,
                            digest=NULL,thumb=NULL,vector=NULL,model=NULL,error=NULL WHERE path=?""",
                                           (info.st_size, info.st_mtime_ns, token, resolved))
                    else:
                        catalog.db.execute("UPDATE images SET active=1,seen=? WHERE path=?", (token, resolved))
                    result["seen"] += 1
                    result["changed"] += int(changed)
                    if result["seen"] % 256 == 0:
                        catalog.db.commit()
                        progress(tr('Dateien prüfen: {p0:,}', p0=(result['seen'])))
                        metrics(PhaseProgress("scan", tr('1/4 · Fotoordner durchsuchen'), result["seen"]))
                except OSError as error:
                    walk_error(error)
        if complete:
            prefix = str(root)
            if not prefix.endswith(os.sep):
                prefix += os.sep
            cursor = catalog.db.execute("""UPDATE images SET active=0 WHERE active=1
                AND substr(path,1,?)=? AND (seen IS NULL OR seen<>?)""", (len(prefix), prefix, token))
            result["removed"] += cursor.rowcount
        catalog.db.commit()
    metrics(PhaseProgress("scan", tr('1/4 · Fotoordner geprüft'), result["seen"], result["seen"]))
    return result


def run(project, encoder, cancel=lambda: False, progress=lambda message: None, rebuild=False, batch_size=32,
        metrics=lambda update: None):
    from filelock import FileLock

    with FileLock(str(Path(project) / "import.lock"), timeout=0):
        return _run(project, encoder, cancel, progress, rebuild, batch_size, metrics)


def _run(project, encoder, cancel, progress, rebuild, batch_size, metrics):
    if batch_size < 1:
        raise ValueError(tr('Batchgröße muss positiv sein.'))
    started = time.perf_counter()
    report = {"encoded": 0, "reused": 0, "failed": 0, "cancelled": False, "timings": {}}
    with Catalog(project) as catalog:
        previous_model = catalog.meta("model")
        # Previously saved colour-only projects remain readable. Updating is
        # now an explicit conversion to the sole supported AI image model.
        if previous_model and previous_model.startswith("demo:") and encoder.key == MODEL_KEY:
            rebuild = True
        if previous_model and previous_model != encoder.key and not rebuild:
            raise ValueError(tr('Anderes Bildmodell: »Neu anordnen« verwenden, um die Karte vollständig neu zu berechnen.'))
        if not catalog.roots():
            raise ValueError(tr('Zuerst einen Fotoordner hinzufügen.'))
        report["scan"] = scan(catalog, cancel, progress, metrics)
        report["timings"]["scan"] = time.perf_counter() - started
        if report["scan"]["cancelled"]:
            report["cancelled"] = True
            return report
        catalog.refresh_bounds()
        catalog.bump_revision()
        if previous_model != encoder.key:
            # Clear the old model atomically. A cancelled re-embedding never mixes spaces.
            catalog.db.execute("UPDATE images SET vector=NULL,model=NULL,x=NULL,y=NULL")
            catalog.db.execute("DELETE FROM bounds")
            catalog.db.execute("DELETE FROM projection_points")
            catalog.db.execute("DELETE FROM free_positions")
            catalog.db.execute("DELETE FROM free_bounds")
            catalog.set_meta("free_revision",catalog.meta("free_revision",0)+1)
            catalog.set_meta("reference", None)
            catalog.set_meta("model", encoder.key)
            catalog.bump_revision()
        report["reused"] = catalog.db.execute("SELECT count(*) FROM images WHERE active=1 AND model=? AND vector IS NOT NULL",
                                               (encoder.key,)).fetchone()[0]
        pending = catalog.db.execute("""SELECT id,path,size,mtime FROM images
            WHERE active=1 AND (vector IS NULL OR model<>?) ORDER BY id""", (encoder.key,)).fetchall()
        pending, report['skipped_heic'] = readable_rows(pending)
        if report['skipped_heic']:
            progress(tr('{p0:,} HEIC-Dateien übersprungen. {p1}', p0=(report['skipped_heic']), p1=tr(MISSING_MESSAGE)))
        phase = time.perf_counter()
        metrics(PhaseProgress("embedding", tr('2/4 · Bilder analysieren'), 0, len(pending)))
        for start in range(0, len(pending), batch_size):
            if cancel():
                report["cancelled"] = True
                break
            images, items = [], []
            # At most four original decodes plus a single batch of <=512px images.
            with ThreadPoolExecutor(max_workers=min(4, batch_size), thread_name_prefix="atlas-decode") as pool:
                prepared = pool.map(lambda row: _prepare(row, catalog.project), pending[start:start + batch_size])
                for image, item, error in prepared:
                    if error:
                        catalog.db.execute("UPDATE images SET error=? WHERE id=?", (error, item[0]["id"]))
                        report["failed"] += 1
                        progress(tr('Bildfehler: {p0} · {p1}', p0=(item[0]['path']), p1=(error)))
                    else:
                        images.append(image)
                        items.append(item)
            if images:
                vectors = np.asarray(encoder.encode(images), dtype=np.float32)
                if vectors.ndim != 2 or len(vectors) != len(items) or not np.isfinite(vectors).all():
                    raise ValueError(tr('Bildmodell hat ungültige Merkmale geliefert.'))
                for (row, digest, name, width, height), vector in zip(items, vectors):
                    catalog.db.execute("""UPDATE images SET digest=?,thumb=?,width=?,height=?,model=?,vector=?,error=NULL
                        WHERE id=?""", (digest, name, width, height, encoder.key, vector.tobytes(), row["id"]))
                    report["encoded"] += 1
            catalog.db.commit()
            progress(tr('Bildanalyse ({p0}): {p1:,} / {p2:,}', p0=tr(encoder.device), p1=(min(start + batch_size, len(pending))), p2=(len(pending))))
            metrics(PhaseProgress("embedding", tr('2/4 · Bilder analysieren'),
                                  min(start + batch_size, len(pending)), len(pending)))
        report["timings"]["embedding"] = time.perf_counter() - phase
        phase = time.perf_counter()
        if not report["cancelled"]:
            report["placed"] = arrange(catalog, cancel, progress, rebuild, metrics)
            report["cancelled"] = cancel()
        # Refresh deleted/changed rectangles even after a cancelled embedding phase.
        metrics(PhaseProgress("saving", tr('4/4 · Projekt speichern'), unit=""))
        catalog.refresh_bounds()
        catalog.bump_revision()
        report["timings"]["layout"] = time.perf_counter() - phase
        report["total"] = catalog.summary()
        catalog.set_meta("last_run", {**report, "seconds": time.perf_counter() - started})
        catalog.db.commit()
    report["seconds"] = time.perf_counter() - started
    if not report["cancelled"]:
        metrics(PhaseProgress("done", tr('4/4 · Kartierung abgeschlossen'), 1, 1, unit=""))
    return report


def run_folder_import(project, cancel=lambda: False, progress=lambda message: None,
                      metrics=lambda update: None, batch_size=32):
    """Refresh the same catalogue and previews; never load or mutate an encoder."""
    from filelock import FileLock
    from .folder_layout import arrange_folders

    started = time.perf_counter()
    report = {"prepared":0,"failed":0,"cancelled":False}
    with FileLock(str(Path(project)/"import.lock"),timeout=0), Catalog(project) as catalog:
        if not catalog.roots():
            raise ValueError(tr('Zuerst einen Fotoordner hinzufügen.'))
        report["scan"] = scan(catalog,cancel,progress,metrics)
        if report["scan"]["cancelled"]:
            report["cancelled"] = True
            return report
        pending = catalog.db.execute("""SELECT id,path,size,mtime FROM images WHERE active=1
            AND (thumb IS NULL OR width IS NULL OR height IS NULL) ORDER BY id""").fetchall()
        pending, report['skipped_heic'] = readable_rows(pending)
        if report['skipped_heic']:
            progress(tr('{p0:,} HEIC-Dateien übersprungen. {p1}', p0=(report['skipped_heic']), p1=tr(MISSING_MESSAGE)))
        report["reused"] = catalog.db.execute("SELECT count(*) FROM images WHERE active=1 AND thumb IS NOT NULL").fetchone()[0]
        metrics(PhaseProgress("previews",tr('2/4 · Vorschaubilder vorbereiten'),0,len(pending)))
        for start in range(0,len(pending),batch_size):
            if cancel():
                report["cancelled"] = True
                break
            with ThreadPoolExecutor(max_workers=min(4,batch_size),thread_name_prefix="atlas-preview") as pool:
                for image,item,error in pool.map(lambda row:_prepare(row,catalog.project),pending[start:start+batch_size]):
                    row = item[0]
                    if error:
                        catalog.db.execute("UPDATE images SET error=? WHERE id=?",(error,row["id"]))
                        report["failed"] += 1
                        progress(tr('Bildfehler: {p0} · {p1}', p0=(row['path']), p1=(error)))
                    else:
                        _,digest,name,width,height = item
                        catalog.db.execute("""UPDATE images SET digest=?,thumb=?,width=?,height=?,error=NULL WHERE id=?""",
                                           (digest,name,width,height,row["id"]))
                        report["prepared"] += 1
            catalog.db.commit()
            done = min(start+batch_size,len(pending))
            progress(tr('Vorschaubilder: {p0:,} / {p1:,}', p0=(done), p1=(len(pending))))
            metrics(PhaseProgress("previews",tr('2/4 · Vorschaubilder vorbereiten'),done,len(pending)))
        catalog.refresh_bounds()
        catalog.bump_revision()
        if not report["cancelled"]:
            report["placed"] = arrange_folders(catalog,cancel,progress,metrics)
            report["cancelled"] = cancel()
        report["seconds"] = time.perf_counter()-started
        if not report["cancelled"]:
            report["message"] = tr('Ordneransicht bereit · {p0:,} Bilder · {p1:,} Bildfehler', p0=(catalog.summary('folders')['mapped']), p1=(report['failed']))
            metrics(PhaseProgress("done",tr('Ordneransicht gespeichert'),1,1,""))
        catalog.set_meta("last_folder_run",report)
        catalog.db.commit()
    return report


# Pillow's decompression-bomb error is deliberately handled per file.
from PIL.Image import DecompressionBombError as ImageError
