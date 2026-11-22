"""Real 100k-vector landmark/PCA/UMAP/ANN/layout test, no source-image inference."""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from atlas.catalog import Catalog
from atlas.layout import arrange

parser = argparse.ArgumentParser()
parser.add_argument("--count", type=int, default=100_000)
parser.add_argument("--directory", type=Path, default=Path(".atlas-work/layout-benchmark"))
args = parser.parse_args()
project = args.directory / "project"
if (project / "atlas.sqlite").exists():
    parser.error("Use a fresh directory")
rng = np.random.default_rng(42)
centers = rng.normal(size=(20, 768)).astype(np.float32)
start = time.perf_counter()
with Catalog(project) as catalog:
    catalog.set_meta("model", "benchmark:synthetic-768d")
    for offset in range(0, args.count, 2048):
        n = min(2048, args.count - offset)
        vectors = centers[np.arange(offset, offset+n) % len(centers)] + rng.normal(0, .15, (n, 768)).astype(np.float32)
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        rows = [(f"synthetic-{offset+i}", 0, 0, 256, 256, "benchmark:synthetic-768d", v.tobytes()) for i,v in enumerate(vectors)]
        catalog.db.executemany("INSERT INTO images(path,size,mtime,width,height,model,vector) VALUES (?,?,?,?,?,?,?)", rows)
        catalog.db.commit()
    created = time.perf_counter() - start
    tick = time.perf_counter()
    placed = arrange(catalog, progress=lambda s: print(s, flush=True))
    seconds = time.perf_counter() - tick
    assert placed == args.count
    assert catalog.db.execute("SELECT count(*) FROM bounds").fetchone()[0] == args.count
    assert catalog.db.execute("SELECT count(*) FROM (SELECT x,y FROM images GROUP BY x,y)").fetchone()[0] == args.count
    old = list(catalog.db.execute("SELECT id,x,y FROM images ORDER BY id LIMIT 100"))
    tick = time.perf_counter()
    assert arrange(catalog) == 0
    unchanged = time.perf_counter() - tick
    assert [tuple(r) for r in old] == [tuple(r) for r in catalog.db.execute("SELECT id,x,y FROM images ORDER BY id LIMIT 100")]
    result = {"scope": "synthetic 768d normalized vectors; real PCA/UMAP/ANN/grid; NO image inference",
              "count": args.count, "python": platform.python_version(), "fixture_seconds": created,
              "layout_seconds": seconds, "unchanged_layout_seconds": unchanged,
              "projection": catalog.meta("projection"), "summary": catalog.summary()}
args.directory.mkdir(parents=True, exist_ok=True)
(args.directory / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
