# Datenschutz und gespeicherte Daten

**Sprache / Language: Deutsch · [English — Privacy and stored data](PRIVACY.en.md)**

PhotoSpaceViewer verarbeitet Fotos und Suchtexte lokal. Die Anwendung hat keinen
Foto-Upload, keinen Cloud-Inferenzdienst und keine Analyse-Telemetrie. Sie legt
jedoch zusätzliche Dateien mit privaten Bildinhalten und Metadaten an.
**Ein Projektordner ist kein anonymisierter Datensatz und kein Fotobackup.**
Diese Beschreibung gilt für Version 0.1.0 und die normalen Anwendungsabläufe.

## Was passiert mit den Originalbildern?

- Die ausgewählten Fotoordner werden einschließlich Unterordnern durchsucht.
  Die Anwendung erfasst unterstützte Bilddateien und liest sie zur Verarbeitung.
- Originale werden weder überschrieben noch umbenannt, verschoben oder gelöscht.
  Auch EXIF-Daten und eingebettete Beschreibungen werden nicht zurückgeschrieben.
- Die Originaldateien werden nicht vollständig ins Projekt kopiert. Für Import,
  EXIF-Anzeige und tiefen Zoom werden sie am gespeicherten Quellpfad erneut gelesen.
- **Original öffnen** übergibt die Datei an die Windows-Standardanwendung.
  Was diese externe Anwendung anschließend speichert oder überträgt, bestimmt sie selbst.
- Fotoquelle und Projektordner müssen getrennt sein und dürfen einander nicht
  enthalten. Der Import überspringt symbolische Links und Windows-Reparse-Punkte.

Ein Lesefehler wird je Bild vermerkt und beendet nicht den gesamten Import.
Das Öffnen und Lesen kann Betriebssystemfunktionen wie Dateizugriffszeiten oder
externe Sicherungsprogramme beeinflussen; PhotoSpaceViewer schreibt keine
Bildänderungen in die Originale.

## Was wird analysiert?

| Verarbeitung | Gelesene Daten und Ergebnis |
|---|---|
| Bestand und Änderungen | Vollständiger Dateipfad, Dateigröße und Änderungszeit. Beim Aufbereiten wird außerdem ein SHA-256-Prüfwert über die Originaldatei berechnet. Er ist kein Verschlüsselungsverfahren. |
| Bildaufbereitung | Die Datei wird dekodiert, die EXIF-Ausrichtung berücksichtigt und eine RGB-Darstellung erzeugt. Transparenz wird auf einen dunklen Hintergrund gelegt. Dabei kann das vollständige Bild vorübergehend im Arbeitsspeicher liegen. |
| Vorschau | Eine separate JPEG-Vorschau mit höchstens 256 × 256 Pixeln und erhaltenem Seitenverhältnis wird gespeichert. |
| KI-Bildmerkmale | Eine Arbeitskopie mit höchstens 512 × 512 Pixeln durchläuft die Vorverarbeitung des SigLIP-2-Modells: Skalierung, mittiger Zuschnitt auf 224 × 224 und Normalisierung. Das Modell berechnet daraus einen Bildvektor. Es wird lokal zur Auswertung verwendet und nicht mit den Nutzerfotos weitertrainiert. |
| Kartenanordnung | Gespeicherte Bildvektoren werden zu zweidimensionalen Positionen verarbeitet. Die Ordneransicht verwendet Ordnerstruktur und Bildanzahl und benötigt keine KI-Inferenz. |
| Aufnahmezeit | Für den Zeitraumfilter oder eingeschalteten Zeit-Einfluss wird EXIF `DateTimeOriginal` im Projekt zwischengespeichert. Keine Ersetzung durch Dateidatum und keine Zeitzonenumrechnung. |
| Aufnahmeort | Bei eingeschaltetem Orts-Einfluss werden GPS-Breite und -Länge im Projekt zwischengespeichert. Nur das Anzeigen der Ortskarte benötigt einen externen Kartendienst. |
| EXIF-Anzeige | Auf Anforderung werden weitere vorhandene Metadaten gelesen und im Fenster angezeigt, etwa Kameramodell, Urheber, Seriennummern oder Kommentare. Es wird kein vollständiger EXIF-Dump im Projektkatalog gespeichert. |
| Textsuche | Die eingegebene Phrase wird lokal in einen Textvektor umgewandelt und mit gespeicherten Bildvektoren verglichen. Bildsuche verwendet den gespeicherten Vektor des ausgewählten Beispielbilds. |

