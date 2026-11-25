from __future__ import annotations
from .i18n import tr

import io
import math
import os
import threading
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageDraw

from .catalog import Catalog, validate_view,revision_key
from .imaging import load_rgb
from .preview_colors import PreviewColors
from .timeline import DateFilter

TILE = 256
BACKGROUND = (16, 23, 32)
RENDER_VERSION = 3


def _clipped_box(left,top,right,bottom):
    box=(max(0,math.floor(left)),max(0,math.floor(top)),
         min(TILE-1,math.ceil(right)-1),min(TILE-1,math.ceil(bottom)-1))
    return box if box[0]<=box[2] and box[1]<=box[3] else None


class ImageLRU:
    def __init__(self, budget):
        self.budget = budget
        self.bytes = 0
        self.items = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key, loader):
        # Serialization also bounds simultaneous full-original decoding.
        with self.lock:
            if key in self.items:
                self.items.move_to_end(key)
                return self.items[key]
            image = loader()
            size = image.width * image.height * 3
            while self.items and self.bytes + size > self.budget:
                _, removed = self.items.popitem(last=False)
                self.bytes -= removed.width * removed.height * 3
            if size <= self.budget:
                self.items[key] = image
                self.bytes += size
            return image


def manifest(catalog, view="similarity",date_filter=None,search_filter=None):
    validate_view(view)
    date_filter=date_filter or DateFilter()
    summary = catalog.summary(view,date_filter,search_filter)
    x0, x1, y0, y1 = summary["extent"]
    if view == "folders":
        ratio = catalog.db.execute("""SELECT max(max(i.width/p.width,i.height/p.height))
            FROM folder_positions p JOIN images i ON i.id=p.id WHERE i.active=1""").fetchone()[0] or 1
    elif view == "free":
        largest=catalog.db.execute("SELECT max(max(i.width,i.height)) FROM free_positions p JOIN images i ON i.id=p.id WHERE i.active=1").fetchone()[0] or 256
        ratio=largest/256
    else:
        largest = catalog.db.execute("SELECT max(max(width,height)) FROM images WHERE active=1 AND x IS NOT NULL").fetchone()[0] or 256
        ratio = largest / 256
    native_scale = 2 ** max(0, math.ceil(math.log2(ratio)))
    width = math.ceil((x1 - x0 + 256) * native_scale)
    height = math.ceil((y1 - y0 + 256) * native_scale)
    return {**summary, "width": width, "height": height, "tileSize": TILE,"renderVersion":RENDER_VERSION,
            "dateFilter":date_filter.values(),"datesRevision":catalog.meta('dates_revision',0),
            "searchActive": bool(search_filter is not None and search_filter.enabled),
            "maxLevel": math.ceil(math.log2(max(width, height))),
            "nativeScale": native_scale, "offsetX": x0 - 128, "offsetY": y0 - 128,
            "stale": (view == "folders" and catalog.meta("folder_source_revision") != catalog.meta("revision",0)) or
                     (view == "free" and catalog.meta("free_source_revision") != catalog.meta("revision",0))}


