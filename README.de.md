# PhotoSpaceViewer

**Sprache / Language: Deutsch · [English — README & user manual](README.md)**

**Deine Fotos als erkundbare Karte.** PhotoSpaceViewer ist ein freier, lokaler
KI-Fotobetrachter für Windows: Fotos organisieren, visuell ähnliche Bilder finden
und die Sammlung mit semantischer Textsuche auf Deutsch oder Englisch durchsuchen.
Ähnliche Motive liegen auf einer zoombaren Ähnlichkeitskarte nebeneinander.
Bildanalyse und Suche laufen lokal; deine Originalfotos bleiben unverändert.

[Installation und Paketbau](docs/INSTALLATION.md) ·
[Textsuche im Handbuch](#4-bilder-mit-text-finden) · [Lizenzen](NOTICE.md)

**Die Sammlung im Überblick:** Viele Bildgruppen bilden eine gemeinsame Karte.
Rechts sind die Einstellungen für die Gruppierung geöffnet.

![Gesamtübersicht der Bildcluster mit geöffneten Karteneinstellungen](docs/images/map-settings.png)

[Installation](#installation) · [Handbuch](#handbuch) ·
[Fehlerhilfe](#fehlerhilfe-und-grenzen) · [Datenschutz und Lizenzen](#datenschutz-und-lizenzen) ·
[Entwicklung](#kommandozeile-und-entwicklung) · [Dokumentation](#dokumentation)

## Überblick

- Drei Ansichten: Bildraster, freie Ähnlichkeitskarte und Ordnerstruktur.
- Ganze Ordnerbäume oder ein komplettes Laufwerk hinzufügen: Beim Aktualisieren
  werden alle unterstützten Bilder im gewählten Ordner und seinen Unterordnern einbezogen.
- Mehrere Fotoquellen, inkrementelle Aktualisierung und gespeicherte Projekte.
- Lokale KI-Bildanalyse mit SigLIP 2; Grafikkarte optional, CPU-Betrieb möglich.
- Optionale Textsuche auf Deutsch und Englisch, mit einstellbarer Mindestähnlichkeit.
- Zeitraumfilter, EXIF-Anzeige und optionale Ortskarte für Bilder mit GPS-Daten.
- Gespeicherte Projekte mit Vorschaubildern und Karten; Originaldateien bleiben unverändert.
- Oberfläche auf Deutsch und Englisch. Eigener Anwendungscode unter MIT.

**Stand:** frühe Version 0.1.0, Windows zuerst. Ein vollständiger Import von
100.000 echten Fotos und andere Betriebssysteme sind noch nicht abgenommen.
Eine Karte zeigt visuelle Ähnlichkeit, keine verlässliche Klassifikation.

## Screenshots

**Näher heranzoomen:** Die Ähnlichkeitskarte gruppiert verwandte Bilder.
Einzelne Bildgruppen werden erkennbar; die Übersicht rechts oben hilft bei der
Orientierung.

![Ähnlichkeitskarte mit Bildgruppen und Navigationsübersicht](docs/images/similarity-map.png)

**Bis zum einzelnen Motiv:** Weiteres Hineinzoomen zeigt die Fotos innerhalb
einer Gruppe – hier Elektronik- und Aufbauaufnahmen.

![Detailansicht einer Gruppe mit Elektronik- und Aufbauaufnahmen](docs/images/similarity-detail.png)

## Installation

Es gibt noch keinen eigenständigen Windows-Installer. Du installierst
PhotoSpaceViewer einmal mit PowerShell; danach kannst du es per Doppelklick starten.

### 1. Voraussetzungen und Programmordner vorbereiten

- Windows mit **Python 3.11 in 64 Bit**.
- Internet für die Einrichtung und mehrere GB freier SSD-Speicher für
  Bibliotheken, Modelle und Projekte.
- Wähle in Schritt 2 zwischen CPU-Betrieb und NVIDIA-GPU-Beschleunigung.
  Die GPU-Variante benötigt eine kompatible NVIDIA-Grafikkarte samt Treiber.

Lade das Repository über **Code → Download ZIP** herunter und entpacke es
vollständig. Alternativ kannst du es mit Git klonen. Öffne den entpackten
Programmordner, in dem `pyproject.toml` und `Start-PhotoSpaceViewer.cmd` liegen,
und öffne dort PowerShell, etwa über die Explorer-Adresszeile: `powershell`
eingeben und Enter drücken.

Prüfe die Python-Version:

```powershell
python --version
```

Die Ausgabe muss mit `Python 3.11.` beginnen. Falls Python nicht gefunden wird
oder eine andere Version erscheint, siehe [Einrichtungshilfe](docs/INSTALLATION.md#hilfe-bei-der-einrichtung).

### 2. Installieren — CPU oder NVIDIA-GPU wählen

Führe diese Befehle nacheinander in derselben PowerShell aus. Warte jeweils,
bis der Befehl beendet ist. Fahre bei einer Fehlermeldung nicht mit dem nächsten fort.

Erstelle zuerst die eigene Python-Umgebung:

```powershell
python -m venv .venv
```

Führe dann **genau eine** der beiden Varianten aus:

#### Variante A: CPU

Die Bildanalyse läuft auf dem Prozessor; eine NVIDIA-Grafikkarte ist nicht nötig.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

#### Variante B: NVIDIA-GPU (CUDA 13.0)

Die Bildanalyse verwendet den bisher geprüften CUDA-13.0-Paketstand;
eine kompatible NVIDIA-Grafikkarte samt Treiber ist erforderlich.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install .
```

In der Anwendung unter **Bildanalyse-Einstellungen → Berechnung** die Option
**Automatisch (GPU / CPU)** wählen. Ist CUDA nicht verfügbar, verwendet sie die
CPU. **Nur Prozessor** erzwingt den CPU-Betrieb.

Beide Varianten installieren die Programmbibliotheken in `.venv`. Eine
Aktivierung der Umgebung ist nicht nötig. **Die KI-Modelle werden erst später
auf deine Aufforderung heruntergeladen.** Weitere Hilfe bietet die
[vollständige Installationsanleitung](docs/INSTALLATION.md).

### 3. Starten und erste Bilder laden

```powershell
.\.venv\Scripts\photospaceviewer.exe gui
```

Für spätere Starts genügt ein Doppelklick auf **Start-PhotoSpaceViewer.cmd**
im Programmordner. Behalte den Programmordner einschließlich `.venv` bei.

In der Anwendung: **Neues Projekt** → leeren Speicherordner außerhalb deiner
Fotoordner wählen → **Ordner hinzufügen** → **Bildmodell herunterladen**
(falls angeboten, ungefähr 372 MB) → **Bilderkarte aktualisieren**.
Die [ausführliche Anleitung zum ersten Projekt](#1-erstes-projekt-und-erste-bildkarte)
erklärt Fortschritt, Abbruch und spätere Aktualisierungen.

### Optional: Textsuche und weitere Bildformate

Die Installation oben reicht zum Betrachten und für die Suche nach ähnlichen
Bildern. Für die Suche mit Wörtern folge [Textsuche einrichten](#4-bilder-mit-text-finden).
Dafür werden zusätzliche Bibliotheken und ein separat bestätigter
Textmodell-Download von ungefähr 1,55 GB benötigt.

[HEIC/HEIF einrichten](#8-sprache-und-bildformate) ·
[GPU, Fehlerhilfe und Paketbau](docs/INSTALLATION.md)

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

**Einmal einen Ordner auswählen – die ganze Sammlung erfassen.** Du kannst zum
Beispiel `D:\` hinzufügen, um beim Aktualisieren alle zugänglichen, unterstützten
Bilder auf diesem Laufwerk einschließlich aller Unterordner ins Projekt
aufzunehmen. Unterordner musst du nicht einzeln hinzufügen. Weitere Quellordner
lassen sich später ergänzen.

Wenn `D:\` eine Quelle ist, muss der Projektordner auf einem anderen Laufwerk
liegen, zum Beispiel `C:\Bildprojekte\Laufwerk-D`. Er muss außerhalb aller
ausgewählten Quellen bleiben.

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

#### Gelöschte, verschobene oder vorübergehend fehlende Bilder

Beim Öffnen eines Projekts werden nicht alle Originale erneut geprüft. Bis zur
bewussten Aktualisierung verwendet die Anwendung die gespeicherten Pfade.

| Situation | Verhalten |
|---|---|
| Ein Original fehlt vor einer Aktualisierung | Vorhandene Vorschauen und gespeicherte Kartenkacheln können weiter sichtbar sein. Das Öffnen des Originals scheitert; der Fehler steht in der Statuszeile. Neue Originaldetails und EXIF-Daten können nicht gelesen werden. |
| Eine neue Kachel benötigt ein nicht lesbares Original | Der Renderer zeichnet einen roten Rahmen um dessen Bildfläche. Das ist keine dauerhafte Fehlend-Markierung: Gespeicherte Kacheln und Vorschauen können weiter normal aussehen. |
| Eine Datei fehlt nach vollständigem, erfolgreichem Scan ihres erreichbaren Quellordners | **Bilderkarte aktualisieren** bzw. **Ordner aktualisieren** in der Ordneransicht setzt den alten Eintrag auf inaktiv. Er verschwindet aus der aktualisierten Karte und neuen Suchen. Pfade, Vektoren, Metadaten, Vorschauen und ältere Kacheln werden nicht vollständig gelöscht. |
| Eine Datei wird innerhalb der gescannten Quellen umbenannt oder verschoben | Der neue Pfad gilt als neuer Katalogeintrag. Die Bilderkarten-Aktualisierung analysiert ihn erneut; eine reine Ordneraktualisierung braucht keine KI. Der Umzug wird nicht automatisch erkannt; bisherige Bildkennung und Kartenposition werden nicht übertragen. |
| Ein ganzer eingerichteter Quellordner oder ein Laufwerk ist nicht erreichbar | Vorhandene Einträge bleiben erhalten. Der Aktivitätsverlauf meldet die fehlende Quelle. Laufwerk verbinden oder ursprünglichen Pfad wiederherstellen. Auch das Verschieben eines kompletten eingerichteten Quellordners kann diesen Fall auslösen. |
| Der Scan wird abgebrochen oder meldet Lesefehler | Für eine nicht vollständig gelesene Quelle erfolgt kein vollständiger Löschabgleich. Noch nicht besuchte Dateien gelten nicht pauschal als gelöscht. |
| Eine Datei kehrt an ihren ursprünglichen Pfad zurück | Aktualisieren kann den vorhandenen Eintrag reaktivieren. Stimmen Größe und Änderungszeit noch überein, lassen sich gespeicherte Merkmale wiederverwenden; andernfalls wird die Datei erneut verarbeitet. |

Eine eigene Liste fehlender Originale oder ein durchgängiges Warnsymbol an
allen betroffenen Bildern gibt es derzeit nicht. Zum Wiederverbinden eines
bestehenden Eintrags muss der ursprüngliche Pfad wiederhergestellt werden;
ein Relink-Assistent fehlt. Bei dauerhaft verschobenen Quellen kann ein neues
Projekt den neuen Ort erfassen, ohne die alten Pfade mitzunehmen.

Die Modelle werden je Revision projektübergreifend unter
`%LOCALAPPDATA%\Bilderatlas\models` gespeichert. Spracheinstellung und
Projektliste liegen ebenfalls unter `%LOCALAPPDATA%\Bilderatlas`.
Der frühere Verzeichnisname bleibt aus Kompatibilitätsgründen erhalten.
`BILDERATLAS_MODEL_CACHE` kann den Modellcache auf einen anderen lokalen Pfad legen.

[Speicherbedarf des Projekts erklärt](docs/PRIVACY.md#wie-viel-speicherplatz-benötigt-das-projekt).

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
| Original nicht erreichbar | Laufwerk verbinden und gespeicherten Quellpfad prüfen; siehe [fehlende oder verschobene Bilder](#gelöschte-verschobene-oder-vorübergehend-fehlende-bilder) |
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
Modellbereitstellung und die optionale Ortskarte nötig.

Originale werden gelesen, ohne sie zu verändern oder vollständig ins Projekt
zu kopieren. Das Projekt speichert erkennbare Vorschauen und Kartenkacheln,
vollständige Quellpfade, Bildvektoren aus 768 Zahlen und optional Aufnahmezeiten
und GPS-Koordinaten. Die Anwendung verschlüsselt Projekte und Caches nicht.
Öffentliche Modellgewichte, Spracheinstellung, zuletzt geöffnete Projektpfade
und Straßenkartenkacheln liegen standardmäßig separat unter
`%LOCALAPPDATA%\Bilderatlas`.

[Was analysiert wird, was in der Datenbank steht und alle Speicherorte](docs/PRIVACY.md) ·
[Featurevektoren erklärt](docs/PRIVACY.md#wie-sehen-die-featurevektoren-aus).
Projektordner sind private Fotodaten und kein Backup der Originale.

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

## Dokumentation

Ein kompakter Projektüberblick mit direkten Markdown-Quellen steht im
[Dokumentationsindex für KI-Agenten](llms.txt) (Englisch).

| Einstieg | Inhalt |
|---|---|
| [English README & user manual](README.md) | Englische Standardseite mit Installation und Bedienung |
| [Deutsches Handbuch](#handbuch) | Projekte, Ansichten, Bild- und Textsuche, Metadaten |
| [Installation und Paketbau](docs/INSTALLATION.md) | CPU-/GPU-Einrichtung, optionale Erweiterungen, Entwicklung |
| [Architektur und Primärquellen](docs/RESEARCH.md) | Bildmodelle, Projektion, Kartenrenderer und lokale Verarbeitung |
| [Entwicklungsstand](docs/PLAN.md) | Umgesetzter Umfang, Prüfergebnisse und offene Grenzen |
| [Datenschutz und gespeicherte Daten](docs/PRIVACY.md) | Originale, Analyse, Featurevektoren, Datenbankinhalt und Speicherorte |
| [Lizenzen und Fremdsoftware](docs/THIRD_PARTY.md) | Abhängigkeiten und Lizenznachweise |
| [Sicherheitsmeldungen](SECURITY.md) | Vertrauliche Meldung von Sicherheitsproblemen (Englisch) |

Paketname: `photospaceviewer`; Python-Modul: `atlas`. Version, Abhängigkeiten und
Startbefehle stehen in [pyproject.toml](pyproject.toml). Code-Einstiegspunkte:
[Kommandozeile](atlas/__main__.py), [Desktop-Oberfläche](atlas/desktop.py),
[Import und Kartenberechnung](atlas/pipeline.py), [Projektkatalog](atlas/catalog.py).
