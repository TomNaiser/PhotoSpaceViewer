import json
import threading

import numpy as np
import pytest

from atlas.catalog import Catalog
from atlas.embedding import MODEL_KEY
from atlas.model_store import ModelLoadCancelled
from atlas import text_search as text


def vector(index):
    result = np.zeros(768, dtype=np.float32)
    result[index] = 1
    return result


def add(catalog, image_id, feature, model=MODEL_KEY, active=1):
    catalog.db.execute('INSERT INTO images(id,path,size,mtime,model,vector,active,x,y,width,height) VALUES (?,?,1,1,?,?,?,?,0,100,100)',
        (image_id, f'C:/Fotos ü/{image_id}.jpg', model, feature, active, image_id * 256))


def test_ranking_is_read_only_stable_and_excludes_incompatible_images(tmp_path):
    with Catalog(tmp_path) as catalog:
        for image_id in (2, 1):
            add(catalog, image_id, vector(0).tobytes())
        add(catalog, 3, vector(1).tobytes())
        add(catalog, 4, vector(0).tobytes(), model='demo:color')
        add(catalog, 5, vector(0).tobytes(), model=MODEL_KEY + '-other-revision')
        add(catalog, 6, vector(0).tobytes(), active=0)
        for image_id, value in enumerate((b'bad', np.full(768, np.nan, dtype=np.float32).tobytes(), vector(0).tobytes()[:4], bytes(3072)), 7):
            add(catalog, image_id, value)
        catalog.db.commit()
        before = list(catalog.db.iterdump())
        result = text.rank_vectors(catalog, vector(0), limit=3)
        assert [hit['id'] for hit in result['hits']] == [1, 2, 3]
        assert result['invalid'] == 4 and result['scanned'] == 7
        assert result['hits'][0]['score'] == pytest.approx(1)
        assert list(catalog.db.iterdump()) == before
        assert all('vector' not in hit for hit in result['hits'])


def test_batched_ranking_can_cancel_and_resume_without_writes(tmp_path):
    with Catalog(tmp_path) as catalog:
        for image_id in range(1, 601):
            add(catalog, image_id, vector(image_id % 2).tobytes())
        catalog.db.commit()
        stop = threading.Event()
        updates = []
        def progress(update):
            updates.append(update)
            stop.set()
        with pytest.raises(ModelLoadCancelled):
            text.rank_vectors(catalog, vector(0), cancel=stop.is_set, metrics=progress)
        assert updates[-1].completed == 256
        result = text.rank_vectors(catalog, vector(0), limit=5)
        assert [hit['id'] for hit in result['hits']] == [2, 4, 6, 8, 10]


def test_optional_score_collection_is_not_limited_to_displayed_hits(tmp_path):
    with Catalog(tmp_path) as catalog:
        for image_id in range(1,251):
            add(catalog,image_id,vector(image_id % 2).tobytes())
        catalog.db.commit()
        result=text.rank_vectors(catalog,vector(0),limit=100,collect_scores=True)
    assert len(result['hits'])==100 and len(result['scores'])==250
    assert sum(score>=.5 for score in result['scores'].values())==125
    assert result['scores'][250]==1


@pytest.mark.parametrize('query', ['', '  ', None, 'x' * 513])
def test_invalid_search_text(query):
    with pytest.raises(ValueError):
        text.validate_query(query)


def test_no_image_model_is_loaded_for_search_and_demo_is_rejected(tmp_path):
    class Encoder:
        def encode(self, query, cancel):
            assert query == 'Hund im Schnee'
            return vector(0)
    with Catalog(tmp_path) as catalog:
        add(catalog, 1, vector(0).tobytes(), model='demo:color')
        catalog.db.commit()
    with pytest.raises(ValueError, match='SigLIP'):
        text.search(tmp_path, Encoder(), 'Hund im Schnee')
    with Catalog(tmp_path) as catalog:
        add(catalog, 2, vector(0).tobytes())
        catalog.db.commit()
    result = text.search(tmp_path, Encoder(), ' Hund im Schnee ')
    assert result['hits'][0]['id'] == 2
    assert result['image_model'] == MODEL_KEY


def test_missing_extra_is_actionable_and_never_downloads(monkeypatch):
    monkeypatch.setattr(text, 'available', lambda: False)
    with pytest.raises(RuntimeError, match='pip install'):
        text.resolve_assets(download=True)


