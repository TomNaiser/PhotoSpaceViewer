from __future__ import annotations
from .i18n import tr

import json
import os
import sqlite3
from pathlib import Path
from .timeline import DateFilter

VIEWS = {"similarity", "free", "folders"}


def revision_key(view):
    validate_view(view)
    return {"similarity":"revision","free":"free_revision","folders":"folder_revision"}[view]


def validate_view(view):
    if view not in VIEWS:
        raise ValueError(tr('Unbekannte Ansicht'))
    return view


def canonical(path: str | Path) -> Path:
    return Path(os.path.normcase(str(Path(path).resolve())))


def separated(source: Path, project: Path) -> None:
    source, project = canonical(source), canonical(project)
    if source.is_relative_to(project) or project.is_relative_to(source):
        raise ValueError(tr('Fotoquelle und Projekt müssen getrennt sein und dürfen sich nicht enthalten.'))


class Catalog:
    """One connection per thread; all public paths refer to catalogued files."""

    def __init__(self, project: str | Path, readonly=False):
        self.project = canonical(project)
        if not readonly:
            self.project.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect((self.project / "atlas.sqlite").as_uri() + "?mode=ro", uri=True, timeout=30) if readonly else sqlite3.connect(self.project / "atlas.sqlite", timeout=30)
        self.db.row_factory = sqlite3.Row
        if readonly:
            return
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS roots (path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE,
                size INTEGER NOT NULL, mtime INTEGER NOT NULL, digest TEXT,
                width INTEGER, height INTEGER, thumb TEXT, error TEXT,
                model TEXT, vector BLOB, x REAL, y REAL,
                active INTEGER NOT NULL DEFAULT 1, seen TEXT
            );
            CREATE INDEX IF NOT EXISTS pending ON images(active, model);
            CREATE TABLE IF NOT EXISTS image_dates (
                id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
                size INTEGER NOT NULL,mtime INTEGER NOT NULL,captured TEXT,
                version INTEGER NOT NULL,error TEXT,source TEXT
            );
            CREATE INDEX IF NOT EXISTS capture_dates ON image_dates(captured,id);
            CREATE TABLE IF NOT EXISTS image_locations (
                id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
                size INTEGER NOT NULL,mtime INTEGER NOT NULL,latitude REAL,longitude REAL,
                version INTEGER NOT NULL,error TEXT
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS bounds USING rtree(id, x0, x1, y0, y1);
            CREATE TABLE IF NOT EXISTS projection_points (id INTEGER PRIMARY KEY,x REAL NOT NULL,y REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS free_positions (id INTEGER PRIMARY KEY,x REAL NOT NULL,y REAL NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS free_bounds USING rtree(id,x0,x1,y0,y1);
            CREATE TABLE IF NOT EXISTS folder_positions (
                id INTEGER PRIMARY KEY, x REAL NOT NULL,y REAL NOT NULL,
                width REAL NOT NULL,height REAL NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS folder_bounds USING rtree(id,x0,x1,y0,y1);
            CREATE TABLE IF NOT EXISTS folders (
                id INTEGER PRIMARY KEY,path TEXT NOT NULL,label TEXT NOT NULL,depth INTEGER NOT NULL,
                x REAL NOT NULL,y REAL NOT NULL,width REAL NOT NULL,height REAL NOT NULL,
                count INTEGER NOT NULL,color TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS folder_regions USING rtree(id,x0,x1,y0,y1);
            CREATE TRIGGER IF NOT EXISTS drop_bounds AFTER DELETE ON images BEGIN
                DELETE FROM bounds WHERE id=old.id;
            END;
        """)
        version = self.meta("schema", 1)
        if version != 1:
            self.close()
            raise ValueError(tr('Nicht unterstützte Projektversion: {p0}', p0=(version)))
        self.set_meta("schema", 1)
        self.db.commit()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self.db.close()

    def meta(self, key, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_meta(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))

    def roots(self) -> list[Path]:
        return [Path(row[0]) for row in self.db.execute("SELECT path FROM roots ORDER BY path")]

    def add_root(self, path: str | Path):
        path = canonical(path)
        separated(path, self.project)
        if not path.is_dir():
            raise ValueError(tr('Kein lesbarer Ordner: {p0}', p0=(path)))
        for root in self.roots():
            if path.is_relative_to(root):
                return
            if root.is_relative_to(path):
                self.db.execute("DELETE FROM roots WHERE path=?", (str(root),))
        self.db.execute("INSERT OR IGNORE INTO roots VALUES (?)", (str(path),))
        self.db.commit()

    def image(self, image_id: int):
        return self.db.execute("SELECT * FROM images WHERE id=? AND active=1", (image_id,)).fetchone()

    def mapped(self):
        return self.db.execute("SELECT id,x,y,width,height FROM images WHERE active=1 AND x IS NOT NULL ORDER BY id")

    def summary(self, view="similarity",date_filter=None,search_filter=None):
        validate_view(view)
        counts = self.db.execute("""SELECT count(*) AS total,
            sum(CASE WHEN x IS NOT NULL THEN 1 ELSE 0 END) AS mapped,
            sum(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) AS errors,
            sum(CASE WHEN thumb IS NOT NULL AND vector IS NULL THEN 1 ELSE 0 END) AS pending
            FROM images WHERE active=1""").fetchone()
        table = {"similarity":"bounds","free":"free_bounds","folders":"folder_regions"}[view]
        extent = self.db.execute(f"SELECT min(x0),max(x1),min(y0),max(y1) FROM {table}").fetchone()
        mapped = counts[1] or 0 if view == "similarity" else self.db.execute(
            f"SELECT count(*) FROM {'free_positions' if view=='free' else 'folder_positions'} p JOIN images i ON i.id=p.id WHERE i.active=1").fetchone()[0]
        mapped_total=mapped
        date_filter=date_filter or DateFilter()
        if date_filter.enabled or (search_filter is not None and search_filter.enabled):
            condition,params=date_filter.sql()
            if search_filter is not None:
                extra,extra_params=search_filter.sql(self.db)
                condition+=extra;params+=extra_params
            join='' if view=='similarity' else f" JOIN {'free_positions' if view=='free' else 'folder_positions'} p ON p.id=i.id"
            placed=' AND i.x IS NOT NULL' if view=='similarity' else ''
            mapped=self.db.execute(f'SELECT count(*) FROM images i{join} WHERE i.active=1{placed}{condition}',params).fetchone()[0]
        return {"total": counts[0], "mapped": mapped,"mappedTotal":mapped_total, "errors": counts[2] or 0,
                "pending":counts[3] or 0,"view": view,
                "extent": list(extent) if extent[0] is not None else [0, 256, 0, 256],
                "revision": self.meta(revision_key(view), 0), "model": self.meta("model"),
                "roots": [str(p) for p in self.roots()]}

    def intersect(self, x0, y0, x1, y1, limit=256, view="similarity",date_filter=None,search_filter=None):
        validate_view(view)
        condition,dates=(date_filter or DateFilter()).sql()
        if search_filter is not None:
            extra,extra_params=search_filter.sql(self.db)
            condition+=extra;dates+=extra_params
        params=(x0,x1,y0,y1,*dates,limit)
        if view == "free":
            return self.db.execute(f"""SELECT i.*,
                p.x+(256-256.0*i.width/max(i.width,i.height))/2 AS map_x,
                p.y+(256-256.0*i.height/max(i.width,i.height))/2 AS map_y,
                256.0*i.width/max(i.width,i.height) AS map_width,
                256.0*i.height/max(i.width,i.height) AS map_height
                FROM free_bounds b CROSS JOIN free_positions p ON p.id=b.id CROSS JOIN images i ON i.id=b.id
                WHERE b.x1>=? AND b.x0<=? AND b.y1>=? AND b.y0<=? AND i.active=1{condition} LIMIT ?""",
                params).fetchall()
        if view == "folders":
            return self.db.execute(f"""SELECT i.*,p.x AS map_x,p.y AS map_y,
                p.width AS map_width,p.height AS map_height FROM folder_bounds b
                CROSS JOIN folder_positions p ON p.id=b.id CROSS JOIN images i ON i.id=b.id
                WHERE b.x1>=? AND b.x0<=? AND b.y1>=? AND b.y0<=? AND i.active=1{condition} LIMIT ?""",
                params).fetchall()
        # Keep the RTree outermost: the active-image index otherwise tempts SQLite
        # into scanning the complete collection on every map tile.
        return self.db.execute(f"""SELECT i.*,i.x AS map_x,i.y AS map_y,
            256.0*i.width/max(i.width,i.height) AS map_width,
            256.0*i.height/max(i.width,i.height) AS map_height
            FROM bounds b CROSS JOIN images i ON i.id=b.id
            WHERE b.x1>=? AND b.x0<=? AND b.y1>=? AND b.y0<=?
            AND i.active=1{condition} ORDER BY i.id LIMIT ?""", params).fetchall()

    def hit(self, x, y, view="similarity",date_filter=None,search_filter=None):
        rows = self.intersect(x, y, x, y, limit=1, view=view,date_filter=date_filter,search_filter=search_filter)
        return rows[0] if rows else None

    def regions(self, x0,y0,x1,y1,scale=1,limit=128):
        return self.db.execute("""SELECT f.* FROM folder_regions b CROSS JOIN folders f ON f.id=b.id
            WHERE b.x1>=? AND b.x0<=? AND b.y1>=? AND b.y0<=?
            AND f.width*?>=64 AND f.height*?>=28 ORDER BY f.depth,f.id LIMIT ?""",
            (x0,x1,y0,y1,scale,scale,limit)).fetchall()

    def refresh_bounds(self):
        self.db.execute("DELETE FROM bounds")
        self.db.execute("""INSERT INTO bounds SELECT id,x,x+256.0*width/max(width,height),
            y,y+256.0*height/max(width,height)
            FROM images WHERE active=1 AND x IS NOT NULL AND width>0""")

    def bump_revision(self):
        self.set_meta("revision", self.meta("revision", 0) + 1)
        self.db.commit()
