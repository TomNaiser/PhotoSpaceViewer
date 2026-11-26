import io
import json
import math
from urllib.request import urlopen

import numpy as np
import pytest
from PIL import Image
from scipy.spatial import cKDTree

from atlas.catalog import Catalog
from scripts.verification_support import SyntheticEncoder
from atlas.free_layout import prepare_free_view,current
from atlas.layout_settings import DEFAULTS,normalize
from atlas.packing import Placement,map_scale
from atlas.pipeline import run
from atlas.server import MapServer
from atlas.tiles import manifest,TileRenderer


def assert_no_overlap(positions,gap):
    positions=np.asarray(positions)
    for a,b in cKDTree(positions).query_pairs(math.sqrt(2)*(256+gap)):
        delta=np.abs(positions[a]-positions[b])
        assert delta[0]>=256+gap-1e-8 or delta[1]>=256+gap-1e-8


def test_free_targets_keep_gaps_and_fractional_coordinates():
    p=Placement(16)
    targets=[(.37,1.19),(10_000.75,2000.12),(-6000.3,4400.6)]
    results=[p.place(point) for point in targets]
    np.testing.assert_allclose(np.asarray(results)+128,targets,atol=1e-10)
    assert_no_overlap(results,16)


def test_dense_and_duplicate_targets_never_overlap():
    points=np.zeros((2000,2))
    points[1000:]=np.random.default_rng(42).normal(0,.1,(1000,2))
    p=Placement(20)
    positions=[p.place(point) for point in points]
    assert_no_overlap(positions,20)
    assert len(set(positions))==2000


def test_uniform_scale_does_not_collapse_separate_clusters():
    points=np.repeat([[0.,0.],[10.,0.]],100,axis=0)
    assert map_scale(points)>100


def test_tight_islands_do_not_make_overview_needlessly_huge():
    rng=np.random.default_rng(42)
    points=np.repeat([[0.,0.],[100.,100.]],90,axis=0)+rng.normal(0,.01,(180,2))
    scale=map_scale(points)
    assert np.ptp(points,axis=0).max()*scale<=4*math.sqrt(180)*272+1e-7
    placement=Placement(16)
    assert_no_overlap([placement.place(p*scale) for p in points],16)


