from __future__ import annotations
from .i18n import tr

import hashlib
import tempfile
import threading
from pathlib import Path

from PIL import Image, ImageOps
from .heic import require_reader

# Bound a single full decode. Multi-hundred-megapixel imagery needs libvips.
MAX_PIXELS = 64_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
_THUMBNAIL_LOCKS = [threading.Lock() for _ in range(64)]


def load_rgb(path: str | Path) -> Image.Image:
    require_reader(path)
    with Image.open(path) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError(tr('Bild über 64 Megapixel; für diesen Decoder zu groß.'))
        oriented = ImageOps.exif_transpose(source)
        if "A" in oriented.getbands() or "transparency" in oriented.info:
            rgba = oriented.convert("RGBA")
            result = Image.new("RGB", rgba.size, (16, 23, 32))
            result.paste(rgba, mask=rgba.getchannel("A"))
            return result
        return oriented.convert("RGB")


def fingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def thumbnail(image: Image.Image, target: Path):
    # The project import lock serializes processes; these bounded stripes
    # serialize duplicate content within the batch's decoding threads.
    with _THUMBNAIL_LOCKS[hash(str(target.resolve())) % len(_THUMBNAIL_LOCKS)]:
        if target.is_file():
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        small = image.copy()
        small.thumbnail((256, 256), Image.Resampling.LANCZOS)
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
        try:
            small.save(temporary, format="JPEG", quality=85)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
