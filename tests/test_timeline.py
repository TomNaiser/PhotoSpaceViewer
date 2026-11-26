import io
import json
import os
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pytest
from PIL import Image

from atlas.catalog import Catalog
from scripts.verification_support import SyntheticEncoder
from atlas.folder_layout import arrange_folders
from atlas.free_layout import prepare_free_view
from atlas.pipeline import run
from atlas.server import MapServer
from atlas.tiles import TileRenderer,manifest,BACKGROUND
from atlas.timeline import DateFilter,capture_time,date_summary,prepare_dates


@pytest.fixture
def dated_project(tmp_path):
    source,project=tmp_path/'photos',tmp_path/'project'
    source.mkdir()
    for name,date,color in [('a','2020:01:01 12:00:00',(235,30,35)),('b','2020:01:03 18:30:59',(20,40,230)),('c',None,(30,220,40))]:
        exif=Image.Exif()
        if date:
            exif[0x8769]={36867:date}
        else:
            exif[306]='2021:05:05 10:00:00'  # modification time is NOT capture time
        Image.new('RGB',(256,256),color).save(source/f'{name}.jpg',exif=exif)
    with Catalog(project) as c:
        c.add_root(source)
    run(project,SyntheticEncoder())
    prepare_free_view(project)
    with Catalog(project) as c:
        arrange_folders(c)
    return source,project


def test_metadata_uses_capture_time_not_file_or_exif_modification_time(dated_project):
    source,project=dated_project
    assert capture_time(source/'a.jpg')=='2020-01-01T12:00:00'
    assert capture_time(source/'c.jpg') is None
    with Catalog(project) as c:
        before=[tuple(r) for r in c.db.execute('SELECT id,x,y,vector FROM images ORDER BY id')]
        revision=c.meta('revision')
    prepare_dates(project)
    with Catalog(project) as c:
        data=date_summary(c)
        assert data['dated']==2 and data['unknown']==1 and data['pending']==0
        assert data['start']=='2020-01-01T12:00:00' and data['end']=='2020-01-03T18:30:59'
        assert before==[tuple(r) for r in c.db.execute('SELECT id,x,y,vector FROM images ORDER BY id')]
        assert c.meta('revision')==revision
        dates_revision=c.meta('dates_revision')
    prepare_dates(project)
    with Catalog(project) as c:
        assert c.meta('dates_revision')==dates_revision


@pytest.mark.parametrize('view',['similarity','free','folders'])
def test_time_range_filters_counts_hits_and_tiles_without_moving_images(dated_project,view):
    _,project=dated_project
    prepare_dates(project)
    period=DateFilter.from_values(dict(enabled=True,start='2020-01-03T18:30:59',end='2020-01-03T18:30:59'))
    with Catalog(project) as c:
        all_info=manifest(c,view);filtered=manifest(c,view,period)
        assert all_info['mapped']==3 and filtered['mapped']==1 and filtered['mappedTotal']==3
        assert all_info['extent']==filtered['extent']
        all_rows=c.intersect(-1e6,-1e6,1e6,1e6,view=view)
        rows=c.intersect(-1e6,-1e6,1e6,1e6,view=view,date_filter=period)
        assert len(rows)==1 and rows[0]['path'].endswith('b.jpg')
        hidden=next(r for r in all_rows if r['path'].endswith('a.jpg'))
        x=hidden['map_x']+hidden['map_width']/2;y=hidden['map_y']+hidden['map_height']/2
        assert c.hit(x,y,view,period) is None and c.hit(x,y,view) is not None
    renderer=TileRenderer(project)
    info=all_info;scale=info['nativeScale'];px=int((x-info['offsetX'])*scale);py=int((y-info['offsetY'])*scale)
    a=renderer.render(info['revision'],info['maxLevel'],px//256,py//256,view)
    b=renderer.render(info['revision'],info['maxLevel'],px//256,py//256,view,period)
    actual_a=np.array(Image.open(io.BytesIO(a)))[py%256,px%256]
    actual_b=np.array(Image.open(io.BytesIO(b)))[py%256,px%256]
    assert actual_a[0]>180 and actual_b[0]<100
    assert a!=b


def test_unknown_dates_are_explicit_and_stale_metadata_is_not_used(dated_project):
    source,project=dated_project
    prepare_dates(project)
    period=DateFilter.from_values(dict(enabled=True,start='2020-01-03T00:00:00',include_unknown=True))
    with Catalog(project) as c:
        assert c.summary('similarity',period)['mapped']==2
        c.db.execute('UPDATE images SET mtime=mtime+1 WHERE path LIKE ?',('%b.jpg',));c.db.commit()
        assert date_summary(c)['pending']==1
        assert c.summary('similarity',DateFilter.from_values(dict(enabled=True,start='2020-01-03T00:00:00')))['mapped']==0
        assert c.summary('similarity',period)['mapped']==2


def test_metadata_cancellation_is_resumable(dated_project):
    _,project=dated_project
    assert prepare_dates(project,cancel=lambda:True)['cancelled']
    with Catalog(project) as c:
        assert date_summary(c)['pending']==3
    assert not prepare_dates(project)['cancelled']
    with Catalog(project) as c:
        assert date_summary(c)['pending']==0


def test_partial_metadata_progress_is_saved_and_resumed(dated_project,monkeypatch):
    import atlas.timeline as timeline
    _,project=dated_project
    original=timeline.capture_time
    calls=[]
    def read(path):
        calls.append(path)
        return original(path)
    monkeypatch.setattr(timeline,'capture_time',read)
    assert prepare_dates(project,cancel=lambda:len(calls)>=1)['cancelled']
    with Catalog(project) as c:
        assert date_summary(c)['analysed']==1 and date_summary(c)['pending']==2
    prepare_dates(project)
    assert len(calls)==3


@pytest.mark.parametrize('values',[{'start':'bad'}, {'enabled':True,'start':'2020-02-02T00:00:00','end':'2020-01-01T00:00:00'}, {'start':'2020-01-01T00:00:00Z'}, {'enabled':1}])
def test_invalid_periods_are_rejected(values):
    with pytest.raises(ValueError):
        DateFilter.from_values(values)


def test_timeline_http_and_saved_filter(dated_project):
    _,project=dated_project
    prepare_dates(project)
    values=dict(enabled=True,start='2020-01-03T18:30:59',end='2020-01-03T18:30:59',include_unknown=False)
    with Catalog(project) as c:
        c.set_meta('timeline_filter',values);c.db.commit()
    server=MapServer(project)
    try:
        data=json.load(urlopen(server.url+'timeline'))
        assert data['filter']==values and data['dated']==2
        info=json.load(urlopen(server.url+'manifest?timeline=1&from=2020-01-03T18:30:59&to=2020-01-03T18:30:59'))
        assert info['mapped']==1
        with pytest.raises(HTTPError) as error:
            urlopen(server.url+'manifest?timeline=1&from=wrong')
        assert error.value.code==400
    finally:
        server.close()