Es gibt keine separate Gesichtserkennung, Personenidentifizierung, OCR-Pipeline,
automatische Verschlagwortung oder erzeugte Bildbeschreibung. Gesichter und
sichtbare Schrift können wie andere Bildinhalte trotzdem die KI-Merkmale beeinflussen.

### Wie sehen die Featurevektoren aus?

Das aktuelle Bildmodell erzeugt **768 Zahlen pro Bild**. Ein schematischer,
verkürzter Ausschnitt sieht so aus; die Werte stammen nicht aus einem Nutzerfoto:

```text
[0.012, -0.043, 0.008, ..., 0.027]  # insgesamt 768 Zahlen
```

Die Zahlen beschreiben den Bildinhalt gemeinsam. Eine einzelne Stelle lässt
sich nicht verlässlich als „Hund“, „rot“ oder eine andere feste Eigenschaft lesen.
Die Vektoren werden auf Länge 1 normalisiert; die Suche vergleicht ihre Richtung
über Kosinusähnlichkeit. Ein hoher Suchwert ist keine Wahrscheinlichkeit.

In `atlas.sqlite` steht der Vektor als binärer `float32`-Block in
`images.vector`: **768 × 4 = 3.072 Byte pro analysiertem Bild**, zuzüglich
Datenbank-, Index- und sonstigem Speicherbedarf. Modellkennung und Vorverarbeitung
stehen gesondert im Modellschlüssel. Der Vektor ist weder eine JPEG-Kopie noch
Verschlüsselung oder zugesicherte Anonymisierung. Er erlaubt inhaltliche
Vergleiche und ist als sensible Bildableitung zu behandeln. Datum und GPS werden
getrennt gespeichert; sie verändern die für Bild- und Textsuche gespeicherten
768 Bildmerkmale nicht.

## Was liegt im Projektverzeichnis?

Nicht jede Datei entsteht sofort; manche werden erst bei einer passenden
Ansicht oder Funktion angelegt.

| Datei oder Ordner | Inhalt |
|---|---|
| `atlas.sqlite` | Projektkatalog mit Dateiverweisen, Bildmerkmalen, ausgewählten Metadaten, Kartenpositionen und Einstellungen; Details unten. Die Original-Bilddateien sind nicht als BLOB enthalten. |
| `atlas.sqlite-wal`, `atlas.sqlite-shm` | Zeitweise SQLite-Begleitdateien für Transaktionen und gleichzeitige Zugriffe. Insbesondere das WAL kann noch nicht in die Hauptdatei übernommene Daten enthalten. |
| `thumbs/<SHA-256>.jpg` | Erkennbare JPEG-Vorschaubilder mit höchstens 256 × 256 Pixeln. |
| `tiles/*.png` | Gerenderte Kartenausschnitte verschiedener Ansichten, Zoomstufen und Filter. Beim tiefen Zoom können sie Details aus den Originalpixeln enthalten. Der Cache hat standardmäßig ein Nutzdatenbudget von 256 MiB mit periodischer Bereinigung. |
| `preview-colors.sqlite` | Durchschnittliche RGB-Farbe je Vorschaubild-Prüfwert für weit herausgezoomte Ansichten. |
| `reference-*.npz` | Numerische Projektionsreferenzen: reduzierte Merkmale ausgewählter Referenzbilder, Bildkennungen, Koordinaten und PCA-Parameter. Bei Metadatengewichtung können abgeleitete Aufnahmezeit-/GPS-Angaben und deren Parameter enthalten sein. |
| `import.lock` und zeitweise temporäre Dateien | Sperre gegen gleichzeitige Projektänderungen und Zwischendateien beim Schreiben. Nach einem Absturz können Reste zurückbleiben. |
| `models/` in älteren Projekten | Früher dort abgelegte öffentliche Modellgewichte. Sie können beim Übernehmen in den gemeinsamen Cache im alten Projekt erhalten bleiben. |

