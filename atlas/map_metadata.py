"""Optional metadata distances for layout; canonical image features stay unchanged."""
from datetime import datetime
from functools import lru_cache
import math
from pathlib import Path

import numpy as np
from PIL import Image

from .heic import readable_rows
from .i18n import tr
from .photo_metadata import gps_coordinates
from .progress import PhaseProgress
from .timeline import DATE_VERSION

VERSION = 1
EARTH_KM = 6371.0088
EPOCH = datetime(1970, 1, 1)


def enabled(settings):
    return settings['time_weight'] > 0 or settings['location_weight'] > 0


def prepare(catalog, settings, cancel=lambda: False, metrics=lambda update: None):
    """Caller owns the import lock. Commit batches so cancelled reads can resume."""
    if not enabled(settings):
        return
    need_time, need_location = settings['time_weight'] > 0, settings['location_weight'] > 0
    dates, places = [], []
    def save():
        if dates:
            catalog.db.executemany('INSERT OR REPLACE INTO image_dates VALUES (?,?,?,?,?,?,?)', dates)
            catalog.set_meta('dates_revision', catalog.meta('dates_revision', 0) + 1)
            dates.clear()
        if places:
            catalog.db.executemany('INSERT OR REPLACE INTO image_locations VALUES (?,?,?,?,?,?,?)', places)
            places.clear()
        catalog.db.commit()
    conditions, versions = [], []
    if need_time:
        conditions.append('(d.id IS NULL OR d.size<>i.size OR d.mtime<>i.mtime OR d.version<>? OR d.error IS NOT NULL)')
        versions.append(DATE_VERSION)
    if need_location:
        conditions.append('(g.id IS NULL OR g.size<>i.size OR g.mtime<>i.mtime OR g.version<>? OR g.error IS NOT NULL)')
        versions.append(VERSION)
    rows = catalog.db.execute('SELECT i.id,i.path,i.size,i.mtime FROM images i '
        'LEFT JOIN image_dates d ON d.id=i.id LEFT JOIN image_locations g ON g.id=i.id '
        'WHERE i.active=1 AND ('+' OR '.join(conditions)+') ORDER BY i.id', versions).fetchall()
    rows, _ = readable_rows(rows)
    metrics(PhaseProgress('map_metadata', tr('Aufnahmezeit und GPS für die Karte einlesen'), 0, len(rows)))
    done = 0
    for index, row in enumerate(rows):
        if cancel():
            break
        captured = latitude = longitude = date_error = location_error = None
        try:
            path = Path(row['path'])
            before = path.stat()
            if (before.st_size, before.st_mtime_ns) != (row['size'], row['mtime']):
                raise ValueError(tr('Datei verändert; zuerst Bestand aktualisieren'))
            with Image.open(path) as image:
                exif = image.getexif()
                if need_time:
                    try:
                        raw = exif.get_ifd(0x8769).get(36867) or exif.get(36867)
                        if raw:
                            if isinstance(raw, bytes):
                                raw = raw.decode('ascii')
                            captured = datetime.strptime(str(raw).strip(' \x00'), '%Y:%m:%d %H:%M:%S').isoformat(timespec='seconds')
                    except (OSError, ValueError, KeyError, UnicodeError, SyntaxError, TypeError) as exc:
                        date_error = str(exc)
                if need_location:
                    try:
                        coordinates = gps_coordinates(exif.get_ifd(0x8825))
                        if coordinates is not None:
                            latitude, longitude = coordinates
                    except (OSError, ValueError, KeyError, UnicodeError, SyntaxError, TypeError) as exc:
                        location_error = str(exc)
            after = path.stat()
            if (after.st_size, after.st_mtime_ns) != (row['size'], row['mtime']):
                raise ValueError(tr('Datei während des Einlesens verändert'))
        except (OSError, ValueError, KeyError, UnicodeError, SyntaxError, TypeError, Image.DecompressionBombError) as exc:
            captured = latitude = longitude = None
            date_error = location_error = str(exc)
        if need_time:
            dates.append((row['id'], row['size'], row['mtime'], captured, DATE_VERSION, date_error,
                          'EXIF:DateTimeOriginal' if captured else None))
        if need_location:
            places.append((row['id'], row['size'], row['mtime'], latitude, longitude, VERSION, location_error))
        done = index + 1
        if (index + 1) % 128 == 0:
            save()
            metrics(PhaseProgress('map_metadata', tr('Aufnahmezeit und GPS für die Karte einlesen'), index + 1, len(rows)))
    save()
    metrics(PhaseProgress('map_metadata', tr('Aufnahmezeit und GPS für die Karte einlesen'), done, len(rows)))


def values(catalog, ids, origin=None):
    """Five finite numeric fields: time-valid, relative days, GPS-valid, lat, lon."""
    result = np.zeros((len(ids), 5), dtype=np.float32)
    lookup = {int(image_id): index for index, image_id in enumerate(ids)}
    timestamps = {}
    for start in range(0, len(ids), 800):
        batch = list(map(int, ids[start:start+800]))
        rows = catalog.db.execute('SELECT i.id,d.captured,g.latitude,g.longitude FROM images i '
            'LEFT JOIN image_dates d ON d.id=i.id AND d.size=i.size AND d.mtime=i.mtime AND d.version=? '
            'LEFT JOIN image_locations g ON g.id=i.id AND g.size=i.size AND g.mtime=i.mtime AND g.version=? '
            'WHERE i.id IN ('+','.join('?' for _ in batch)+')', (DATE_VERSION, VERSION, *batch))
        for row in rows:
            index = lookup[row['id']]
            if row['captured']:
                try:
                    date = datetime.fromisoformat(row['captured'])
                    if date.tzinfo is None:
                        timestamps[index] = (date - EPOCH).total_seconds()
                except (ValueError, TypeError):
                    pass
            lat, lon = row['latitude'], row['longitude']
            if lat is not None and lon is not None and math.isfinite(lat) and math.isfinite(lon) and abs(lat)<=90 and abs(lon)<=180:
                result[index, 2:] = (1, math.radians(lat), math.radians(lon))
    if origin is None:
        origin = float(np.median(list(timestamps.values()))) if timestamps else 0.0
    for index, timestamp in timestamps.items():
        result[index, :2] = (1, (timestamp-origin)/86400)
    return result, origin


def specification(settings, origin):
    return np.array([settings['time_weight']/100, settings['location_weight']/100,
                     settings['time_window_hours']/24, settings['location_range_km'], origin], dtype=np.float64)


def metric(spec, image_dimensions):
    return _metric(*map(float, spec[:4]), int(image_dimensions))


@lru_cache(maxsize=16)
def _metric(time_weight, location_weight, time_days, location_km, dimensions):
    from numba import njit

    @njit
    def distance(a, b):
        image = 0.0
        for i in range(dimensions):
            image += (a[i] - b[i])**2
        total, weight = image/4, 1.0
        if time_weight > 0 and a[dimensions] > .5 and b[dimensions] > .5:
            time = min(abs(a[dimensions+1]-b[dimensions+1])/time_days, 1.0)
            total += time_weight*time*time
            weight += time_weight
        if location_weight > 0 and a[dimensions+2] > .5 and b[dimensions+2] > .5:
            lat1, lon1 = a[dimensions+3], a[dimensions+4]
            lat2, lon2 = b[dimensions+3], b[dimensions+4]
            h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
            km = 2*EARTH_KM*math.asin(math.sqrt(min(1.0, max(0.0, h))))
            place = min(km/location_km, 1.0)
            total += location_weight*place*place
            weight += location_weight
        return math.sqrt(total/weight)

    return distance
