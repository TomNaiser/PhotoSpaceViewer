import socket
import threading

import numpy as np
import pytest

from atlas.catalog import Catalog
from atlas.embedding import MODEL_KEY
from atlas.model_store import ModelLoadCancelled
from atlas import text_search


def vector(index):
    result = np.zeros(768, dtype=np.float32)
    result[index] = 1
    return result


def add(catalog, image_id, value, model=MODEL_KEY, active=1):
    catalog.db.execute('INSERT INTO images(id,path,size,mtime,model,vector,active,x,y,width,height) '
                       'VALUES (?,?,1,1,?,?,?,?,0,100,100)',
                       (image_id, f'C:/generated/Bild ü {image_id}.png', model, value, active, image_id * 256))


def test_image_query_reuses_features_excludes_self_and_preserves_project(tmp_path, monkeypatch):
    monkeypatch.setattr(text_search, 'require_packages', lambda: pytest.fail('Text packages requested'))
    monkeypatch.setattr(socket.socket, 'connect', lambda *_: pytest.fail('Network requested'))
    with Catalog(tmp_path) as catalog:
        add(catalog, 1, vector(0).tobytes())
        add(catalog, 2, (.8 * vector(0) + .6 * vector(1)).tobytes())
        add(catalog, 3, vector(0).tobytes())
        add(catalog, 4, vector(0).tobytes(), model='other-model')
        add(catalog, 5, b'bad')
        add(catalog, 6, vector(0).tobytes(), active=0)
        catalog.db.commit()
        before = list(catalog.db.iterdump())
    result = text_search.similar_images(tmp_path, 1, collect_scores=True)
    assert [hit['id'] for hit in result['hits']] == [3, 2]
    assert result['hits'][0]['score'] == pytest.approx(1)
    assert result['hits'][1]['score'] == pytest.approx(.8)
    assert result['reference_id'] == 1 and result['query'] == 'Bild ü 1.png'
    assert result['scanned'] == 3 and result['invalid'] == 1
    assert set(result['scores']) == {2, 3}
    with Catalog(tmp_path, readonly=True) as catalog:
        assert list(catalog.db.iterdump()) == before


def test_all_similar_scores_are_collected_and_reference_is_never_a_hit(tmp_path):
    with Catalog(tmp_path) as catalog:
        for image_id in range(1, 251):
            add(catalog, image_id, vector(0).tobytes())
        catalog.db.commit()
    result = text_search.similar_images(tmp_path, 1, collect_scores=True)
    assert len(result['hits']) == 100 and len(result['scores']) == 249
    assert 1 not in result['scores']
    assert [hit['id'] for hit in result['hits']] == list(range(2, 102))


def test_reference_can_be_the_only_image(tmp_path):
    with Catalog(tmp_path) as catalog:
        add(catalog, 1, vector(0).tobytes())
        catalog.db.commit()
    result = text_search.similar_images(tmp_path, 1, collect_scores=True)
    assert result['hits'] == [] and result['scores'] == {} and result['scanned'] == 0


@pytest.mark.parametrize('value,model', [(None, MODEL_KEY), (b'bad', MODEL_KEY),
    (np.zeros(768, dtype=np.float32).tobytes(), MODEL_KEY),
    (np.full(768, np.nan, dtype=np.float32).tobytes(), MODEL_KEY),
    (vector(0).tobytes(), 'other-model')])
def test_unusable_reference_is_actionable(tmp_path, value, model):
    with Catalog(tmp_path) as catalog:
        add(catalog, 1, value, model=model)
        catalog.db.commit()
    with pytest.raises(ValueError):
        text_search.similar_images(tmp_path, 1)


def test_missing_reference_and_cancel_are_handled(tmp_path):
    with Catalog(tmp_path):
        pass
    with pytest.raises(ValueError, match='Referenzbild'):
        text_search.similar_images(tmp_path, 4)
    with pytest.raises(ModelLoadCancelled):
        text_search.similar_images(tmp_path, 4, cancel=lambda: True)


def test_image_query_can_cancel_between_batches(tmp_path):
    with Catalog(tmp_path) as catalog:
        for image_id in range(1, 601):
            add(catalog, image_id, vector(0).tobytes())
        catalog.db.commit()
    stop = threading.Event()
    with pytest.raises(ModelLoadCancelled):
        text_search.similar_images(tmp_path, 1, cancel=stop.is_set, metrics=lambda _: stop.set())