### Wie viel Speicherplatz benötigt das Projekt?

Ein fester Prozentsatz gegenüber den Originalen lässt sich nicht angeben.
Entscheidend sind Bildanzahl, Motive, Originalformat und die schon betrachteten
Zoomstufen. Kleine oder bereits stark komprimierte Originale können im Verhältnis
mehr Projektspeicher verursachen als große Originaldateien.

| Bestandteil | Speicherbedarf |
|---|---|
| JPEG-Vorschau | Höchstens 256 × 256 Pixel, JPEG-Qualität 85. Die tatsächliche Dateigröße hängt vom Bildinhalt ab; es gibt keine feste Byte-Größe je Vorschau. |
| Bildvektor | Genau 3.072 Byte pro KI-analysiertem Bild, ohne Datenbank-Overhead. Bei 100.000 Bildern sind das rund 293 MiB allein für die Vektoren. In einer reinen Ordneransicht entstehen noch keine KI-Vektoren. |
| Bildkartenkacheln | Standardmäßig 256 MiB Nutzdatenbudget für das gesamte Projekt, nicht pro Bild oder Ansicht. Die Bereinigung läuft periodisch; das Budget ist keine harte Obergrenze für den gesamten Projektordner oder jeden Zwischenstand. |
| Katalog, Farbcache und Referenzen | Zusätzlich abhängig von Bild- und Ordneranzahl, Metadaten, Einstellungen und Referenzständen. Auch SQLite-Indizes und zeitweilige Transaktionsdateien benötigen Platz. |

**Nur ein Rechenbeispiel, keine Messung:** Bei einem Original von 3 MB und einer
angenommenen JPEG-Vorschau von 20 KB benötigt die Vorschau etwa **0,7 %** der
Originalgröße. Dazu kommen 3.072 Byte Vektordaten und die anteiligen übrigen
Projektdaten. Hier bedeuten KB 1.000 Byte und MB 1.000.000 Byte.
Bei 100.000 solchen angenommenen Vorschauen wären es 2 GB für `thumbs/`,
zuzüglich Vektoren, Kacheln, Datenbank und Referenzen. Das belegt weder einen
üblichen Kompressionsfaktor noch die Importleistung für 100.000 Fotos.

