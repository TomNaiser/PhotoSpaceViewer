"""100k catalogue/tile benchmark; one synthetic original, no 100k-image inference."""
import argparse
import json
import platform
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image

from atlas.catalog import Catalog
from atlas.imaging import thumbnail
from atlas.tiles import TileRenderer, manifest

parser = argparse.ArgumentParser()
parser.add_argument("--count", type=int, default=100_000)
parser.add_argument("--directory", type=Path, default=Path(".atlas-work/benchmark"))
args = parser.parse_args()
if not 1 <= args.count <= 1_000_000:
    parser.error("count outside supported benchmark range")
project = args.directory / "project"
if (project / "atlas.sqlite").exists():
    parser.error("Use a fresh benchmark directory to preserve previous results")
args.directory.mkdir(parents=True, exist_ok=True)
source = args.directory / "synthetic.png"
Image.new("RGB", (512, 512), (60, 180, 155)).save(source)
metadata = source.stat()
started = time.perf_counter()
with Catalog(project) as catalog:
    thumbnail(Image.open(source), project / "thumbs/shared.jpg")
    width = int(np.ceil(np.sqrt(args.count)))
    rows = [(str(source.resolve()) + f"#synthetic-{i}", metadata.st_size, metadata.st_mtime_ns,
             256, 256, "thumbs/shared.jpg", "synthetic", (i % width)*288, (i // width)*288)
            for i in range(args.count)]
    catalog.db.executemany("""INSERT INTO images(path,size,mtime,width,height,thumb,digest,x,y)
        VALUES (?,?,?,?,?,?,?,?,?)""", rows)
    catalog.refresh_bounds()
    catalog.bump_revision()
    info = manifest(catalog)
    build = time.perf_counter() - started
    timings = []
    rng = np.random.default_rng(42)
    for _ in range(300):
        x, y = rng.uniform(0, width*288, 2)
        tick = time.perf_counter()
        catalog.intersect(x, y, x + 1500, y + 1500)
        timings.append((time.perf_counter() - tick) * 1000)
renderer = TileRenderer(project)
cold, warm = [], []
for level in (info["maxLevel"] - 8, info["maxLevel"] - 4, info["maxLevel"]):
    factor = 2 ** (info["maxLevel"] - level)
    nx, ny = int(np.ceil(info["width"] / factor / 256)), int(np.ceil(info["height"] / factor / 256))
    for x, y in ((nx//2, ny//2), (max(0, nx//2-1), ny//2)):
        tick = time.perf_counter()
        renderer.render(info["revision"], level, x, y)
        cold.append((time.perf_counter() - tick) * 1000)
        tick = time.perf_counter()
        renderer.render(info["revision"], level, x, y)
        warm.append((time.perf_counter() - tick) * 1000)
result = {"scope": "synthetic catalogue + RTree + density/thumbnail tiles; NO 100k original images or embeddings",
          "count": args.count, "python": platform.python_version(), "platform": platform.platform(),
          "sqlite": sqlite3.sqlite_version, "catalogue_seconds": build,
          "query_ms": {"p50": float(np.percentile(timings, 50)), "p95": float(np.percentile(timings, 95)), "max": max(timings)},
          "tile_cold_ms": cold, "tile_warm_ms": warm,
          "thumbnail_lru_bytes": renderer.thumbs.bytes, "original_lru_bytes": renderer.originals.bytes,
          "project_bytes": sum(p.stat().st_size for p in project.rglob("*") if p.is_file())}
(args.directory / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