@pytest.mark.parametrize('download', [False, True])
def test_cached_text_assets_stay_offline(tmp_path, monkeypatch, download):
    import huggingface_hub
    monkeypatch.setenv('BILDERATLAS_MODEL_CACHE', str(tmp_path))
    monkeypatch.setattr(text, 'require_packages', lambda: None)
    calls = []
    def resolve(repo, filename, **options):
        assert options['local_files_only'] is True
        assert repo == text.TEXT_MODEL_ID and options['revision'] == text.TEXT_REVISION
        calls.append(filename)
        return str(text.snapshot() / filename)
    monkeypatch.setattr(huggingface_hub, 'hf_hub_download', resolve)
    assert text.resolve_assets(download=download) == text.snapshot()
    assert calls == list(text.TEXT_FILES)


def test_missing_weights_never_implicitly_download_and_partial_is_not_ready(tmp_path, monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    monkeypatch.setenv('BILDERATLAS_MODEL_CACHE', str(tmp_path))
    monkeypatch.setattr(text, 'require_packages', lambda: None)
    def resolve(*args, **options):
        assert options['local_files_only']
        raise LocalEntryNotFoundError('missing')
    monkeypatch.setattr(huggingface_hub, 'hf_hub_download', resolve)
    with pytest.raises(RuntimeError, match='Textmodell'):
        text.resolve_assets()
    text.snapshot().mkdir(parents=True)
    for name in text.TEXT_FILES[:-1]:
        (text.snapshot() / name).write_text('{}')
    assert not text.weights_available()
    (text.snapshot() / text.TEXT_FILES[-1]).write_bytes(b'fixture')
    assert text.weights_available()


def test_explicit_download_reports_bytes_and_can_cancel(monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError
    monkeypatch.setattr(text, 'require_packages', lambda: None)
    stop = threading.Event()
    updates = []
    def resolve(*args, **options):
        if options['local_files_only']:
            raise LocalEntryNotFoundError('missing')
        with options['tqdm_class'](total=1024) as bar:
            bar.update(512)
            stop.set()
            bar.update(512)
    monkeypatch.setattr(huggingface_hub, 'hf_hub_download', resolve)
    with pytest.raises(ModelLoadCancelled):
        text.resolve_assets(download=True, cancel=stop.is_set, metrics=updates.append)
    assert any(update.completed == 512 and update.total == 1024 for update in updates)


def test_actual_text_loader_uses_only_text_tensors_and_local_tokenizer(tmp_path, monkeypatch):
    torch = pytest.importorskip('torch')
    transformers = pytest.importorskip('transformers')
    from safetensors.torch import save_file
    config = transformers.SiglipTextConfig(vocab_size=16, hidden_size=8, intermediate_size=16,
        num_hidden_layers=1, num_attention_heads=2)
    reference = transformers.SiglipTextModel(config).eval()
    state = {'text_model.' + key: value for key, value in reference.state_dict().items()}
    state['vision_model.deliberately_not_loaded'] = torch.ones(1)
    save_file(state, str(tmp_path / 'model.safetensors'))
    (tmp_path / 'config.json').write_text(json.dumps({'model_type':'siglip', 'text_config': config.to_dict()}))
    monkeypatch.setattr(text, 'resolve_assets', lambda *args: tmp_path)
    class Tokenizer:
        def __call__(self, values, **options):
            assert values == ['hund im schnee']
            assert options['max_length'] == 64 and options['padding'] == 'max_length'
            return {'input_ids': torch.ones((1, 64), dtype=torch.long), 'attention_mask': torch.zeros((1,64))}
    def tokenizer(path, **options):
        assert options == {'local_files_only':True, 'trust_remote_code':False}
        return Tokenizer()
    monkeypatch.setattr(transformers.AutoTokenizer, 'from_pretrained', tokenizer)
    encoder = text.TextEncoder(device='cpu')
    result = encoder.encode('Hund im Schnee')
    assert result.shape == (8,) and np.linalg.norm(result) == pytest.approx(1)
    with torch.inference_mode():
        expected = reference(input_ids=torch.ones((1,64), dtype=torch.long)).pooler_output[0]
        expected = (expected / expected.norm()).numpy()
    np.testing.assert_allclose(result, expected, atol=1e-6)
