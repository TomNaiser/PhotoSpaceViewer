"""100k metadata-only hierarchical treemap benchmark; no source-image inference."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from atlas.catalog import Catalog
from atlas.folder_layout import arrange_folders
from atlas.imaging import thumbnail
from atlas.tiles import manifest,TileRenderer

base=Path(sys.argv[1] if len(sys.argv)>1 else ".atlas-work/folder-benchmark").resolve()
project=base/"project"
source=base/"synthetic-sources"
if (project/"atlas.sqlite").exists():
    raise SystemExit("Use a fresh benchmark directory")
source.mkdir(parents=True,exist_ok=True)
start=time.perf_counter()
with Catalog(project) as catalog:
    catalog.add_root(source)
    thumbnail(Image.new("RGB",(256,256),(60,180,150)),project/"thumbs/shared.jpg")
    rows=[(str(source/f"Gruppe {i//100:04d}"/f"Unterordner {i%5}"/f"{i:06d}.png"),
           123,0,256,256,"thumbs/shared.jpg","synthetic") for i in range(100_000)]
    catalog.db.executemany("INSERT INTO images(path,size,mtime,width,height,thumb,digest) VALUES (?,?,?,?,?,?,?)",rows)
    catalog.bump_revision()
    fixture=time.perf_counter()-start
    tick=time.perf_counter()
    placed=arrange_folders(catalog)
    layout=time.perf_counter()-tick
    assert placed==100_000
    assert catalog.summary()["mapped"]==0
    info=manifest(catalog,"folders")
    catalog.set_meta("view_mode","folders")
    catalog.db.commit()
    queries=[]
    rng=np.random.default_rng(42)
    for _ in range(200):
        x,y=rng.uniform(0,70_000,2)
        tick=time.perf_counter()
        catalog.intersect(x,y,x+1500,y+1500,view="folders")
        queries.append((time.perf_counter()-tick)*1000)
    tick=time.perf_counter()
    assert arrange_folders(catalog)==0
    unchanged=time.perf_counter()-tick
    regions=catalog.db.execute("SELECT count(*) FROM folders").fetchone()[0]
renderer=TileRenderer(project)
tick=time.perf_counter()
renderer.render(info["revision"],info["maxLevel"]-8,0,0,"folders")
cold=(time.perf_counter()-tick)*1000
tick=time.perf_counter()
renderer.render(info["revision"],info["maxLevel"]-8,0,0,"folders")
warm=(time.perf_counter()-tick)*1000
result={"scope":"100k synthetic catalogue entries, 6001 directory groups, real treemap/RTree/overview tile; no actual original files or KI",
        "count":placed,"regions":regions,"fixture_seconds":fixture,"layout_seconds":layout,
        "unchanged_seconds":unchanged,"query_p95_ms":float(np.percentile(queries,95)),
        "overview_cold_ms":cold,"overview_warm_ms":warm}
(base/"result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
print(json.dumps(result,indent=2))
