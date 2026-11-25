import io
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from PIL import Image
import pytest

from atlas.catalog import Catalog
from atlas.search_filter import SearchScoreCache, SearchScores, SearchFilter, automatic_threshold, validate_threshold
from atlas.server import MapServer
from atlas.tiles import TileRenderer, manifest, BACKGROUND
from atlas.timeline import DateFilter, DATE_VERSION


@pytest.fixture
def project(tmp_path):
    source, project = tmp_path/'generated', tmp_path/'project'
    source.mkdir()
    project.mkdir()
    (project/'thumbs').mkdir()
    with Catalog(project) as c:
        for index,color in enumerate(((220,20,30),(20,180,40),(20,40,220)),1):
            original=source/f'{index}.png'
            image=Image.new('RGB',(64,64),color)
            image.save(original)
            image.save(project/'thumbs'/f'{index}.png')
            size,mtime=original.stat().st_size,original.stat().st_mtime_ns
            x=(index-1)*300
            c.db.execute('INSERT INTO images(id,path,size,mtime,digest,width,height,thumb,x,y) VALUES (?,?,?,?,?,64,64,?,?,0)',
                (index,str(original),size,mtime,str(index),f'thumbs/{index}.png',x))
            c.db.execute('INSERT INTO free_positions VALUES (?,?,0)',(index,x))
            c.db.execute('INSERT INTO free_bounds VALUES (?,?,?,0,256)',(index,x,x+256))
            c.db.execute('INSERT INTO folder_positions VALUES (?,?,0,256,256)',(index,x))
            c.db.execute('INSERT INTO folder_bounds VALUES (?,?,?,0,256)',(index,x,x+256))
            c.db.execute('INSERT INTO image_dates VALUES (?,?,?,?,?,?,?)',
                (index,size,mtime,f'2020-01-0{index}T00:00:00',DATE_VERSION,None,'EXIF'))
        c.db.execute("INSERT INTO folders VALUES (1,?,'generated',0,0,0,856,256,3,'#778899')",(str(source),))
        c.db.execute('INSERT INTO folder_regions VALUES (1,0,856,0,256)')
        c.refresh_bounds()
        c.db.commit()
    return project


@pytest.mark.parametrize('value',[float('nan'),float('inf'),-1.01,1.01,True,'0.5',None])
def test_invalid_thresholds(value):
    with pytest.raises(ValueError):
        validate_threshold(value)


@pytest.mark.parametrize('values', [[], [.11959], [.11959]*20, [-.11959]*20, [0]*20])
def test_auto_threshold_handles_empty_tiny_and_flat_scores(values):
    cutoff=automatic_threshold(values)
    assert -1 <= cutoff <= 1 and np.isfinite(cutoff)
    if values:
        assert all(value>=cutoff for value in values)
        assert abs(cutoff-max(values)) < .00010001


@pytest.mark.parametrize('high_count', [1, 100, 900])
def test_auto_threshold_separates_clear_groups_even_if_most_images_match(high_count):
    scores=np.array([.1]*(1000-high_count)+[.8]*high_count)
    cutoff=automatic_threshold(scores)
    assert .1 < cutoff < .8
    assert np.count_nonzero(scores>=cutoff)==high_count
    # Changing a query's score range must not impose a fixed cosine cutoff.
    shifted=scores*.2-.4
    assert np.count_nonzero(shifted>=automatic_threshold(shifted))==high_count


def test_auto_threshold_uses_strong_tail_when_no_clear_groups_exist():
    values=np.random.default_rng(42).normal(.07,.02,23378)
    values=np.concatenate((values,np.linspace(.2,.3,25)))
    cutoff=automatic_threshold(values)
    count=np.count_nonzero(values>=cutoff)
    assert .10 < cutoff < .15
    assert 25 <= count < 400
    assert np.count_nonzero(values>=cutoff) == np.count_nonzero(values[::-1]>=automatic_threshold(values[::-1]))


