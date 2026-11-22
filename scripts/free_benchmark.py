"""100k continuous-layout/RTree benchmark, synthetic coordinates, no inference."""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from atlas.catalog import Catalog
from atlas.free_layout import arrange_free
from atlas.imaging import thumbnail
from atlas.packing import Placement
from atlas.tiles import manifest,TileRenderer

base=Path(sys.argv[1] if len(sys.argv)>1 else '.atlas-work/free-benchmark').resolve()
project=base/'project'
if (project/'atlas.sqlite').exists():
    raise SystemExit('Use a fresh benchmark directory')
rng=np.random.default_rng(42)
count=100_000
centers=rng.normal(0,30,(20,2))
points=centers[np.arange(count)%20]+rng.normal(0,1,(count,2))
with Catalog(project) as catalog:
    catalog.set_meta('model','synthetic')
    thumbnail(Image.new('RGB',(256,256),(60,180,150)),project/'thumbs/shared.jpg')
    catalog.db.executemany("INSERT INTO images(path,size,mtime,width,height,vector,model,thumb,digest) VALUES (?,0,0,256,256,?,?,'thumbs/shared.jpg','synthetic')",
        [(str(base/f'{i}.png'),b'synthetic','synthetic') for i in range(count)])
    catalog.db.executemany('INSERT INTO projection_points VALUES (?,?,?)',[(i+1,*p) for i,p in enumerate(points)])
    catalog.bump_revision()
    tick=time.perf_counter()
    assert arrange_free(catalog)==count
    layout=time.perf_counter()-tick
    print(f'Placed {count:,} synthetic points in {layout:.2f}s',flush=True)
    positions=np.array(catalog.db.execute('SELECT x,y FROM free_positions ORDER BY id').fetchall())
    pairs=cKDTree(positions).query_pairs(math.sqrt(2)*272,output_type='ndarray')
    assert np.all(np.any(np.abs(positions[pairs[:,0]]-positions[pairs[:,1]])>=272-1e-8,axis=1))
    tick=time.perf_counter()
    assert arrange_free(catalog)==0
    unchanged=time.perf_counter()-tick
    info=manifest(catalog,'free')
    x0,x1,y0,y1=info['extent']
    queries=[]
    for _ in range(200):
        x,y=rng.uniform([x0,y0],[x1,y1])
        tick=time.perf_counter();catalog.intersect(x,y,x+1500,y+1500,view='free')
        queries.append((time.perf_counter()-tick)*1000)
    catalog.set_meta('view_mode','free');catalog.db.commit()
renderer=TileRenderer(project)
tick=time.perf_counter()
renderer.render(info['revision'],min(8,info['maxLevel']),0,0,'free')
tile=(time.perf_counter()-tick)*1000
# Deliberately degenerate distribution: every target identical.
tick=time.perf_counter()
p=Placement(16)
duplicates=np.array([p.place((0,0)) for _ in range(count)])
dense=time.perf_counter()-tick
pairs=cKDTree(duplicates).query_pairs(math.sqrt(2)*272,output_type='ndarray')
assert np.all(np.any(np.abs(duplicates[pairs[:,0]]-duplicates[pairs[:,1]])>=272-1e-8,axis=1))
result=dict(scope='100k synthetic projection coordinates; no images, UMAP fitting or inference',count=count,
    layout_seconds=layout,unchanged_seconds=unchanged,query_p95_ms=float(np.percentile(queries,95)),
    overview_tile_ms=tile,identical_100k_seconds=dense,overlaps=0)
(base/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
