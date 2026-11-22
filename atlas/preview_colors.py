"""Bounded, persistent thumbnail colours for distant map tiles."""
import sqlite3
import threading
from collections import OrderedDict
from contextlib import closing
from pathlib import Path

from PIL import Image

from .imaging import load_rgb


class PreviewColors:
    LIMIT = 8192

    def __init__(self, project):
        self.project = Path(project)
        self.path = self.project/'preview-colors.sqlite'
        self.memory = OrderedDict()
        self.lock = threading.Lock()

    def get_many(self, rows):
        items = {r['digest']:r['thumb'] for r in rows if r['digest'] and r['thumb']}
        with self.lock:
            result = {}
            for digest in items:
                if digest in self.memory:
                    result[digest] = self.memory[digest]
                    self.memory.move_to_end(digest)
            missing = [d for d in items if d not in result]
            if missing:
                with closing(sqlite3.connect(self.path,timeout=10)) as db, db:
                    db.execute('CREATE TABLE IF NOT EXISTS colors (digest TEXT PRIMARY KEY,r INTEGER,g INTEGER,b INTEGER)')
                    for start in range(0,len(missing),900):
                        batch = missing[start:start+900]
                        placeholders = ','.join('?' for _ in batch)
                        for digest,r,g,b in db.execute(f'SELECT digest,r,g,b FROM colors WHERE digest IN ({placeholders})',batch):
                            result[digest] = (r,g,b)
                    updates = []
                    for digest in missing:
                        if digest in result:
                            continue
                        try:
                            image = load_rgb(self.project/items[digest])
                            color = image.resize((1,1),Image.Resampling.BOX).getpixel((0,0))
                        except (OSError,ValueError):
                            # Retry missing/offline thumbnails later; do not turn
                            # a transient failure into a persistent fake colour.
                            continue
                        result[digest] = color
                        updates.append((digest,*color))
                    db.executemany('INSERT OR REPLACE INTO colors VALUES (?,?,?,?)',updates)
                for digest,color in result.items():
                    self.memory[digest] = color
                    self.memory.move_to_end(digest)
                while len(self.memory)>self.LIMIT:
                    self.memory.popitem(last=False)
            return result
