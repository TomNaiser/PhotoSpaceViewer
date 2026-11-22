"""Read-only, on-demand capture/GPS/EXIF information from local originals."""
from .i18n import tr, number, LANGUAGES, language
import math
from dataclasses import dataclass,field
from datetime import datetime
from pathlib import Path

from PIL import ExifTags,Image

from . import imaging  # register the same HEIC/AVIF readers as the importer
from .heic import require_reader


LABELS={
    270:'Bildbeschreibung',271:'Kamerahersteller',272:'Kameramodell',274:'Bildausrichtung',
    282:'Waagerechte Auflösung',283:'Senkrechte Auflösung',296:'Auflösungseinheit',
    305:'Verarbeitungsprogramm',306:'Änderungszeit in EXIF',315:'Urheber',33432:'Urheberrecht',
    33434:'Belichtungszeit',33437:'Blendenzahl',34850:'Belichtungsprogramm',34855:'ISO-Empfindlichkeit',
    36864:'EXIF-Version',36867:'Aufnahmezeitpunkt',36868:'Digitalisierungszeit',
    36880:'Zeitzone der Änderung',36881:'Zeitzone der Aufnahme',36882:'Zeitzone der Digitalisierung',
    37377:'Verschlusszeit',37378:'Blendenwert',37379:'Helligkeit',37380:'Belichtungskorrektur',
    37381:'Größte Blendenöffnung',37382:'Motiventfernung',37383:'Belichtungsmessung',37384:'Lichtquelle',
    37385:'Blitz',37386:'Brennweite',37500:'Herstellerdaten',37510:'Benutzerkommentar',
    37520:'Sekundenbruchteile der Änderung',37521:'Sekundenbruchteile der Aufnahme',
    37522:'Sekundenbruchteile der Digitalisierung',40960:'Unterstützte Bildformate',40961:'Farbraum',
    40962:'Bildbreite',40963:'Bildhöhe',41495:'Messverfahren',41728:'Bildquelle',
    41985:'Bildverarbeitung',41986:'Belichtungsart',41987:'Weißabgleich',41988:'Digitale Vergrößerung',
    41989:'Brennweite im Kleinbildformat',41990:'Aufnahmesituation',41991:'Verstärkung',
    41992:'Kontrast',41993:'Sättigung',41994:'Schärfe',42016:'Bildkennung',42032:'Kamerabesitzer',
    42033:'Kamera-Seriennummer',42034:'Objektivdaten',42035:'Objektivhersteller',
    42036:'Objektivmodell',42037:'Objektiv-Seriennummer',
    40091:'Titel',40092:'Kommentar',40093:'Autor',40094:'Schlagwörter',40095:'Betreff',
}
GPS_LABELS={0:'GPS-Version',1:'Breitengrad-Richtung',2:'Breitengrad',3:'Längengrad-Richtung',
    4:'Längengrad',5:'Höhenbezug',6:'Höhe',7:'GPS-Uhrzeit',8:'Satelliten',9:'GPS-Status',
    10:'Messverfahren',11:'Messgenauigkeit',12:'Geschwindigkeitseinheit',13:'Geschwindigkeit',
    14:'Bewegungsrichtungsbezug',15:'Bewegungsrichtung',16:'Blickrichtungsbezug',17:'Blickrichtung',
    18:'Koordinatensystem',19:'Ziel-Breitengrad-Richtung',20:'Ziel-Breitengrad',
    21:'Ziel-Längengrad-Richtung',22:'Ziel-Längengrad',23:'Zielrichtungsbezug',24:'Zielrichtung',
    25:'Zielentfernungseinheit',26:'Zielentfernung',27:'Ortungsverfahren',28:'Ortsbeschreibung',
    29:'GPS-Datum',30:'Korrekturdaten',31:'Waagerechte Positionsgenauigkeit'}


@dataclass
class PhotoMetadata:
    captured: str | None = None
    location: str | None = None
    coordinates: tuple | None = None
    rows: list = field(default_factory=list)
    error: str | None = None
    warnings: list = field(default_factory=list)