Für eine reale Sammlung ist die tatsächliche Größe des Projektordners maßgeblich.
Nicht mehr verwendete Vorschauen und alte Referenzen bleiben derzeit teilweise
erhalten. Modellgewichte und der separate Straßenkarten-Cache liegen zusätzlich
[außerhalb des Projekts](#was-wird-außerhalb-des-projekts-gespeichert).

### Was steht in der Datenbank?

| Tabelle bzw. Tabellenfamilie | Gespeicherte Angaben |
|---|---|
| `roots` | Absolute Pfade der gewählten Foto-Wurzelordner. |
| `images` | Stabile Bildkennung `id`, vollständiger Pfad `path` einschließlich Dateiname, Größe `size`, Änderungszeit `mtime`, SHA-256 `digest`, Breite/Höhe, relativer Vorschaubildpfad `thumb`, Modellschlüssel `model`, Vektor-BLOB `vector`, Rasterposition `x/y`, Fehlertext sowie Importstatus `active/seen`. Fehlertexte können private Pfade enthalten. |
| `image_dates` | Gelesene Aufnahmezeit, zugehörige Bildkennung, Dateistand, Reader-Version, Fehlertext und Quellenbezeichnung. |
| `image_locations` | Gelesene GPS-Breite und -Länge, Bildkennung, Dateistand, Reader-Version und Fehlertext. |
| `projection_points`, `free_positions`, `folder_positions` | Ungerundete Projektionspunkte und getrennte Positionen bzw. Bildrechtecke für die Ansichten. |
| `folders` | Ordnerpfade, Anzeigenamen, Hierarchietiefe, Bildanzahlen und Flächen der Ordneransicht. |
| `bounds`, `free_bounds`, `folder_bounds`, `folder_regions` | Räumliche Suchindizes für sichtbare Bilder und Ordnerflächen; SQLite erzeugt dazu weitere interne Tabellen. |
| `meta` | Projekt- und Modellstand, Projektionsverfahren, Zufallsseed, Parameter und Bibliotheksversionen, Referenzdateiname, Kartenrevisionen, Karteneinstellungen, letzte Ansicht und Zeitraumfilter. Außerdem Zusammenfassungen der letzten Importe mit Zählwerten, Laufzeiten und gegebenenfalls Fehlermeldungen. |

Suchphrasen, Textvektoren und die numerischen Suchbewertungen werden nicht in den
Projektkatalog geschrieben. Die Trefferliste liegt im Fenster; der lokale
Suchfilter hält höchstens vier Bewertungen mit Bildkennungen und Scores im RAM.
**Gerenderte gefilterte Kartenkacheln können dennoch im Ordner `tiles/` verbleiben.**
Das ist keine Speicherung der Suchphrase, kann aber Teile einer Treffermenge zeigen.

## Was wird außerhalb des Projekts gespeichert?

Unter Windows gelten standardmäßig folgende Orte. `%LOCALAPPDATA%` bezeichnet
das lokale Anwendungsdatenverzeichnis des angemeldeten Windows-Benutzers.
Der frühere Name `Bilderatlas` bleibt aus Kompatibilitätsgründen erhalten.

| Ort | Inhalt und Lebensdauer |
|---|---|
| `%LOCALAPPDATA%\Bilderatlas\models` | Projektübergreifender Cache öffentlicher Bild-/Textmodellgewichte, Tokenizer, Konfigurationen und Download-Verwaltungsdateien. Keine von PhotoSpaceViewer dort abgelegten Nutzerfotos, Bildvektoren oder Suchtexte. Mit `BILDERATLAS_MODEL_CACHE` ist ein anderer Pfad möglich. |
| `%LOCALAPPDATA%\Bilderatlas\settings.json` | Gespeicherte Spracheinstellung. |
| `%LOCALAPPDATA%\Bilderatlas\recent-projects.ini` | Bis zu zwölf zuletzt geöffnete Projektpfade. **Öffnen → Liste leeren** entfernt diese Historie, keine Projekte. |
| `%LOCALAPPDATA%\Bilderatlas\map-cache\tiles.sqlite` | Separater Cache der optionalen Straßenkarte, standardmäßig mit 256 MiB Nutzdatenbudget. Enthält Kartenbilder, Kachelschlüssel und HTTP-Cacheangaben, keine Fotos. Er kann Rückschlüsse auf betrachtete Orte erlauben. |
| Programmordner, `.venv`, gegebenenfalls `.atlas-work/` und Paketmanager-Caches | Anwendung, Python-Bibliotheken, vorbereitete Browserdateien und Anbieterarchive. Entwicklungs-/Bauartefakte sind vom Fotoprojekt getrennt; Paketmanager und Bibliotheken können eigene konfigurationsabhängige Caches führen. |
| Arbeitsspeicher und GPU-Speicher | Dekodierte Bilder, begrenzte Bildcaches, geladene Modelle, Suchphrasen, Textvektoren, Suchbewertungen und angezeigte EXIF-Daten. Das eingebettete Browserprofil ist flüchtig; es wird kein dauerhaftes Browserprofil für die Bildkarte angelegt. |

Der Aktivitätsverlauf wird als begrenzte Liste im Fenster geführt, nicht als
eigene dauerhafte Logdatei. Fehlertexte und Importberichte können aber im
Projektkatalog stehen. Kommandozeilenausgaben oder umgeleitete Konsolenlogs
können Pfade und Suchergebnisse enthalten. **Pfad kopieren** und die Kopierfunktion
der EXIF-Anzeige schreiben auf Nutzeraktion in die Systemzwischenablage.

Windows, Treiber und externe Programme können zusätzlich Auslagerungs- und
Absturzdateien, Zwischenablageverläufe, Backups oder synchronisierte Kopien
anlegen. Die Anwendung garantiert keine spurenfreie Verarbeitung oder Löschung.

## Was bleibt nach Entfernen oder Ausschalten erhalten?

Das Handbuch beschreibt [fehlende Originale, sichtbare Hinweise und verschobene Dateien](../README.de.md#gelöschte-verschobene-oder-vorübergehend-fehlende-bilder).
Die folgenden Angaben zur Inaktivierung gelten nach einem vollständigen Scan
der erreichbaren Quelle, auch bei einer Laufwerkswurzel wie `D:\`. Ist eine
Quelle vollständig getrennt oder nicht lesbar, bleiben ihre Einträge erhalten.

- Wenn ein Original bei einer vollständigen Aktualisierung fehlt, wird sein
  Datensatz zunächst mit `active=0` ausgeblendet. Das löscht vorhandene Pfade,
  Vektoren, Metadaten, Vorschauen und Kartenkacheln nicht vollständig.
- Zeit-/Orts-Einfluss auf **0** zu setzen entfernt bereits gelesene Metadaten
  nicht. Frühere Referenzdateien und nicht mehr verwendete Vorschauen werden
  derzeit nicht vollständig automatisch bereinigt. Kachelbereinigung ist kein
  vollständiges Löschen aller Daten zu einem Bild.
- Nach dem Schließen kann der eigene Projektordner gelöscht werden, ohne
  Originalfotos zu löschen. Modellcache, Projekt-Historie und Straßenkarten-Cache
  liegen separat und bleiben dabei erhalten. Das ist keine sichere Löschung von
  Datenträgern, Backups oder synchronisierten Kopien.
- Für eine Sicherung die Anwendung schließen und den ganzen Projektordner
  kopieren; Originalfotos separat sichern. Ein Projekt allein ersetzt sie nicht.

**Projektdateien und Caches werden von PhotoSpaceViewer nicht verschlüsselt.**
Ihr Zugriffsschutz hängt vom Betriebssystem, Dateirechten und Speicherort ab.
Auch ohne Originaldateien enthalten Projekte erkennbare Bildinhalte und private
Metadaten. Sie gehören nicht in öffentliche Repositories oder unbedacht in
freigegebene bzw. synchronisierte Ordner.

## Netzwerkgrenzen

- `atlas/server.py` bindet ausschließlich an `127.0.0.1`, mit zufälligem Port und zufälligem Sitzungstoken. Das ist Kommunikation zwischen dem eingebetteten Viewer und dem lokalen Python-Prozess. Der Dienst stellt ausschließlich lesende GET-Endpunkte bereit.
- `atlas/desktop.py` blockiert Browser-Ressourcen außerhalb dieses exakten lokalen URL-Präfixes mit einem `QWebEngineUrlRequestInterceptor`. Ein zusätzliches Content-Security-Policy-Header beschränkt Skripte und Verbindungen. OpenSeadragon und Leaflet werden nur beim Paketbau mit festen Versionen und Prüfsummen aus der npm-Registry bezogen und sind danach lokale Paketdateien. Qt WebChannel kommt aus dem separat installierten Qt-Paket. Kein CDN ist im laufenden Viewer nötig; der Paketbau liest keine persönlichen Fotoquellen oder Projektdateien ein.
- `atlas/embedding.py` lädt das KI-Modell normalerweise mit `local_files_only=True`. Die Modellbereitstellung hat eine ausdrückliche eigene Aktion (`setup-model` bzw. Schaltfläche). Sie lädt eine festgelegte öffentliche Gewichtsdatei von Hugging Face herunter; keine Bilder oder Bildpfade werden dabei übertragen. Hugging-Face-Telemetrie wird vor dem Bibliotheksimport deaktiviert.
- Die optionale Textsuche in `atlas/text_search.py` lädt Textgewichte und Tokenizer ebenfalls nur nach ausdrücklicher Bereitstellung (`setup-text-model` bzw. bestätigte Schaltfläche). Installation des pip-Extras, Programmstart, Projektwechsel und Suchen lösen keinen Modelldownload aus. Suchtexte werden ausschließlich lokal in Vektoren umgewandelt; keine Übersetzungs- oder Such-API. Tokenizer nur aus dem lokalen, revisionsgebundenen Snapshot und ohne fremden Python-Code laden. Der öffentliche Modellcache enthält keine Suchtexte. Trefferliste und Suchtext bleiben im Fenster und werden nicht in den Projektkatalog geschrieben.
- Die erstmalige Python-Paketinstallation benötigt die Paketquellen. Danach laufen Import, Bildinferenz und Kartenansicht ohne Internetzugriff. GPU-Berechnungen erfolgen lokal.
- Für die optionale Atlas-Eingrenzung hält der lokale Kartenserver höchstens vier Suchauswertungen mit Bildkennung und skalarem Score im Arbeitsspeicher. Keine Suchscores oder Suchphrasen werden dafür in die Projektdatenbank geschrieben. Browseranfragen enthalten nur eine kurzlebige Auswertungskennung und den Schwellwert; sie bleiben beim vorhandenen lokalen Dienst. Gesonderte Filterkennungen trennen gefilterte Kacheln vom vollständigen Atlas im begrenzten Projekt-Kachelcache.

### Optionale Ortskarte

„Karte (Internet)“ steht nur bei auswertbaren GPS-Koordinaten zur Verfügung. Sie öffnet ein getrenntes Fenster mit beim Paketbau vorbereitetem, lokal verfügbarem Leaflet. Dessen Browser darf ebenfalls nur mit seinem eigenen Loopback-Dienst kommunizieren. Ein begrenzter nativer Kachelabruf lädt ausschließlich die angeforderten HTTPS-Kacheln des konfigurierten Anbieters; Weiterleitungen werden abgewiesen. Kein Foto, Dateiname oder Bildpfad ist in dieser Schnittstelle vorhanden. Der Quellenverweis überträgt nur die lokale Serverherkunft, keinen Sitzungstoken und keine privaten URL-Pfade. Es findet keine Ortsnamensuche statt.

Der Kacheldienst sieht die IP-Adresse und die durch Kacheladressen bestimmten geografischen Ausschnitte. Die Anzeige kennzeichnet den Internetzugriff vor dem Klick und erklärt ihn im Fenster. Ohne Verbindung bleibt die Bildersammlung vollständig nutzbar; nur die Ortskarte kann fehlen. Die bisherige Netzwerksperre der Bilderkarte wird nicht erweitert. Es werden keine Cookies gespeichert oder an Kartenanbieter gesendet.

Angeforderte Kacheln werden unter `%LOCALAPPDATA%\Bilderatlas\map-cache\tiles.sqlite` lokal zwischengespeichert, mit 256 MiB Nutzdatenbudget. HTTP-Laufzeiten, `no-store`, ETag und Änderungsdatum werden berücksichtigt; bei fehlender verwertbarer Laufzeit gilt die vom Standardanbieter geforderte Sieben-Tage-Vorgabe. Es gibt keine Vorab- oder Massenladefunktion. Dieser Cache kann Rückschlüsse auf betrachtete Orte erlauben und gehört nicht ins GitHub-Repository.

## Dokumentationsbilder und Prüfumfang

Die öffentlichen README-Screenshots wurden ausdrücklich für die Dokumentation
bereitgestellt. Sie zeigen auch echte Fotos; lokale Pfadangaben im
Einstellungsbild wurden undurchsichtig abgedeckt. Die Anwendung erstellt oder
veröffentlicht solche Screenshots nicht automatisch.
[Herkunft und Bearbeitung](images/README.md).

Die Beschreibung wurde mit Datenbankschema, Import, Bildvorverarbeitung,
Kachelrenderer und den Speicherfunktionen abgeglichen. Vorhandene Prüfungen
umfassen Offline-Import mit gesperrtem Python-Socket, unveränderte Originale,
Browser-URL-Filter und die Grenzen des lokalen Servers und der Ortskarte.
Echte SigLIP-2-Inferenz ohne Internetfreigabe nach der Modellbereitstellung
wurde in früheren Abnahmen geprüft. Das ist kein vollständiges Sicherheitsaudit
aller Abhängigkeiten oder des Betriebssystems.

Code-Einstiege: [Import](../atlas/pipeline.py), [Katalog](../atlas/catalog.py),
[Bildaufbereitung](../atlas/imaging.py), [Bildmodell](../atlas/embedding.py),
[Textsuche](../atlas/text_search.py), [Projektionsreferenz](../atlas/layout.py),
[Kacheln](../atlas/tiles.py), [Metadaten](../atlas/map_metadata.py).
Sicherheitsprobleme bitte [vertraulich melden](../SECURITY.md).
[Lizenzen und Fremdsoftware](THIRD_PARTY.md).
