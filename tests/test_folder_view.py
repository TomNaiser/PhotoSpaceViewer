import io
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pytest
from PIL import Image

from atlas.catalog import Catalog
from scripts.verification_support import SyntheticEncoder
from atlas.folder_layout import arrange_folders, current
from atlas.pipeline import run, run_folder_import
from atlas.server import MapServer
from atlas.tiles import manifest, TileRenderer


def photo(path,color=(40,130,180),size=(96,64)):
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",size,color).save(path)


@pytest.fixture
def folder_project(tmp_path):
    source,project = tmp_path/"Fotos ü",tmp_path/"project"
    photo(source/"direkt.png")
    photo(source/"Reise & Meer"/"eins.png",(150,90,40))
    photo(source/"Reise & Meer"/"Unterordner"/"zwei.png",(90,140,50),size=(64,96))
    with Catalog(project) as catalog:
        catalog.add_root(source)
    return source,project


def test_folder_import_needs_no_encoder_and_preserves_tree(folder_project):
    source,project=folder_project
    result=run_folder_import(project)
    assert result["prepared"]==3 and result["placed"]==3
    with Catalog(project) as catalog:
        assert catalog.meta("model") is None
        assert catalog.db.execute("SELECT count(*) FROM images WHERE vector IS NOT NULL OR x IS NOT NULL").fetchone()[0]==0
        assert catalog.summary("folders")["mapped"]==3
        assert catalog.summary()["mapped"]==0
        regions=list(catalog.db.execute("SELECT * FROM folders"))
        positions=catalog.db.execute("SELECT i.path,p.* FROM folder_positions p JOIN images i ON i.id=p.id").fetchall()
        for row in positions:
            assert row["width"]>0 and row["height"]>0
            parents=[r for r in regions if Path(row["path"]).is_relative_to(Path(r["path"]))]
            assert parents
            for parent in parents:
                assert row["x"]>=parent["x"]-1e-6 and row["y"]>=parent["y"]-1e-6
                assert row["x"]+row["width"]<=parent["x"]+parent["width"]+1e-6
                assert row["y"]+row["height"]<=parent["y"]+parent["height"]+1e-6
        for i,a in enumerate(positions):
            for b in positions[i+1:]:
                assert a["x"]+a["width"]<=b["x"] or b["x"]+b["width"]<=a["x"] or a["y"]+a["height"]<=b["y"] or b["y"]+b["height"]<=a["y"]


def test_second_layout_never_changes_similarity_positions_or_features(folder_project):
    _,project=folder_project
    run(project,SyntheticEncoder())
    with Catalog(project) as catalog:
        before=[tuple(row) for row in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]
        semantic=manifest(catalog)
        arrange_folders(catalog)
        assert [tuple(row) for row in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]==before
        assert manifest(catalog)==semantic
        saved=[tuple(row) for row in catalog.db.execute("SELECT * FROM folder_positions ORDER BY id")]
    with Catalog(project) as reopened:
        assert current(reopened)
        assert arrange_folders(reopened)==0
        assert [tuple(row) for row in reopened.db.execute("SELECT * FROM folder_positions ORDER BY id")]==saved


def test_folder_update_reuses_previews_and_keeps_existing_similarity_map(folder_project,monkeypatch):
    import atlas.pipeline as pipeline
    source,project=folder_project
    run(project,SyntheticEncoder())
    with Catalog(project) as catalog:
        original=[tuple(row) for row in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]
    monkeypatch.setattr(pipeline,"arrange",lambda *args,**kwargs:pytest.fail("Folder update invoked similarity mapping"))
    photo(source/"Neu"/"neu.png")
    result=run_folder_import(project)
    assert result["prepared"]==1 and result["reused"]==3
    with Catalog(project) as catalog:
        after=[tuple(row) for row in catalog.db.execute("SELECT id,x,y,model,vector FROM images WHERE id<=3 ORDER BY id")]
        assert after==original
        assert catalog.summary("folders")["mapped"]==4
        assert catalog.summary()["mapped"]==3
        photo(source/"Neu"/"noch.png")
    cancelled=run_folder_import(project,cancel=lambda:True)
    assert cancelled["cancelled"]
    with Catalog(project) as catalog:
        assert catalog.summary("folders")["mapped"]==4


