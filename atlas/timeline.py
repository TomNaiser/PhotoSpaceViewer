"""Capture-time metadata and validated, geometry-independent time filters."""
from .i18n import tr
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from filelock import FileLock
from PIL import Image

from .progress import PhaseProgress

DATE_VERSION = 1


def iso_time(value):
    if value in (None, ''):
        return None
    if not isinstance(value, str) or len(value)>19:
        raise ValueError(tr('Ungültiger Aufnahmezeitpunkt'))
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None or 'T' not in value:
        raise ValueError(tr('Aufnahmezeitpunkt ohne Zeitzonenumrechnung angeben'))
    return parsed.isoformat(timespec='seconds')


@dataclass(frozen=True)
class DateFilter:
    start: str | None = None
    end: str | None = None
    include_unknown: bool = False
    enabled: bool = False

    @classmethod
    def from_values(cls, values=None):
        values = {} if values is None else values
        if not isinstance(values,dict):
            raise ValueError(tr('Ungültiger Zeitfilter'))
        start,end = iso_time(values.get('start')),iso_time(values.get('end'))
        if start and end and start>end:
            raise ValueError(tr('Startzeitpunkt liegt nach dem Endzeitpunkt'))
        for key in ('include_unknown','enabled'):
            if key in values and not isinstance(values[key],bool):
                raise ValueError(tr('Ungültiger Zeitfilter'))
        return cls(start,end,values.get('include_unknown',False),values.get('enabled',False))

    @classmethod
    def from_query(cls, params):
        return cls.from_values(dict(start=params.get('from',[None])[0],end=params.get('to',[None])[0],
            include_unknown=params.get('undated',['0'])[0]=='1',enabled=params.get('timeline',['0'])[0]=='1'))

    def values(self):
        return dict(start=self.start,end=self.end,include_unknown=self.include_unknown,enabled=self.enabled)

    @property
    def key(self):
        return hashlib.sha256(json.dumps(self.values(),sort_keys=True).encode()).hexdigest()[:20] if self.enabled else 'all'

    def sql(self):
        if not self.enabled:
            return '', ()
        valid='d.id=i.id AND d.size=i.size AND d.mtime=i.mtime AND d.version=?'
        dates=[];params=[DATE_VERSION]
        if self.start:
            dates.append('d.captured>=?');params.append(self.start)
        if self.end:
            dates.append('d.captured<=?');params.append(self.end)
        condition=' AND '.join(['d.captured IS NOT NULL',*dates])
        sql=f'EXISTS (SELECT 1 FROM image_dates d WHERE {valid} AND {condition})'
        if self.include_unknown:
            sql+=f' OR NOT EXISTS (SELECT 1 FROM image_dates d WHERE {valid} AND d.captured IS NOT NULL)'
            params.append(DATE_VERSION)
        return f' AND ({sql})',tuple(params)


def capture_time(path):
    # Header/EXIF only: do not decode pixels and never substitute file dates.
    with Image.open(path) as image:
        exif=image.getexif()
        value=exif.get_ifd(0x8769).get(36867) or exif.get(36867)
        if not value:
            return None
        if isinstance(value,bytes):
            value=value.decode('ascii')
        return datetime.strptime(str(value).strip(' \x00'),'%Y:%m:%d %H:%M:%S').isoformat(timespec='seconds')


def date_summary(catalog):
    row=catalog.db.execute('''SELECT count(*),count(d.id),count(d.captured),min(d.captured),max(d.captured),
        sum(CASE WHEN d.error IS NOT NULL THEN 1 ELSE 0 END)
        FROM images i LEFT JOIN image_dates d ON d.id=i.id AND d.size=i.size AND d.mtime=i.mtime AND d.version=?
        WHERE i.active=1''',(DATE_VERSION,)).fetchone()
    return dict(total=row[0],analysed=row[1],dated=row[2],start=row[3],end=row[4],
                pending=row[0]-row[1],unknown=row[1]-row[2],errors=row[5] or 0,
                revision=catalog.meta('dates_revision',0),
                filter=DateFilter.from_values(catalog.meta('timeline_filter')).values())


def prepare_dates(project,cancel=lambda:False,progress=lambda message:None,metrics=lambda update:None):
    from .catalog import Catalog
    # Register HEIC/AVIF decoders, with the same format policy as the importer.
    from . import imaging  # noqa: F401
    from .heic import readable_rows, MISSING_MESSAGE
    with FileLock(str(Path(project)/'import.lock'),timeout=0),Catalog(project) as c:
        rows=c.db.execute('''SELECT i.id,i.path,i.size,i.mtime FROM images i LEFT JOIN image_dates d ON d.id=i.id
            WHERE i.active=1 AND (d.id IS NULL OR d.size<>i.size OR d.mtime<>i.mtime OR d.version<>? OR d.error IS NOT NULL)
            ORDER BY i.id''',(DATE_VERSION,)).fetchall()
        rows, skipped_heic = readable_rows(rows)
        if skipped_heic:
            progress(tr('{p0:,} HEIC-Dateien zurückgestellt. {p1}', p0=(skipped_heic), p1=tr(MISSING_MESSAGE)))
        updates=[];done=0;failures=0
        def save():
            if updates:
                c.db.executemany('INSERT OR REPLACE INTO image_dates VALUES (?,?,?,?,?,?,?)',updates)
                c.set_meta('dates_revision',c.meta('dates_revision',0)+1)
                c.db.commit();updates.clear()
        metrics(PhaseProgress('dates',tr('Aufnahmezeitpunkte aus EXIF einlesen'),0,len(rows)))
        for row in rows:
            if cancel():
                break
            value=error=None
            try:
                path=Path(row['path'])
                stat=path.stat()
                if (stat.st_size,stat.st_mtime_ns)!=(row['size'],row['mtime']):
                    raise ValueError(tr('Datei verändert; zuerst Bestand aktualisieren'))
                value=capture_time(path)
                stat=path.stat()
                if (stat.st_size,stat.st_mtime_ns)!=(row['size'],row['mtime']):
                    raise ValueError(tr('Datei während des Einlesens verändert'))
            except (OSError,ValueError,KeyError,UnicodeError,SyntaxError,TypeError,Image.DecompressionBombError) as exc:
                value=None;error=str(exc);failures+=1
            updates.append((row['id'],row['size'],row['mtime'],value,DATE_VERSION,error,'EXIF:DateTimeOriginal' if value else None))
            done+=1
            if done%128==0:
                save();metrics(PhaseProgress('dates',tr('Aufnahmezeitpunkte aus EXIF einlesen'),done,len(rows)))
        save()
        metrics(PhaseProgress('dates',tr('Aufnahmezeitpunkte eingelesen'),done,len(rows)))
        progress(tr('{p0:,} Aufnahme-Metadaten geprüft · {p1:,} Lesefehler', p0=(done), p1=(failures)))
        return dict(cancelled=cancel(),message=tr('Aufnahmezeitpunkte gespeichert') if not cancel() else tr('Einlesen abgebrochen; gespeicherte Zeitpunkte bleiben erhalten'),
                    dates=date_summary(c),skipped_heic=skipped_heic)
