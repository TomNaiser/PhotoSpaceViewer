"""Local-only real encoder test and inference-only timing on synthetic images."""
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import torch
from PIL import Image

from atlas.embedding import SiglipEncoder

project = Path(sys.argv[1] if len(sys.argv) > 1 else ".atlas-work/semantic/project")
encoder = SiglipEncoder(project / "models")
images = [Image.new("RGB", (512, 384), (20+i*6, 180-i*3, 60+i*4)) for i in range(32)]
if encoder.device == "cuda":
    torch.cuda.reset_peak_memory_stats()
encoder.encode(images[:2])
if encoder.device == "cuda":
    torch.cuda.synchronize()
start = time.perf_counter()
features = encoder.encode(images)
if encoder.device == "cuda":
    torch.cuda.synchronize()
seconds = time.perf_counter() - start
assert features.shape == (32, 768) and np.isfinite(features).all()
np.testing.assert_allclose(np.linalg.norm(features, axis=1), 1, atol=1e-4)
cpu = SiglipEncoder(project / "models", device="cpu")
reference = cpu.encode(images[:2])
agreement = np.sum(reference * features[:2], axis=1)
assert np.all(agreement > .99), agreement
result = {"scope": "32 generated images, local model, preprocessing + inference; excludes file decoding and layout",
          "model": encoder.key, "device": encoder.device, "torch": torch.__version__,
          "gpu": torch.cuda.get_device_name(0) if encoder.device == "cuda" else None,
          "batch": 32, "seconds": seconds, "images_per_second": 32 / seconds,
          "cpu_gpu_cosine": agreement.tolist(),
          "cuda_peak_allocated_bytes": torch.cuda.max_memory_allocated() if encoder.device == "cuda" else 0}
target = Path(".atlas-work/gpu-result.json")
target.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