def test_folder_native_pixels_and_mode_correct_hit(tmp_path):
    source,project=tmp_path/"originals",tmp_path/"project"
    source.mkdir()
    yy,xx=np.mgrid[:512,:512]
    pixels=np.stack((xx%256,yy%256,(xx+yy)%256),axis=-1).astype(np.uint8)
    Image.fromarray(pixels).save(source/"pixels.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    run_folder_import(project)
    with Catalog(project,readonly=True) as catalog:
        info=manifest(catalog,"folders")
        row=catalog.db.execute("SELECT * FROM folder_positions").fetchone()
        assert catalog.hit(row["x"]+row["width"]/2,row["y"]+row["height"]/2,"folders")["id"]==row["id"]
        assert catalog.hit(row["x"],row["y"],"similarity") is None
    scale=info["nativeScale"]
    # Pick an original pixel centre well away from a tile or picture boundary.
    px=math.floor((row["x"]-info["offsetX"])*scale+123.5*row["width"]*scale/512)
    py=math.floor((row["y"]-info["offsetY"])*scale+99.5*row["height"]*scale/512)
    data=TileRenderer(project).render(info["revision"],info["maxLevel"],px//256,py//256,"folders")
    actual=np.asarray(Image.open(io.BytesIO(data)))[py%256,px%256]
    np.testing.assert_array_equal(actual,pixels[99,123])


def test_folder_endpoints_use_same_image_ids_and_reject_invalid_mode(folder_project):
    _,project=folder_project
    run_folder_import(project)
    server=MapServer(project)
    try:
        info=json.load(urlopen(server.url+"manifest?view=folders"))
        assert info["mapped"]==3 and info["view"]=="folders"
        assert json.load(urlopen(server.url+"manifest"))["mapped"]==0
        regions=json.load(urlopen(server.url+"folders?x0=-100&y0=-100&x1=5000&y1=5000&scale=1"))
        assert regions and all(r["count"]>0 for r in regions)
        tile=urlopen(server.url+f"tile/folders/{info['revision']}/{info['maxLevel']}/0/0.png").read()
        assert tile.startswith(b"\x89PNG")
        with Catalog(project,readonly=True) as catalog:
            row=catalog.db.execute("SELECT * FROM folder_positions LIMIT 1").fetchone()
        hit=json.load(urlopen(server.url+f"hit?view=folders&x={row['x']+row['width']/2}&y={row['y']+row['height']/2}"))
        assert hit["id"]==row["id"]
        with pytest.raises(HTTPError) as error:
            urlopen(server.url+"manifest?view=invalid")
        assert error.value.code==400
    finally:
        server.close()


def test_multiple_sources_and_deep_single_child_chain(tmp_path):
    first,second,project=tmp_path/"first",tmp_path/"second",tmp_path/"project"
    photo(first/"a"/"b"/"c"/"one.png")
    photo(second/"one.png")
    with Catalog(project) as catalog:
        catalog.add_root(first)
        catalog.add_root(second)
    run_folder_import(project)
    with Catalog(project) as catalog:
        assert catalog.summary("folders")["mapped"]==2
        assert catalog.db.execute("SELECT count(*) FROM folders").fetchone()[0]==2
        assert any("a / b / c" in row[0] for row in catalog.db.execute("SELECT label FROM folders"))


def test_folder_background_clips_fractional_tile_edge(tmp_path):
    with Catalog(tmp_path/"project") as catalog:
        catalog.db.execute("INSERT INTO folders VALUES (1,'test','test',1,255.5,0,100,100,1,'#70a080')")
        catalog.db.execute("INSERT INTO folder_regions VALUES (1,255.5,355.5,0,100)")
        tile=Image.new("RGB",(256,256))
        TileRenderer._folder_background(catalog,tile,0,0,256,256,1)