@pytest.fixture
def project(tmp_path):
    source,project=tmp_path/"images",tmp_path/"project"
    source.mkdir()
    for i in range(3):
        Image.new("RGB",(96,64),(i*75,140,90)).save(source/f"{i}.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run(project,SyntheticEncoder())
    return source,project


def test_legacy_project_uses_unrounded_reference_without_refitting(project,monkeypatch):
    import atlas.layout as layout
    _,path=project
    with Catalog(path) as catalog:
        original=[tuple(r) for r in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]
        catalog.db.execute("DELETE FROM projection_points");catalog.db.commit()
    monkeypatch.setattr(layout,"_reference",lambda *a,**k:pytest.fail("View switch refit UMAP"))
    result=prepare_free_view(path)
    assert result["placed"]==3 and not result["refit"]
    with Catalog(path) as catalog:
        assert [tuple(r) for r in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]==original
        assert current(catalog)
        points=[tuple(r) for r in catalog.db.execute("SELECT x,y FROM free_positions ORDER BY id")]
        revision=catalog.meta("free_revision")
    prepare_free_view(path)
    with Catalog(path) as reopened:
        assert reopened.meta("free_revision")==revision
        assert [tuple(r) for r in reopened.db.execute("SELECT x,y FROM free_positions ORDER BY id")]==points
    assert_no_overlap(points,16)


def test_append_preserves_free_positions_and_spacing(project):
    source,path=project
    prepare_free_view(path)
    with Catalog(path) as catalog:
        original=[tuple(r) for r in catalog.db.execute("SELECT id,x,y FROM free_positions ORDER BY id")]
    Image.new("RGB",(64,96),(50,30,220)).save(source/"new.png")
    run(path,SyntheticEncoder())
    prepare_free_view(path)
    with Catalog(path) as catalog:
        assert [tuple(r) for r in catalog.db.execute("SELECT id,x,y FROM free_positions WHERE id<=3 ORDER BY id")]==original
        assert_no_overlap([tuple(r) for r in catalog.db.execute("SELECT x,y FROM free_positions")],16)


def test_expert_spacing_only_changes_free_layout(project):
    _,path=project
    prepare_free_view(path)
    with Catalog(path) as catalog:
        original=[tuple(r) for r in catalog.db.execute("SELECT id,x,y,vector FROM images ORDER BY id")]
        reference=catalog.meta("reference")
    settings={**DEFAULTS,"gap":40,"scale":1.7}
    result=prepare_free_view(path,settings=settings)
    assert not result["refit"]
    with Catalog(path) as catalog:
        assert [tuple(r) for r in catalog.db.execute("SELECT id,x,y,vector FROM images ORDER BY id")]==original
        assert catalog.meta("reference")==reference
        assert catalog.meta("layout_settings")==settings
        assert_no_overlap([tuple(r) for r in catalog.db.execute("SELECT x,y FROM free_positions")],40)


def test_expert_projection_changes_use_cached_vectors(project):
    _,path=project
    with Catalog(path) as catalog:
        features=[tuple(r) for r in catalog.db.execute("SELECT id,vector FROM images ORDER BY id")]
        generation=catalog.meta("projection_generation")
    result=prepare_free_view(path,settings={**DEFAULTS,"neighbors":12,"min_dist":.3})
    assert result["refit"]
    with Catalog(path) as catalog:
        assert catalog.meta("projection_generation")==generation+1
        assert [tuple(r) for r in catalog.db.execute("SELECT id,vector FROM images ORDER BY id")]==features
        assert catalog.meta("projection")["umap"]["min_dist"]==.3


def test_explicit_rearrange_keeps_features_and_does_not_scan(project,monkeypatch):
    import atlas.pipeline as pipeline
    _,path=project
    with Catalog(path) as catalog:
        before=[tuple(r) for r in catalog.db.execute('SELECT id,vector,model FROM images ORDER BY id')]
        generation=catalog.meta('projection_generation')
    monkeypatch.setattr(pipeline,'run',lambda *a,**k:pytest.fail('Rearrange imported images'))
    result=prepare_free_view(path,rebuild=True)
    assert result['refit']
    with Catalog(path) as catalog:
        assert catalog.meta('projection_generation')==generation+1
        assert before==[tuple(r) for r in catalog.db.execute('SELECT id,vector,model FROM images ORDER BY id')]


@pytest.mark.parametrize("values",[{"gap":-1},{"scale":float('nan')},{"neighbors":1},{"min_dist":.9,"spread":.1}])
def test_invalid_parameters_are_rejected(values):
    with pytest.raises(ValueError):
        normalize(values)


def test_cancelled_free_layout_keeps_published_layout(project):
    _,path=project
    prepare_free_view(path)
    with Catalog(path) as catalog:
        before=[tuple(r) for r in catalog.db.execute("SELECT * FROM free_positions ORDER BY id")]
    result=prepare_free_view(path,cancel=lambda:True,settings={**DEFAULTS,"gap":60})
    assert result["cancelled"]
    with Catalog(path) as catalog:
        assert [tuple(r) for r in catalog.db.execute("SELECT * FROM free_positions ORDER BY id")]==before
        assert catalog.meta("layout_settings")["gap"]==16


def test_free_http_hit_native_pixels_and_empty_gap(tmp_path):
    source,path=tmp_path/'originals',tmp_path/'project'
    source.mkdir()
    yy,xx=np.mgrid[:512,:512]
    pixels=np.stack((xx%256,yy%256,(xx+yy)%256),axis=-1).astype(np.uint8)
    Image.fromarray(pixels).save(source/'pixels.png')
    with Catalog(path) as catalog:
        catalog.add_root(source)
    run(path,SyntheticEncoder())
    prepare_free_view(path)
    with Catalog(path) as catalog:
        info=manifest(catalog,'free')
        row=catalog.db.execute('SELECT * FROM free_positions').fetchone()
        assert catalog.hit(row['x']-10,row['y']-10,'free') is None
    scale=info['nativeScale']
    px=math.floor((row['x']-info['offsetX'])*scale+123.5)
    py=math.floor((row['y']-info['offsetY'])*scale+99.5)
    renderer=TileRenderer(path)
    data=renderer.render(info['revision'],info['maxLevel'],px//256,py//256,'free')
    np.testing.assert_array_equal(np.asarray(Image.open(io.BytesIO(data)))[py%256,px%256],pixels[99,123])
    server=MapServer(path)
    try:
        assert json.load(urlopen(server.url+'manifest?view=free'))['mapped']==1
        hit=json.load(urlopen(server.url+f"hit?view=free&x={row['x']+128}&y={row['y']+128}"))
        assert hit['id']==row['id'] and hit['path'].endswith('pixels.png')
        tile=urlopen(server.url+f"tile/free/{info['revision']}/{info['maxLevel']}/{px//256}/{py//256}.png").read()
        assert tile==data
    finally:
        server.close()