def test_score_cache_keeps_all_matches_above_threshold_and_bounds_history():
    cache=SearchScoreCache(capacity=2)
    scores={index:round(.9-index*.001,4) for index in range(250)}
    token=cache.put(scores)
    scores.clear()
    filtered=cache.filter(token,.7)
    assert filtered.count==201, 'Map membership must include hits beyond the best 100'
    assert cache.from_query({'search':[filtered.request_key]}).key==filtered.key
    assert cache.filter(token,.8).key!=filtered.key
    assert cache.filter(token,.7).key==filtered.key
    cache.put({1:0})
    cache.put({2:1})
    with pytest.raises(ValueError):
        cache.filter(token,.7)
    assert filtered.count==201, 'An already captured request keeps its immutable snapshot'


@pytest.mark.parametrize('query',['bad','a:b:c','x:nan','x:inf','x:0x1p999999','x:0x1p+1'])
def test_invalid_or_unknown_filter_keys_are_rejected(query):
    with pytest.raises(ValueError):
        SearchScoreCache().from_query({'search':[query]})


@pytest.mark.parametrize('view',['similarity','free','folders'])
def test_filter_applies_to_counts_spatial_hits_and_density_without_moving_images(project,view):
    selected=SearchFilter(SearchScores({1:.2,2:.5,3:.8}),.5)
    with Catalog(project) as c:
        before=list(c.db.iterdump())
        full=manifest(c,view)
        limited=manifest(c,view,search_filter=selected)
        assert limited['mapped']==2 and limited['mappedTotal']==3
        assert limited['searchActive'] is True
        for key in ('extent','width','height','offsetX','offsetY','nativeScale','maxLevel','revision'):
            assert limited[key]==full[key],key
        assert {row['id'] for row in c.intersect(-100,-100,1000,500,view=view,search_filter=selected)}=={2,3}
        assert c.hit(64,64,view,search_filter=selected) is None
        assert c.hit(364,64,view,search_filter=selected)['id']==2
        dates=DateFilter(start='2020-01-03T00:00:00',enabled=True)
        assert c.summary(view,dates,selected)['mapped']==1
        renderer=TileRenderer(project)
        representatives=[]
        def colors(rows):
            representatives.extend(row['digest'] for row in rows)
            return {}
        renderer.colors.get_many=colors
        renderer._density(c,Image.new('RGB',(256,256)), -128,-128,1000,500,.1,view,search_filter=selected)
        assert set(representatives)=={'2','3'}
        assert list(c.db.iterdump())==before


@pytest.mark.parametrize('view',['similarity','free','folders'])
def test_filtered_pixel_tiles_have_independent_cache_keys_and_restore(project,view):
    selected=SearchFilter(SearchScores({1:.2,2:.5,3:.8}),.5)
    renderer=TileRenderer(project)
    with Catalog(project,readonly=True) as c:
        info=manifest(c,view)
    arguments=(info['revision'],info['maxLevel'],0,0,view)
    full=renderer.render(*arguments)
    filtered=renderer.render(*arguments,search_filter=selected)
    assert full!=filtered
    assert Image.open(io.BytesIO(full)).getpixel((192,192))==(220,20,30)
    assert Image.open(io.BytesIO(filtered)).getpixel((192,192))!=(220,20,30)
    assert renderer.render(*arguments)==full
    assert renderer.render(*arguments,search_filter=selected)==filtered


def test_http_requests_filter_manifest_pixels_and_image_actions(project):
    server=MapServer(project)
    try:
        token=server.search_scores.put({1:.2,2:.5,3:.8})
        key=server.search_scores.filter(token,.5).request_key
        query=urlencode({'search':key})
        data=json.load(urlopen(server.url+'manifest?'+query))
        assert data['mapped']==2 and data['searchActive']
        assert json.load(urlopen(server.url+'hit?x=64&y=64&'+query)) is None
        assert json.load(urlopen(server.url+'hit?x=364&y=64&'+query))['id']==2
        route=f"tile/similarity/{data['revision']}/{data['maxLevel']}/0/0.png"
        raw=urlopen(server.url+route).read()
        hidden=urlopen(server.url+route+'?'+query).read()
        assert raw!=hidden
        for malformed in ('missing:0x1p-1','wrong','missing:nan'):
            with pytest.raises(HTTPError) as error:
                urlopen(server.url+'manifest?'+urlencode({'search':malformed}))
            assert error.value.code==400
    finally:
        server.close()
