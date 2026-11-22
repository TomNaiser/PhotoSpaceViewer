import io

import numpy as np
import pytest
from PIL import Image

from atlas.catalog import Catalog
from atlas.imaging import thumbnail
from atlas.tiles import TileRenderer,manifest
from atlas.preview_colors import PreviewColors
from atlas.timeline import DateFilter


@pytest.fixture
def red_project(tmp_path):
    project=tmp_path/'project'
    with Catalog(project) as c:
        thumbnail(Image.new('RGB',(256,256),(235,30,35)),project/'thumbs/red.jpg')
        c.db.executemany("""INSERT INTO images(path,size,mtime,width,height,thumb,digest,x,y)
            VALUES (?,0,0,256,256,'thumbs/red.jpg','red',?,?)""",
            [(str(tmp_path/f'{i}.png'),(i%20)*288,(i//20)*288) for i in range(400)])
        c.db.execute('INSERT INTO free_positions SELECT id,x,y FROM images')
        c.db.execute('INSERT INTO free_bounds SELECT id,x,x+256,y,y+256 FROM images')
        c.db.execute('INSERT INTO folder_positions SELECT id,x,y,256,256 FROM images')
        c.db.execute('INSERT INTO folder_bounds SELECT id,x,x+256,y,y+256 FROM images')
        c.db.execute("INSERT INTO folders VALUES (1,'test','test',1,0,0,5760,5760,400,'#70a080')")
        c.db.execute('INSERT INTO folder_regions VALUES (1,0,5760,0,5760)')
        c.refresh_bounds();c.bump_revision()
    return project


@pytest.mark.parametrize('view',['similarity','free','folders'])
def test_dense_overview_uses_picture_colors_instead_of_cyan(red_project,view):
    with Catalog(red_project) as c:
        info=manifest(c,view)
    # All 400 red images fit inside this tile. No original files are present:
    # overview colour must come from the available persistent thumbnails.
    data=TileRenderer(red_project).render(info['revision'],info['maxLevel']-6,0,0,view)
    rgb=np.array(Image.open(io.BytesIO(data)))
    red=(rgb[:,:,0]>180)&(rgb[:,:,1]<70)&(rgb[:,:,2]<80)
    assert red.sum()>100,'Dense red photos became cyan placeholders'


def test_picture_colors_persist_and_memory_is_bounded(tmp_path):
    project=tmp_path/'project'
    project.mkdir()
    rows=[]
    for i,color in enumerate([(235,30,35),(20,40,230),(30,220,40)]):
        thumbnail(Image.new('RGB',(64,64),color),project/f'thumbs/{i}.jpg')
        rows.append({'digest':str(i),'thumb':f'thumbs/{i}.jpg'})
    colors=PreviewColors(project)
    colors.LIMIT=2
    first=colors.get_many(rows)
    assert first['0'][0]>180 and first['1'][2]>180 and first['2'][1]>180
    assert len(colors.memory)==2
    # Prove a new renderer can use persisted colours without decoding again.
    for row in rows:
        (project/row['thumb']).unlink()
    assert PreviewColors(project).get_many(rows)==first


def test_missing_thumbnail_color_is_retried(tmp_path):
    project=tmp_path/'project';project.mkdir()
    cache=PreviewColors(project)
    rows=[{'digest':'later','thumb':'thumbs/later.jpg'}]
    assert cache.get_many(rows)=={}
    thumbnail(Image.new('RGB',(64,64),(20,40,230)),project/rows[0]['thumb'])
    assert cache.get_many(rows)['later'][2]>180


def test_old_cyan_disk_tiles_are_not_reused(red_project):
    with Catalog(red_project) as c:
        info=manifest(c,'free')
    renderer=TileRenderer(red_project)
    level=info['maxLevel']-6
    old=renderer.directory/f"free-{info['revision']}-{level}-0-0.png"
    Image.new('RGB',(256,256),(70,130,140)).save(old)
    actual=renderer.render(info['revision'],level,0,0,'free')
    assert actual!=old.read_bytes()
    assert info['renderVersion']>=2


@pytest.mark.parametrize('view',['similarity','free','folders'])
def test_dense_colors_obey_timeline_and_refresh_after_metadata_update(red_project,view):
    thumbnail(Image.new('RGB',(256,256),(20,40,230)),red_project/'thumbs/blue.jpg')
    with Catalog(red_project) as c:
        c.db.execute("UPDATE images SET thumb='thumbs/blue.jpg',digest='blue' WHERE id>300")
        c.db.execute("""INSERT INTO image_dates SELECT id,size,mtime,
            CASE WHEN id<=300 THEN '2020-01-01T00:00:00' ELSE '2021-01-01T00:00:00' END,
            1,NULL,'EXIF:DateTimeOriginal' FROM images""")
        c.set_meta('dates_revision',1);c.db.commit()
        info=manifest(c,view)
    period=DateFilter.from_values(dict(enabled=True,end='2020-12-31T23:59:59'))
    renderer=TileRenderer(red_project);level=info['maxLevel']-6
    def blue_pixels(data):
        rgb=np.array(Image.open(io.BytesIO(data)))
        return ((rgb[:,:,2]>180)&(rgb[:,:,0]<70)&(rgb[:,:,1]<80)).sum()
    assert blue_pixels(renderer.render(info['revision'],level,0,0,view))>100
    assert blue_pixels(renderer.render(info['revision'],level,0,0,view,period))==0
    with Catalog(red_project) as c:
        c.db.execute("UPDATE image_dates SET captured='2020-01-01T00:00:00'")
        c.set_meta('dates_revision',2);c.db.commit()
    assert blue_pixels(renderer.render(info['revision'],level,0,0,view,period))>100