def _text(value):
    if isinstance(value,bytes):
        if value.startswith(b'ASCII\0\0\0'):
            value=value[8:].decode('ascii',errors='replace')
        elif value.startswith(b'UNICODE\0'):
            data=value[8:]
            value=data.decode('utf-16' if data[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-16-le',errors='replace')
        else:
            return tr('[Binärdaten: {p0:,} Byte]', p0=(len(value)))
    if isinstance(value,(tuple,list)):
        value=', '.join(_text(v) for v in value[:32])+(' …' if len(value)>32 else '')
    elif isinstance(value,dict):
        value=tr('[{p0} Untereinträge]', p0=(len(value)))
    result=str(value).replace('\x00','').strip()
    return result[:2048]+(' …' if len(result)>2048 else '')


def _coordinate(values,reference,positive,negative,limit):
    if isinstance(reference,bytes): reference=reference.decode('ascii')
    reference=str(reference).strip('\0 ').upper()
    if reference not in (positive,negative) or len(values)!=3:
        raise ValueError(tr('Ungültige GPS-Koordinate'))
    d,m,s=map(float,values)
    if not all(math.isfinite(v) for v in (d,m,s)) or d<0 or not 0<=m<60 or not 0<=s<60:
        raise ValueError(tr('Ungültige GPS-Koordinate'))
    result=d+m/60+s/3600
    if result>limit: raise ValueError(tr('GPS-Koordinate außerhalb des gültigen Bereichs'))
    return -result if reference==negative else result


def gps_coordinates(gps):
    try:
        lat=_coordinate(gps[2],gps[1],'N','S',90)
        lon=_coordinate(gps[4],gps[3],'E','W',180)
        return lat,lon
    except (KeyError,TypeError,ValueError,ZeroDivisionError,OverflowError,UnicodeError):
        return None


def gps_location(gps):
    area=gps.get(28)
    area=_text(area) if area else None
    if area and area.startswith(tr('[Binärdaten:')): area=None
    coordinates=gps_coordinates(gps)
    if coordinates is None:return area
    lat,lon=coordinates
    coords=f"{number(abs(lat), '.6f')}° {'S' if lat<0 else 'N'} · {number(abs(lon), '.6f')}° {'W' if lon<0 else LANGUAGES[language()]['east']}"
    return f'{area} ({coords})' if area else coords


def display_capture(value):
    return datetime.fromisoformat(value).strftime(LANGUAGES[language()]['date']) if value else tr('nicht vorhanden')


def read_metadata(path,size=None,mtime=None):
    info=PhotoMetadata()
    try:
        path=Path(path)
        def check():
            if size is not None and mtime is not None:
                stat=path.stat()
                if (stat.st_size,stat.st_mtime_ns)!=(size,mtime):
                    raise ValueError(tr('Die Datei wurde verändert. Bitte zuerst den Bestand aktualisieren.'))
        check()
        require_reader(path)
        with Image.open(path) as image:
            info.rows.extend([(tr('Bild'),tr('Datei'),str(path),''),(tr('Bild'),tr('Dateiformat'),image.format or '', ''),
                (tr('Bild'),tr('Gespeicherte Bildgröße'),tr('{p0} × {p1} Bildpunkte', p0=(image.width), p1=(image.height)),'')])
            exif=image.getexif()
            groups=[(tr('Bildangaben'),dict(exif),ExifTags.TAGS,LABELS)]
            nested={}
            for name,tag,names,labels in [(tr('Aufnahme'),0x8769,ExifTags.TAGS,LABELS),
                    (tr('Aufnahmeort'),0x8825,ExifTags.GPSTAGS,GPS_LABELS),
                    (tr('Weitere Angaben'),0xA005,ExifTags.TAGS,LABELS)]:
                try:
                    values=exif.get_ifd(tag)
                except (OSError,ValueError,KeyError,TypeError,SyntaxError) as exc:
                    info.warnings.append(f'{name}: {exc}');values={}
                nested[tag]=values
                groups.append((name,values,names,labels))
            date=nested[0x8769].get(36867) or exif.get(36867)
            if date:
                try:
                    if isinstance(date,bytes):date=date.decode('ascii')
                    info.captured=datetime.strptime(str(date).strip(' \0'),'%Y:%m:%d %H:%M:%S').isoformat(timespec='seconds')
                except (ValueError,UnicodeError):
                    info.warnings.append(tr('Der Aufnahmezeitpunkt ist nicht lesbar.'))
            info.location=gps_location(nested[0x8825])
            info.coordinates=gps_coordinates(nested[0x8825])
            for group,values,names,labels in groups:
                for tag,value in sorted(values.items(),key=lambda item:str(item[0])):
                    if tag in (0x8769,0x8825,0xA005):continue
                    if len(info.rows)>=512:break
                    code=tr('{p0} (0x{p1:04X})', p0=(names.get(tag,tr('Unbekannt'))), p1=(tag)) if isinstance(tag,int) else str(tag)
                    if tag in range(40091,40096) and isinstance(value,bytes):
                        value=value.decode('utf-16-le',errors='replace')
                    info.rows.append((group,tr(labels[tag]) if tag in labels else tr('EXIF-Feld 0x{p0:04X}', p0=tag),_text(value),code))
        check()
    except (OSError,ValueError,KeyError,TypeError,SyntaxError,Image.DecompressionBombError) as exc:
        info.captured=None;info.location=None;info.coordinates=None;info.rows=[];info.error=str(exc)
    return info
