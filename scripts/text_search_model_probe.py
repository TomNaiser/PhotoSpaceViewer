"""Offline compatibility/DE/EN probe with generated shapes and pinned real weights."""
import argparse
import json
import os
from pathlib import Path
import socket
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import torch
from PIL import Image, ImageDraw
from safetensors import safe_open
from transformers import SiglipConfig, SiglipVisionModel
from atlas.catalog import Catalog
from atlas.embedding import SiglipEncoder, MODEL_KEY
from atlas import text_search

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--text-cache', type=Path, default=Path('.atlas-work/text-models'))
args = parser.parse_args()
root = Path('.atlas-work/text-model-probe').resolve()
root.mkdir(parents=True, exist_ok=True)
real_connect = socket.socket.connect
def offline(sock,address):
    raise AssertionError('Offline model probe attempted a network connection')
socket.socket.connect = offline

# Resolve the existing image cache before switching the optional model's cache.
image_encoder = SiglipEncoder(device='cpu',progress=lambda message: print(message,flush=True))
os.environ['BILDERATLAS_MODEL_CACHE'] = str(args.text_cache.resolve())
started = time.monotonic()
text_encoder = text_search.TextEncoder(device='cpu',progress=lambda message: print(message,flush=True))
load_seconds = time.monotonic()-started
names, images = [], []
for color, fill in [('red',(220,20,30)),('blue',(20,60,220)),('green',(20,150,30))]:
    for shape in ('circle','square','triangle'):
        image = Image.new('RGB',(256,256),'white')
        draw = ImageDraw.Draw(image)
        if shape == 'circle':
            draw.ellipse((48,48,208,208),fill=fill)
        elif shape == 'square':
            draw.rectangle((48,48,208,208),fill=fill)
        else:
            draw.polygon([(128,35),(220,215),(36,215)],fill=fill)
        names.append(color+' '+shape)
        images.append(image)
        image.save(root / (color+'-'+shape+'.png'))
features = image_encoder.encode(images)

directory = text_search.snapshot()
config = SiglipConfig.from_dict(json.loads((directory/'config.json').read_text()))
with torch.device('meta'):
    partner = SiglipVisionModel(config.vision_config)
with safe_open(str(directory/'model.safetensors'),framework='pt',device='cpu') as weights:
    state = {key.removeprefix('vision_model.'): weights.get_tensor(key)
             for key in weights.keys() if key.startswith('vision_model.')}
    partner.load_state_dict(state,strict=True,assign=True)
partner.embeddings.position_ids = torch.arange((224//16)**2).expand((1,-1))
partner.eval()
pixels = torch.stack([image_encoder.processor(image) for image in images])
with torch.inference_mode():
    reference = torch.nn.functional.normalize(partner(pixel_values=pixels).pooler_output,dim=-1).numpy()
agreement = np.sum(reference*features,axis=1)
assert float(agreement.min()) > .9999, agreement

project = root/'project'
with Catalog(project) as c:
    c.db.execute('DELETE FROM images')  # This probe's own generated catalogue only.
    for index,(name,feature) in enumerate(zip(names,features),1):
        c.db.execute('INSERT INTO images(id,path,size,mtime,model,vector) VALUES (?,?,1,1,?,?)',
            (index,str(root/(name.replace(' ','-')+'.png')),MODEL_KEY,feature.tobytes()))
    c.db.commit()
queries = [
    ('a red circle on a white background','red circle'),
    ('ein roter Kreis auf weißem Hintergrund','red circle'),
    ('a blue square on a white background','blue square'),
    ('ein blaues Quadrat auf weißem Hintergrund','blue square'),
    ('a green triangle on a white background','green triangle'),
    ('ein grünes Dreieck auf weißem Hintergrund','green triangle'),
]
results = []
for query,expected in queries:
    started = time.monotonic()
    result = text_search.search(project,text_encoder,query,limit=3)
    labels = [Path(hit['path']).stem.replace('-',' ') for hit in result['hits']]
    results.append({'query':query,'expected':expected,'top3':labels,'seconds':time.monotonic()-started})
    assert labels[0] == expected, results[-1]

gpu_agreement = None
if torch.cuda.is_available():
    cuda_encoder = text_search.TextEncoder(device='auto')
    cpu_vector = text_encoder.encode(queries[0][0])
    gpu_vector = cuda_encoder.encode(queries[0][0])
    gpu_agreement = float(cpu_vector @ gpu_vector)
    assert gpu_agreement > .999

report = {'scope':'9 generated colored shapes, real CPU/GPU inference and offline socket guard; not a user-photo quality benchmark',
    'image_model':MODEL_KEY,'text_model':text_search.TEXT_KEY,'text_load_cpu_seconds':load_seconds,
    'image_tower_cosines':agreement.tolist(),'queries':results,'cpu_gpu_text_cosine':gpu_agreement,
    'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    'weight_bytes':(directory/'model.safetensors').stat().st_size,'passed':True}
(root/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