class TileRenderer:
    def __init__(self, project, disk_budget=256 * 1024**2):
        self.project = Path(project)
        self.directory = self.project / "tiles"
        self.directory.mkdir(exist_ok=True)
        self.originals = ImageLRU(192 * 1024**2)
        self.thumbs = ImageLRU(24 * 1024**2)
        self.colors = PreviewColors(project)
        self.disk_budget = disk_budget
        self.locks = [threading.Lock() for _ in range(16)]
        self.prune_lock = threading.Lock()
        self.writes = 0
        with Catalog(self.project, readonly=True) as catalog:
            self.info = manifest(catalog)
        self.infos = {"similarity": self.info}

    def render(self, revision: int, level: int, tx: int, ty: int, view="similarity",date_filter=None,search_filter=None):
        validate_view(view)
        date_filter=date_filter or DateFilter()
        key = f"r{RENDER_VERSION}-{view}-{revision}-{date_filter.key}-{level}-{tx}-{ty}"
        if search_filter is not None and search_filter.enabled:
            key += '-s' + search_filter.key
        with self.locks[hash(key) % len(self.locks)]:
            with Catalog(self.project, readonly=True) as catalog:
                date_revision=catalog.meta('dates_revision',0) if date_filter.enabled else 0
                target = self.directory / f"{key}-d{date_revision}.png"
                cached = self.infos.get(view)
                if cached is None or catalog.meta(revision_key(view),0) != cached["revision"]:
                    self.infos[view] = manifest(catalog,view)
                info = self.infos[view]
                if info["revision"] != revision:
                    raise ValueError(tr('Kartenrevision hat sich geändert.'))
                if not 0 <= level <= info["maxLevel"] or tx < 0 or ty < 0:
                    raise ValueError(tr('Ungültige Kachelkoordinaten'))
                factor = 2 ** (info["maxLevel"] - level)
                if tx * TILE >= math.ceil(info["width"] / factor) or ty * TILE >= math.ceil(info["height"] / factor):
                    raise ValueError(tr('Kachel außerhalb der Karte'))
                if target.is_file():
                    os.utime(target, None)
                    return target.read_bytes()
                scale = info["nativeScale"] / factor
                x0 = info["offsetX"] + tx * TILE / scale
                y0 = info["offsetY"] + ty * TILE / scale
                x1, y1 = x0 + TILE / scale, y0 + TILE / scale
                tile = Image.new("RGB", (TILE, TILE), BACKGROUND)
                rows = None
                if view == "folders":
                    self._folder_background(catalog,tile,x0,y0,x1,y1,scale)
                if view in ("folders","free"):
                    rows = catalog.intersect(x0,y0,x1,y1,limit=257,view=view,date_filter=date_filter,search_filter=search_filter)
                if (view == "similarity" and 256 * scale < 6) or (view in ("folders","free") and len(rows)>256):
                    self._density(catalog, tile, x0, y0, x1, y1, scale,view,date_filter,search_filter)
                else:
                    # Non-overlapping cells bound visible images at this LOD.
                    rows = rows if rows is not None else catalog.intersect(x0, y0, x1, y1, limit=2048,date_filter=date_filter,search_filter=search_filter)
                    for row in rows:
                        self._paint(tile, row, x0, y0, scale, native=level == info["maxLevel"])
            buffer = io.BytesIO()
            tile.save(buffer, format="PNG", compress_level=3)
            data = buffer.getvalue()
            temporary = target.with_suffix(".tmp")
            temporary.write_bytes(data)
            temporary.replace(target)
            self.writes += 1
        if self.writes % 64 == 0:
            self.prune()
        return data

    def _density(self,catalog, tile, x0, y0, x1, y1, scale,view="similarity",date_filter=None,search_filter=None):
        table = {"similarity":"bounds","free":"free_bounds","folders":"folder_bounds"}[view]
        condition,params=(date_filter or DateFilter()).sql()
        if search_filter is not None:
            extra,extra_params=search_filter.sql(catalog.db)
            condition+=extra;params+=extra_params
        rows = catalog.db.execute(f"""WITH bins AS (SELECT
            min(63,max(0,CAST((b.x0-?)*?/4 AS INTEGER))) AS gx,
            min(63,max(0,CAST((b.y0-?)*?/4 AS INTEGER))) AS gy,count(*) AS n,min(i.id) AS representative
            FROM {table} b CROSS JOIN images i ON i.id=b.id
            WHERE b.x1>=? AND b.x0<=? AND b.y1>=? AND b.y0<=? AND i.active=1{condition}
            GROUP BY gx,gy)
            SELECT bins.gx,bins.gy,bins.n,i.digest,i.thumb
            FROM bins CROSS JOIN images i ON i.id=bins.representative""",
            (x0, scale, y0, scale, x0, x1, y0, y1,*params)).fetchall()
        # At most 64x64 representatives per tile, irrespective of collection
        # size. Use actual photo colours instead of cyan density placeholders.
        colors = self.colors.get_many(rows)
        draw = ImageDraw.Draw(tile)
        for row in rows:
            gx,gy = row['gx'],row['gy']
            draw.rectangle((gx * 4, gy * 4, gx * 4 + 2, gy * 4 + 2),
                           fill=colors.get(row['digest'],(220,95,90)))

    def _paint(self, tile, row, x0, y0, scale, native=False):
        if row["width"] is None or row["thumb"] is None:
            return
        width, height = row["map_width"],row["map_height"]
        dx, dy = (row["map_x"] - x0) * scale, (row["map_y"] - y0) * scale
        dw, dh = width * scale, height * scale
        if dx >= TILE or dy >= TILE or dx + dw <= 0 or dy + dh <= 0:
            return
        try:
            if max(dw, dh) > 256 or native:
                path = Path(row["path"])
                info = path.stat()
                if (info.st_size, info.st_mtime_ns) != (row["size"], row["mtime"]):
                    return  # The next explicit update replaces stale metadata.
                image = self.originals.get((row["id"], row["digest"]), lambda: load_rgb(path))
            else:
                image = self.thumbs.get(row["digest"], lambda: load_rgb(self.project / row["thumb"]))
            sx, sy = dw / image.width, dh / image.height
            transformed = image.transform((TILE, TILE), Image.Transform.AFFINE,
                (1 / sx, 0, -dx / sx, 0, 1 / sy, -dy / sy),
                resample=Image.Resampling.NEAREST if min(sx, sy) >= 1 else Image.Resampling.BICUBIC)
            box = (max(0, math.ceil(dx)), max(0, math.ceil(dy)),
                   min(TILE, math.ceil(dx + dw)), min(TILE, math.ceil(dy + dh)))
            if box[2] > box[0] and box[3] > box[1]:
                tile.paste(transformed.crop(box), box[:2])
        except (OSError, ValueError):
            # A removed/offline source must not make the whole map fail.
            box=_clipped_box(dx,dy,dx+dw,dy+dh)
            if box:
                ImageDraw.Draw(tile).rectangle(box,outline=(220,95,90),width=1)

    @staticmethod
    def _folder_background(catalog,tile,x0,y0,x1,y1,scale):
        draw = ImageDraw.Draw(tile)
        for region in catalog.regions(x0,y0,x1,y1,scale,limit=256):
            dx,dy = (region["x"]-x0)*scale,(region["y"]-y0)*scale
            right,bottom = dx+region["width"]*scale,dy+region["height"]*scale
            if dx>=TILE or dy>=TILE or right<=0 or bottom<=0:
                continue
            color = tuple(int(region["color"][i:i+2],16) for i in (1,3,5))
            fill = tuple(int(bg*.76+c*.24) for bg,c in zip(BACKGROUND,color))
            box = _clipped_box(dx,dy,right,bottom)
            if box:
                draw.rectangle(box,fill=fill)

    def prune(self):
        with self.prune_lock:
            entries = []
            for path in self.directory.glob("*.png"):
                try:
                    info = path.stat()
                    entries.append((info.st_mtime_ns, info.st_size, path))
                except FileNotFoundError:
                    pass
            total = sum(size for _, size, _ in entries)
            for _, size, path in sorted(entries):
                if total <= self.disk_budget:
                    break
                try:
                    path.unlink(missing_ok=True)
                    total -= size
                except OSError:
                    pass
