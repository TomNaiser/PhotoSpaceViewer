"""Synthetic fixtures for tests and benchmarks; never installed with the app."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw


class SyntheticEncoder:
    """Explicitly non-semantic, offline demo and pipeline diagnostic."""

    key = "test:rgb-histogram-8x3:exif-bg101720:l2-v1"
    device = "CPU · synthetic test encoder"

    def encode(self, images):
        vectors = []
        for image in images:
            pixels = np.asarray(image.resize((64, 64))).reshape(-1, 3)
            hist = np.concatenate([np.histogram(pixels[:, i], bins=8, range=(0, 256))[0]
                                   for i in range(3)]).astype(np.float32)
            vectors.append(hist / max(np.linalg.norm(hist), 1e-12))
        return np.asarray(vectors, dtype=np.float32)


def generate(directory, count=180):
    """Generated pictures only; never scans personal folders."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    palettes = [(24, 115, 139), (199, 100, 49), (72, 127, 67), (138, 85, 151), (45, 84, 146), (193, 162, 78)]
    for i in range(count):
        group = i % len(palettes)
        sub = directory / f"Gruppe {group + 1}"
        sub.mkdir(exist_ok=True)
        path = sub / f"Motiv ü {i:05d}.png"
        if path.exists():
            continue
        width, height = (640, 480) if i % 4 else (480, 640)
        base = np.array(palettes[group], dtype=np.float32)
        yy, xx = np.mgrid[:height, :width]
        light = (np.sin(xx / (30 + i % 23)) * 0.07 + yy / height * 0.4 + 0.7)[:, :, None]
        pixels = np.clip(light * base + rng.normal(0, 3, (height, width, 1)), 0, 255).astype(np.uint8)
        image = Image.fromarray(pixels)
        draw = ImageDraw.Draw(image)
        if group % 3 == 0:
            for j in range(6):
                cx = int(rng.integers(60, width - 60)); cy = int(rng.integers(60, height - 60))
                radius = int(rng.integers(20, 70))
                draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=tuple(np.clip(base+50+j*8, 0, 255).astype(int)))
        elif group % 3 == 1:
            for j in range(5):
                y = 60 + j * 75
                draw.polygon([(0, y+90), (width//2 + i % 80, y-40), (width, y+90)], fill=tuple(np.clip(base+j*13-20, 0, 255).astype(int)))
        else:
            for j in range(6):
                x = 20 + j * 90
                draw.rectangle((x, 80+j*20, x+50, height-50), fill=tuple(np.clip(base+30+j*9, 0, 255).astype(int)))
        draw.text((24, 24), f"ATLAS / {group+1:02d} / {i:04d}", fill=(245, 246, 239))
        image.save(path)
    return directory
