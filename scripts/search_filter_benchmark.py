"""100k synthetic catalogue/scores: filter and renderer data path, no inference."""
import json
from pathlib import Path
import platform
import sys
import tempfile
import time
import tracemalloc

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from atlas.catalog import Catalog
from atlas.search_filter import SearchScoreCache
from atlas.tiles import TileRenderer,manifest

root=Path('.atlas-work/search-filter-benchmark').resolve()
root.mkdir(parents=True,exist_ok=True)
project=Path(tempfile.mkdtemp(prefix='catalogue-',dir=root))
count=100_000
with Catalog(project) as c:
    c.db.executemany('INSERT INTO images(id,path,size,mtime,width,height,x,y,digest) VALUES (?,?,1,1,64,64,?,?,?)',
        ((index,f'generated/{index}.png',(index%400)*300,(index//400)*300,str(index)) for index in range(1,count+1)))
    c.refresh_bounds()
    c.db.commit()
    tracemalloc.start()
    cache=SearchScoreCache()
    started=time.perf_counter()
    token=cache.put({index:(index%1000)/1000 for index in range(1,count+1)})
    score_seconds=time.perf_counter()-started
    filtered=cache.filter(token,.5)
    automatic=filtered.scores.automatic_threshold
    automatic_count=cache.filter(token,automatic).count
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert filtered.count==50_000
    started=time.perf_counter()
    info=manifest(c,search_filter=filtered)
    manifest_seconds=time.perf_counter()-started
    assert info['mapped']==50_000
    timings=[]
    rng=np.random.default_rng(42)
    for _ in range(30):
        x,y=int(rng.integers(0,398))*300,int(rng.integers(0,248))*300
        started=time.perf_counter()
        rows=c.intersect(x,y,x+600,y+600,search_filter=filtered)
        timings.append(time.perf_counter()-started)
        assert all(filtered.scores.scores[row['id']]>=.5 for row in rows)
renderer=TileRenderer(project)
renderer.colors.get_many=lambda rows: {row['digest']:(120,160,200) for row in rows}
started=time.perf_counter()
renderer.render(0,0,0,0,search_filter=filtered)
render_seconds=time.perf_counter()-started
result={'scope':'100k synthetic catalogue and scalar scores; no image files, vectors or inference',
    'python':sys.version,'platform':platform.platform(),'cpu':platform.processor(),
    'count':count,'matched':filtered.count,'score_cache_peak_traced_bytes':peak,
    'score_cache_with_auto_seconds':score_seconds,'automatic_threshold':automatic,'automatic_matched':automatic_count,
    'filtered_manifest_seconds':manifest_seconds,'spatial_query_p95_ms':float(np.percentile(timings,95)*1000),
    'cold_filtered_overview_tile_seconds':render_seconds,'project':str(project),'passed':True}
(root/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2),flush=True)
