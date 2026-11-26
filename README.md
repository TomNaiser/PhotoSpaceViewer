# PhotoSpaceViewer

**Deine Fotos als erkundbare Karte.** PhotoSpaceViewer ist ein freier, lokaler
Bildbetrachter für Windows. Ähnliche Motive liegen nebeneinander. Du kannst
hineinzoomen, Originale öffnen und deine Sammlung auf Deutsch oder Englisch
mit einer Suchphrase durchsuchen.

[English readme and manual](README.en.md) · [Installation und Paketbau](docs/INSTALLATION.md) ·
[Textsuche im Handbuch](#4-bilder-mit-text-finden) · [Lizenzen](NOTICE.md)

![Ähnlichkeitskarte mit Bildgruppen und Navigationsübersicht](docs/images/similarity-map.png)

[Installation](#installation) · [Handbuch](#handbuch) ·
[Fehlerhilfe](#fehlerhilfe-und-grenzen) · [Datenschutz und Lizenzen](#datenschutz-und-lizenzen) ·
[Entwicklung](#kommandozeile-und-entwicklung)

## Überblick

- Drei Ansichten: Bildraster, freie Ähnlichkeitskarte und Ordnerstruktur.
- Mehrere Fotoordner mit Unterordnern; inkrementelle Aktualisierung.
- Lokale KI-Bildanalyse mit SigLIP 2; Grafikkarte optional, CPU-Betrieb möglich.
- Optionale Textsuche auf Deutsch und Englisch, mit einstellbarer Mindestähnlichkeit.
- Zeitraumfilter, EXIF-Anzeige und optionale Ortskarte für Bilder mit GPS-Daten.
- Gespeicherte Projekte mit Vorschaubildern und Karten; Originaldateien bleiben unverändert.
- Oberfläche auf Deutsch und Englisch. Eigener Anwendungscode unter MIT.

**Stand:** frühe Version 0.1.0, Windows zuerst. Ein vollständiger Import von
100.000 echten Fotos und andere Betriebssysteme sind noch nicht abgenommen.
Eine Karte zeigt visuelle Ähnlichkeit, keine verlässliche Klassifikation.

## Screenshots

**Von der Sammlung zum Motiv:** Die Ähnlichkeitskarte gruppiert verwandte Bilder.
Beim Hineinzoomen werden die einzelnen Fotos erkennbar; die Übersicht rechts oben
hilft bei der Orientierung.

![Detailansicht einer Gruppe mit Elektronik- und Aufbauaufnahmen](docs/images/similarity-detail.png)

**Gruppierung einstellen:** Kartenparameter sowie optionale Einflüsse von
Aufnahmezeit und Aufnahmeort lassen sich pro Projekt anpassen.

![Ähnlichkeitskarte mit geöffneten Karteneinstellungen](docs/images/map-settings.png)

## Installation

Voraussetzungen: Windows, Python **3.11 in 64 Bit**, Internet für die Einrichtung
und mehrere GB freier SSD-Speicher für Python-Abhängigkeiten, Modell und Projekte.
Eine NVIDIA-Grafikkarte ist optional. Das Bildmodell benötigt ungefähr 372 MB
Download; die optionale Textsuche zusätzlich ungefähr 1,55 GB. Der gesamte
Speicherbedarf hängt auch von der PyTorch-Variante und deiner Bildersammlung ab.

1. Das Repository herunterladen und entpacken oder mit Git klonen.
2. PowerShell im Hauptverzeichnis öffnen, in dem `pyproject.toml` liegt.
3. Eine eigene Umgebung erstellen und installieren:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Mit Textsuche von Anfang an stattdessen:

```powershell
.\.venv\Scripts\python.exe -m pip install ".[text]"
```

Das installiert die Bibliotheken. **Modellgewichte werden dabei nicht geladen.**
OpenSeadragon und Leaflet werden beim Paketbau aus festgelegten, mit SHA-256
geprüften Anbieterarchiven bezogen; Node.js ist nicht erforderlich.

### Starten

```powershell
.\.venv\Scripts\photospaceviewer.exe gui
```

Nach der Installation funktioniert auch ein Doppelklick auf
**Start-PhotoSpaceViewer.cmd**. Die CMD-Datei ist ein Starter für die lokale
Python-Umgebung, kein eigenständiger EXE-Installer.

### CPU oder NVIDIA-GPU

Für eine reine CPU-Installation diese Pakete **vor** der Installation des
Projekts installieren:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

Die unterstützte GPU-Paketvariante verwendet CUDA 13.0. Dafür kann statt
`/cpu` die Quelle `/cu130` verwendet werden; eine kompatible NVIDIA-Grafikkarte
mit passendem Treiber ist nötig. In der Anwendung unter
**Bildanalyse-Einstellungen → Berechnung** zwischen **Automatisch (GPU / CPU)**
und **Nur Prozessor** wählen. Bei fehlendem CUDA verwendet Automatisch die CPU.
[Weitere Installations- und Bauhinweise](docs/INSTALLATION.md).

## Handbuch

Viele Erläuterungen stehen als **Tooltips** direkt an Schaltflächen und
Eingabefeldern: den Mauszeiger kurz darüber stehen lassen. Bei vorhandenen
Modellen werden zusätzliche Bereitschaftszeilen zugunsten einer kürzeren
Seitenleiste ausgeblendet.

### 1. Erstes Projekt und erste Bildkarte

1. **Neues Projekt** wählen und einen eigenen, leeren Speicherordner angeben.
   Er muss außerhalb aller Fotoordner liegen, zum Beispiel `D:\Bildprojekte\Urlaub`.
2. Mit **Ordner hinzufügen** einen oder mehrere Fotoordner auswählen.
   Unterordner werden automatisch einbezogen.
3. Falls angeboten, **Bildmodell herunterladen** wählen. Der Download ist eine
   ausdrückliche Aktion und gilt einmalig für alle Projekte mit derselben Modellrevision.
4. Auf **Bilderkarte aktualisieren** klicken. Ordnerscan, Bildanalyse,
   Kartenberechnung und Speicherung laufen im Hintergrund.
5. Nach Abschluss die Karte erkunden. Ein weiteres Aktualisieren verarbeitet
   neue oder geänderte Bilder und berücksichtigt entfernte Dateien.

**Abbrechen** stoppt an einem geeigneten Prüfpunkt. Gespeicherte Merkmale bleiben
für die Fortsetzung erhalten. Einzelne beschädigte Bilder brechen den Import
nicht ab; Hinweise stehen im aufklappbaren **Aktivitätsverlauf**. Die erste
Kartenberechnung kann durch die Initialisierung länger dauern als spätere Läufe.

Eine **Ordnerstruktur** lässt sich auch ohne Bildmodell aufbauen: in der oberen
Leiste **Ordnerstruktur** wählen und **Ordner aktualisieren** ausführen.

### 2. Navigieren und Originale öffnen

| Aktion | Bedienung |
|---|---|
| Vergrößern/verkleinern | Mausrad oder Plus/Minus |
| Karte verschieben | Ziehen oder Pfeiltasten |
| Größere Schritte | Umschalt + Pfeiltaste |
| Gesamte Karte anzeigen | Pos1 oder Haus-Schaltfläche |
| Original öffnen | Auf ein Bild klicken |
| Bildaktionen | Rechtsklick: Original öffnen, Explorer, Pfad kopieren, EXIF |
| Vollbild | F11 oder Vollbild-Schaltfläche |
| Vollbild verlassen | Escape oder erneut F11 |

Tastaturnavigation funktioniert, wenn die Kartenfläche den Fokus hat. Nach
schnellem Ziehen gleitet die Karte kurz weiter; erneutes Anfassen stoppt sie.
Die kleine Übersichtskarte erleichtert die Orientierung.

Beim Hineinzoomen werden höher aufgelöste Ausschnitte bis zur Originalauflösung
nachgeladen. Für diese Ansicht muss das Original unter seinem gespeicherten
Pfad erreichbar sein. Die externe Originalanzeige verwendet die
Windows-Standardanwendung.

### 3. Die drei Ansichten

| Ansicht | Zweck |
|---|---|
| **Bildraster** | Ähnliche Bilder auf gleichmäßigen Bildplätzen |
| **Ähnlichkeitskarte** | Freie Anordnung mit Gruppen ähnlicher Motive |
| **Ordnerstruktur** | Verschachtelte Flächen nach Ordnern und Bildanzahl |

Alle Ansichten verwenden denselben Katalog. Umschalten startet keine neue
Bildanalyse. Beim ersten Wechsel kann ein noch fehlendes Layout aus vorhandenen
Merkmalen aufgebaut werden. Zoom und Ausschnitt bleiben innerhalb der Sitzung
je Ansicht erhalten; die zuletzt gewählte Ansicht wird im Projekt gespeichert.

Neue Bilder werden in die Ähnlichkeitskarten eingefügt, ohne vorhandene
Bildpositionen global neu zu berechnen. Die Ordnerstruktur darf sich bei
Inhaltsänderungen neu aufteilen. Ordnernamen anklicken, um hineinzu zoomen.
Nahe Nachbarn sind aussagekräftiger als der Abstand zwischen weit entfernten Gruppen.

### Ähnliche Bilder wie ein Beispiel finden

Auf ein bereits analysiertes Bild rechtsklicken und **Ähnliche Bilder finden**
wählen. Das funktioniert im Bildraster, in der freien Karte, in der Ordneransicht
und über das Kontextmenü eines Suchtreffers.

Rechts steht **Ähnlich zu: Dateiname**. Die Liste zeigt die ähnlichsten anderen
Bilder; das Ausgangsbild selbst wird nicht als Treffer aufgeführt. **Auto**,
Mindestähnlichkeit und **Nur Suchtreffer im Atlas** funktionieren wie bei der
Textsuche. Ein Klick zeigt einen Treffer auf der Karte; über dessen Rechtsklick
kannst du die Suche mit diesem Bild fortsetzen.

Diese Bildsuche verwendet gespeicherte KI-Merkmale und braucht kein Textmodell,
keine neuen Gewichte und keine erneute Bildanalyse. Fehlen Merkmale, zuerst
**Bilderkarte aktualisieren** ausführen. Die Suche ändert keine Bildpositionen.

### 4. Bilder mit Text finden

Die Textsuche ist optional. Zur Nachinstallation im Repository-Verzeichnis:

```powershell
.\.venv\Scripts\python.exe -m pip install ".[text]"
```

Die Anwendung anschließend neu starten. Unter **Bilder suchen → Textsuche
einrichten** das **Textmodell bereitstellen**. Vor dem zusätzlichen Download
von ungefähr 1,55 GB wird nachgefragt. Bei einer bereits installierten Anwendung
zeigt der Einrichtungsdialog einen Befehl für ihren tatsächlichen Python-Interpreter.

Das Projekt muss zuvor mit **Bilderkarte aktualisieren** analysiert worden sein.
Dann links eine Phrase wie **„Hund im Schnee“** oder **“dog in the snow”**
eingeben und **Bilder suchen** oder Enter drücken.

- Rechts erscheinen die besten passenden Treffer, höchstens 100 Bilder.
- Vorschaubilder bleiben vollständig sichtbar und behalten ihr Seitenverhältnis,
  auch bei Hochformaten und Panoramen.
- Neue Suchen beginnen oben in der Ergebnisliste.
- Ein Klick auf einen Listentreffer zeigt ihn auf der Karte; Doppelklick oder
  Enter öffnet das Original. Rechtsklick öffnet die Bildaktionen.
- In der Trefferliste mit **↑/↓** durch die Bilder wechseln; der gewählte Treffer
  wird auf der Karte angezeigt. Die Liste behält dabei den Tastaturfokus.
- Die Liste durchsucht die gesamte aktive Sammlung. Ein Klick auf einen Treffer
  deaktiviert gegebenenfalls den Zeitraumfilter, damit das Bild sichtbar wird.

**Ähnlichkeit ist keine Wahrscheinlichkeit.** Der Wert liegt zwischen −1 und 1;
mehr bedeutet größere Übereinstimmung mit der Suchphrase. Auch eine erfolglose
Suchphrase kann die relativ ähnlichsten Bilder liefern. Es werden keine
Bildbeschreibungen oder automatischen Schlagwörter erzeugt.

#### Mindestähnlichkeit und Atlasfilter

**Auto** schlägt je Suchphrase eine Grenze aus den Werten der gesamten Sammlung
vor. Dieser Vorschlag kann relevante Bilder auslassen oder unpassende enthalten.
Den Zahlenwert erhöhen für weniger Treffer, absenken für mehr Treffer.
Eine eigene Änderung schaltet Auto aus; erneutes Einschalten übernimmt den Vorschlag.
**−1** zeigt alle Bilder mit gültigem Suchwert.

Mit **Nur Suchtreffer im Atlas** erscheinen in allen Ansichten **alle Bilder ab
Schwellwert**, auch Treffer jenseits der ersten 100. Die bisherigen Positionen
bleiben erhalten. Ein aktiver Zeitraumfilter schränkt die Kartenansicht zusätzlich
ein. Suchtext und Suchfilter werden nicht im Projekt gespeichert.
[Textsuche im Handbuch](#4-bilder-mit-text-finden).

### 5. Zeitraum und Metadaten

**Zeitraum** in der oberen Leiste oder die Uhr-Schaltfläche öffnet den Filter.
Beim ersten Gebrauch Aufnahmezeiten einlesen lassen; der Vorgang ist abbrechbar
und fortsetzbar. Anfang und Ende sind eingeschlossen. Kalender, Zeitfelder,
Regler und die Auswahl der letzten 30/365 Tage helfen bei der Eingrenzung.
**Gesamter Zeitraum** setzt den Filter zurück.

Verwendet wird EXIF **DateTimeOriginal**, ohne Zeitzonenumrechnung. Datei-Datum
und Dateiname sind kein Ersatz. Mit **Ohne Aufnahmezeitpunkt einbeziehen**
bleiben Bilder ohne verwertbare Aufnahmezeit sichtbar. Der Filter gilt für alle
Kartenansichten, verändert jedoch weder Positionen noch KI-Merkmale.

Rechtsklick zeigt verfügbare Aufnahmezeit und GPS-Koordinaten. **EXIF anzeigen**
öffnet eine durchsuchbare Metadatenliste mit Kopierfunktion. **Karte (Internet)**
öffnet bei vorhandenen GPS-Daten eine optionale Straßenkarte. Deren Anbieter
sieht IP-Adresse und Kartenausschnitt; Fotos und Dateipfade werden nicht übertragen.

### 6. Anordnung verändern

**Bildanalyse-Einstellungen → Karte neu anordnen** berechnet die
Ähnlichkeitskarten aus gespeicherten KI-Merkmalen neu. Vorhandene Bildpositionen
werden dabei ersetzt. Ein Modelldownload oder erneute Bildanalyse ist dafür
nicht nötig. Die Ordnerstruktur hat eine eigene Anordnung.

Unter **Karteneinstellungen** stehen diese projektbezogenen Parameter:

| Parameter | Vorgabe | Wirkung |
|---|---|---|
| Vergleichsbilder | 30 | Kleinere lokale Gruppen oder breitere Nachbarschaften |
| Auflockerung | 0,15 | Kompaktheit der Gruppen |
| Streuung | 2,0 | Verteilung der Gruppen |
| Zeit-Einfluss (%) | 0 (aus) | Aufnahmezeiten zusätzlich zum Bildinhalt berücksichtigen |
| Zeitnähe (Stunden) | 24 | Zeitraum, innerhalb dessen zeitliche Unterschiede zählen |
| Orts-Einfluss (%) | 0 (aus) | GPS-Aufnahmeorte zusätzlich zum Bildinhalt berücksichtigen |
| Ortsnähe (km) | 10 | Entfernung, innerhalb derer Ortsunterschiede zählen |
| Bildabstand | 16 | Mindestabstand der Bildplätze in der freien Karte |
| Kartenmaßstab | 1,0 | Ausdehnung der freien Karte |

**Standardwerte wiederherstellen** setzt nur die Felder zurück.
Erst **Änderungen anwenden** startet die nötige Berechnung. Die ersten drei
Parameter und die optionalen Metadaten betreffen beide Ähnlichkeitsansichten;
Abstand und Maßstab nur die freie Karte. Bildanalyse wird dabei nicht erneut
ausgeführt.

**Aufnahmezeit und -ort:** Zum Ausprobieren etwa Zeit-Einfluss **30**, Zeitnähe
**24 Stunden**, Orts-Einfluss **30** und Ortsnähe **10 km** einstellen und anwenden.
Das ist ein Ausgangspunkt, keine automatisch ermittelte optimale Gewichtung.
**0** schaltet den jeweiligen Einfluss aus; **100** gewichtet ihn genauso hoch
wie den Bildinhalt. Die Zahlen sind keine Wahrscheinlichkeiten. Über die gewählte
Zeit- bzw. Entfernungsspanne hinaus wächst der Zusatzabstand nicht weiter.
Fehlende Angaben werden beim Paarvergleich ausgelassen. Verwendet werden
EXIF-Aufnahmezeiten ohne Zeitzonenumrechnung und gültige GPS-Koordinaten;
Dateiänderungszeiten ersetzen keine fehlenden Aufnahmezeiten.

Beim ersten Aktivieren werden die benötigten EXIF-Daten lokal im Hintergrund
eingelesen und im Projekt zwischengespeichert. Dafür ist weder ein Modelldownload
noch Internet nötig. **Textsuche und „Ähnliche Bilder finden“ bleiben unverändert.**
Anwenden berechnet die Kartenpositionen neu; spätere Ergänzungen erhalten die
bestehenden Positionen. Die Ordneransicht bleibt von diesen Optionen unabhängig.

### 7. Projekte öffnen, sichern und verschieben

Ein Projekt speichert Katalog, vollständige Quellpfade, Vorschaubilder,
KI-Merkmale und Layouts. **Die Originalfotos werden nicht hineinkopiert.**
**Öffnen** lädt ein vorhandenes Projekt, ohne es erneut zu importieren.
Zuletzt geöffnete Projekte stehen im Öffnen-Menü; **Liste leeren** entfernt
nur die Historie.

- **Sichern:** Anwendung schließen und den gesamten Projektordner kopieren.
  Originalfotos separat sichern. Ein Projektbackup allein ist kein Fotobackup.
- **Projekt verschieben:** Anwendung schließen, den gesamten Projektordner
  verschieben und am neuen Ort öffnen. Die Quellfotos müssen weiterhin unter
  den gespeicherten absoluten Pfaden erreichbar sein.
- **Fotoordner verschieben:** Quellpfade werden nicht automatisch umgeschrieben.
  Möglichst ursprüngliche Laufwerksbuchstaben und Pfade erhalten. Bei einer
  neuen Quellstruktur ein neues Projekt erstellen; es gibt derzeit keinen Relink-Assistenten.
- **Projekt entfernen:** Anwendung schließen und nur den eigenen Projektordner
  löschen. Originale und der gemeinsame Modellcache liegen separat.

Die Modelle werden je Revision projektübergreifend unter
`%LOCALAPPDATA%\Bilderatlas\models` gespeichert. Spracheinstellung und
Projektliste liegen ebenfalls unter `%LOCALAPPDATA%\Bilderatlas`.
Der frühere Verzeichnisname bleibt aus Kompatibilitätsgründen erhalten.
`BILDERATLAS_MODEL_CACHE` kann den Modellcache auf einen anderen lokalen Pfad legen.

### 8. Sprache und Bildformate

**Sprache / Language** bietet Deutsch und English. Die Auswahl wird beim
nächsten Start übernommen. Es werden keine Übersetzungsdienste aufgerufen.

Unterstützt werden JPEG, PNG, WebP, AVIF, BMP, GIF und TIFF. Bei Animationen und
Mehrbilddateien wird eine Darstellung je Datei kartiert. HEIC/HEIF benötigt
einen separat vom Nutzer installierten Decoder. **Hilfe → HEIC-Unterstützung**
verlinkt die Anbieterhinweise; die Anwendung liefert und lädt keinen Decoder.
Beispiel für die freiwillige Nachinstallation:

```powershell
.\.venv\Scripts\python.exe -m pip install pillow-heif
```

Danach neu starten und aktualisieren. Ohne Decoder werden neue HEIC-Dateien
zurückgestellt. Bereits gespeicherte Vorschauen bleiben nutzbar; Originalpixel
benötigen weiterhin den Decoder. Für Drittanbieterpakete gelten deren eigene Lizenzen.

## Fehlerhilfe und Grenzen

| Problem | Vorgehen |
|---|---|
| Starter findet Python nicht | Installation oben im Repository-Hauptverzeichnis ausführen; `.venv` muss dort liegen |
| Textsuche weiterhin nicht verfügbar | Den im Einrichtungsdialog angezeigten Interpreter verwenden, Pakete installieren und neu starten |
| Bild-/Textmodell fehlt | Das betreffende Modell ausdrücklich bereitstellen; Pakete und Modellgewichte sind getrennt |
| Keine passenden Bildmerkmale | Zuerst Bilderkarte aktualisieren; nur in der Ordneransicht importierte Bilder besitzen noch keine KI-Merkmale |
| Alte Karte mit älteren Merkmalen | Bilderkarte aktualisieren: ältere Farbmerkmale werden durch KI ersetzt; dabei entstehen neue Positionen |
| GPU-Speicherfehler | Andere GPU-Anwendungen schließen oder unter Berechnung Nur Prozessor wählen |
| Erstes Anordnen dauert länger | Modellinitialisierung und erste Kompilierung abwarten; Fortschritt und Aktivitätsverlauf beachten |
| Original nicht erreichbar | Laufwerk verbinden und gespeicherten Quellpfad prüfen; Vorschaubilder ersetzen kein Original |
| HEIC-Dateien fehlen | Optionalen Decoder installieren, neu starten, erneut aktualisieren |
| Ortskarte bleibt leer | Internet prüfen; Bildersammlung und Ähnlichkeitskarte funktionieren weiterhin lokal |

Bilder über 64 Megapixel werden mit einem Fehler zurückgestellt. RAW-Entwicklung,
HDR-/16-Bit-Inspektion und vollständiges ICC-Farbmanagement sind nicht enthalten;
die Karte verwendet 8-Bit-RGB. Alte, nicht mehr referenzierte Vorschau- und
Referenzdateien werden derzeit nicht automatisch bereinigt.

## Datenschutz und Lizenzen

Bildanalyse, Suchtextverarbeitung und Kartenberechnung laufen lokal. Kein
Foto-Upload, kein Cloud-Inferenzdienst und keine Analyse-Telemetrie im eigenen
Anwendungscode. Internet ist für Installation, ausdrücklich gestartete
Modellbereitstellung und die optionale Ortskarte nötig. Projektdateien enthalten
private Pfade und Bildmerkmale; sie gehören nicht ins öffentliche Repository.
[Datenschutzdetails](docs/PRIVACY.md).

Hinweise zum vertraulichen Melden von Sicherheitsproblemen: [SECURITY.md](SECURITY.md).

Eigener Code: [MIT](LICENSE), © 2026 Thomas Naiser. Fremdsoftware und Modellgewichte
behalten ihre eigenen Lizenzen. [Fremdsoftware](docs/THIRD_PARTY.md),
[Lizenznachweise und Grenzen](docs/THIRD_PARTY.md). Eine spätere gebündelte
Windows-Distribution benötigt eine eigene Prüfung der tatsächlich beigefügten Komponenten.

## Kommandozeile und Entwicklung

PhotoSpaceViewer wurde überwiegend mithilfe generativer KI entwickelt.
Automatisierte Tests und manuelle Funktionsprüfungen begleiten die Entwicklung.
Der KI-Einsatz ist keine Zusicherung der Fehlerfreiheit.

Die Befehle werden im Repository-Hauptverzeichnis ausgeführt:

```powershell
.\.venv\Scripts\photospaceviewer.exe setup-model
.\.venv\Scripts\photospaceviewer.exe gui --project "D:\Bildprojekte\Urlaub"
.\.venv\Scripts\photospaceviewer.exe index --project "D:\Bildprojekte\Urlaub" --source "D:\Fotos"
.\.venv\Scripts\photospaceviewer.exe index --project "D:\Bildprojekte\Urlaub"
.\.venv\Scripts\photospaceviewer.exe setup-text-model
.\.venv\Scripts\photospaceviewer.exe search --project "D:\Bildprojekte\Urlaub" --query "Hund im Schnee" --limit 20
```

`--device cpu` erzwingt den Prozessor. `index --rebuild` erlaubt ausdrücklich
eine vollständige Neuanordnung. `Strg+C` fordert einen Abbruch am nächsten
Prüfpunkt an; native Bibliotheksaufrufe können noch zu Ende laufen.

Tests und Paketbau gehören zur Entwicklung:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test,build]"
.\.venv\Scripts\python.exe -m pytest -q --basetemp .atlas-work/tests-local
.\.venv\Scripts\python.exe scripts/build_package.py
```

[Installation und reproduzierbarer Bau](docs/INSTALLATION.md) ·
[Architektur und Quellen](docs/RESEARCH.md) · [Entwicklungsstand und offene Abnahmen](docs/PLAN.md)
