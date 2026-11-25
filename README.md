# PhotoSpaceViewer

Früher Bilderatlas. Der neue Name gilt in beiden Oberflächensprachen.
Bestehende Projekte, lokale Modelle und Einstellungen werden weiterverwendet.

Ein lokaler Bildbetrachter für Windows mit vergrößerbarer Ähnlichkeitskarte. Neue Implementierung neben dem unveränderten Referenzprototyp: **SigLIP 2 → Landmark-UMAP/ANN → SQLite-Raumindex → gekachelter OpenSeadragon-Viewer**.

## Jetzt starten

Doppelklick auf **`Start-PhotoSpaceViewer.cmd`**. Die Projektumgebung ist auf diesem Rechner eingerichtet.

1. „Neues Projekt“ wählen: ein Speicherordner außerhalb der Fotoquellen.
2. Einen oder mehrere Fotoordner hinzufügen. Unterordner werden automatisch berücksichtigt.
3. Unter **„Bilder anordnen“** auf **„Bilderkarte aktualisieren“** klicken. Falls das Bildmodell noch fehlt, zuerst **„Bildmodell herunterladen“** wählen; es gilt einmalig für alle Projekte. Modellwahl und Prozessor/Grafikkarte stehen unter **„Bildanalyse-Einstellungen“**.
4. Mausrad vergrößert und verkleinert, Ziehen verschiebt. Übersichtskarte und Pos1 bringen Orientierung. Klick öffnet das Original in der Windows-Standardanzeige. Rechtsklick bietet Explorer-Auswahl und Pfadkopie.
5. Für zusätzliche Bilder weitere Ordner ergänzen und aktualisieren. Vorhandene Positionen bleiben stabil. **„Karte neu anordnen“** unter **„Bildanalyse-Einstellungen“** berechnet bewusst eine neue Karte.

**Ein Motiv suchen:** Links unter **„Bilder suchen“** eine deutsche oder englische
Suchphrase eingeben und **„Bilder suchen“** oder Enter drücken. Die Trefferliste
öffnet sich rechts. Falls nötig führt **„Textsuche einrichten“** zur optionalen
Installation und Modellbereitstellung. Bildanalyse und Textsuche haben getrennte,
ausdrücklich bezeichnete Zustandsanzeigen. Der **„Aktivitätsverlauf“** lässt sich
bei Bedarf aufklappen; Fortschritt und Abbruch erscheinen während laufender Arbeit.

Im rechten Suchbereich lässt sich die **Mindestähnlichkeit** einstellen. Mit
**„Nur Suchtreffer im Atlas“** erscheinen in allen Ansichten nur Bilder ab diesem
Wert, auch mehr als die 100 angezeigten Listentreffer. Änderungen wirken ohne
erneute KI-Auswertung; die vorhandenen Bildpositionen bleiben erhalten.

**„Öffnen …“** bietet neben der Dateiauswahl die **zwölf zuletzt verwendeten Projekte**, zuletzt geöffnet zuerst. Ein Klick öffnet direkt das gespeicherte Projekt. Vollständige Pfade stehen im Tooltip; gleiche Projekte erscheinen nur einmal. Die Liste bleibt nach einem Programmneustart erhalten, lokal unter `%LOCALAPPDATA%\Bilderatlas\recent-projects.ini`. Nicht erreichbare Projekte bleiben für später in der Liste; beim Anklicken erscheint ein Hinweis. **„Liste leeren“** entfernt ausschließlich die Historie, keine Projekte oder Bilder.

Beim **Rechtsklick auf ein Bild** zeigt das Menü das **Aufnahmedatum mit Uhrzeit** und den **Aufnahmeort**, soweit in den Metadaten vorhanden. Der Ort wird als GPS-Koordinaten und gegebenenfalls gespeicherte Ortsbeschreibung angezeigt; es gibt keine Ortsnamensuche im Internet. Fehlende Angaben werden nicht durch Datei-Datum oder geschätzte Positionen ersetzt. Das Menü erscheint sofort, die Angaben werden im Hintergrund aus dem Original ergänzt.

**Aufnahmeort anklicken:** „Karte (Internet)“ öffnet eine Straßenkarte mit Markierung. Ohne Internet oder bei nicht erreichbarem Kartenanbieter erscheint ein Hinweis; die Bildersammlung bleibt benutzbar. Keine Anmeldung und kein API-Schlüssel nötig. Der Kartenanbieter erhält die IP-Adresse und die angeforderten Kartenausschnitte; Fotos und Bildpfade werden nicht übertragen. Quellenhinweis und Lizenztexte für Leaflet/OpenStreetMap sind enthalten.

**„EXIF anzeigen …“** öffnet eine eigene Detailansicht mit Bild-, Kamera-, Aufnahme- und GPS-Angaben. Das Suchfeld grenzt Eigenschaften und Werte ein; ausgewählte Zeilen lassen sich kopieren. Die Kennungsspalte enthält die technischen EXIF-Namen. Große Binärfelder, etwa herstellerspezifische Daten, werden als Größenangabe zusammengefasst. Originaldateien bleiben unverändert.

**Verschieben mit Nachlauf:** Beim Ziehen folgt die Karte direkt der Maus. Nach schnellem Loslassen gleitet sie weiter; je schneller die Bewegung, desto weiter. Langsames Verschieben bleibt präzise. Erneutes Anfassen stoppt das Gleiten. Das gilt für alle drei Kartenansichten. Das Mausrad vergrößert und verkleinert weiterhin.

## Drei Ansichten desselben Projekts

**Programmsprache:** Im Menü **Sprache / Language** zwischen **Deutsch** und
**English** wählen. Die Einstellung wird für den Benutzer gespeichert und beim
nächsten Programmstart übernommen. Projekte und gespeicherte Karten bleiben
unverändert. Alle Übersetzungen liegen lokal; weitere Sprachen lassen sich über
Sprachdateien ergänzen. [Anleitung und Aufwand](docs/I18N.md).

Die obere Leiste ist nach Aufgaben gegliedert:

- **Kartenansicht:** „Bildraster“, „Ähnlichkeitskarte“ und „Ordnerstruktur“ verwenden dieselben Bilder und Quellordner.
- **Filter:** „Zeitraum“ grenzt Bilder nach ihrer Aufnahmezeit ein.
- **Einstellungen:** „Karteneinstellungen“ öffnet die Werte für Gruppierung und Darstellung.
- **Darstellung:** „Vollbild (F11)“ zeigt die Karte bildschirmfüllend.

Das **Bildraster** ordnet ähnliche Bilder auf gleichmäßigen Bildplätzen an. Hinweise beim Verweilen des Mauszeigers erklären die drei Ansichten.

Die **Ähnlichkeitskarte** zeigt die ungerundeten UMAP-basierten Positionen mit Lücken zwischen Gruppen. Ein einheitlicher Maßstab erhält die relativen Projektionsabstände; nur kollidierende Bildplätze werden lokal verschoben. Es gibt kein orthogonales Raster und keine überlappenden Bilder. Das bewahrt mehr der ursprünglichen Kartenform, garantiert aber keine bessere semantische Qualität: Schon UMAP und anschließend die Kollisionsauflösung verzerren Abstände. Auch weit entfernte Gruppen haben keine verlässliche semantische Entfernungsskala.

Beim ersten Öffnen der freien Ansicht wird ihre Geometrie aus der gespeicherten Referenz erzeugt, ohne Modellladen oder erneute Bildanalyse. Danach bleibt sie im Projekt gespeichert. Beim Ergänzen bleiben vorhandene Plätze stabil. Die bisherige Rasterkarte bleibt separat verfügbar.

### Karteneinstellungen

**„Karteneinstellungen“** trennt die **Gruppierung der Bilder** von der **Darstellung der Ähnlichkeitskarte**. Erläuterungen beim Verweilen des Mauszeigers erklären die Wirkung. **„Standardwerte wiederherstellen“** setzt die Felder zurück, **„Änderungen anwenden“** übernimmt die Werte und startet die nötige Berechnung im Hintergrund. Die übernommenen Werte werden pro Projekt gespeichert.

| Einstellung | Standardwert | Wirkung |
|---|---|---|
| Vergleichsbilder | 30 | Anzahl ähnlicher Bilder für die Gruppierung; kleine Werte betonen kleine Gruppen, größere Werte breitere Zusammenhänge |
| Auflockerung | 0,15 | Kleinere Werte ergeben kompaktere Gruppen, größere Werte eine lockerere Anordnung |
| Streuung | 2,0 | Streuung der berechneten Anordnung relativ zur Auflockerung |
| Bildabstand | 16 | Garantierter Mindestabstand reservierter Bildplätze in der freien Karte, bei 256 Karteneinheiten pro Platz; zoomt mit |
| Kartenmaßstab | 1,0 | Faktor auf den automatisch ermittelten Maßstab der freien Karte; größere Werte lassen mehr Raum |

Die ersten drei Werte berechnen **Bildraster und Ähnlichkeitskarte** aus vorhandenen Bildmerkmalen neu, ohne KI-Inferenz. Abstand und Maßstab ändern nur die Ähnlichkeitskarte. Die Ordnerstruktur verwendet diese Einstellungen nicht. Die Standardwerte sind die getesteten Atlas-Vorgaben, keine automatisch für jede Sammlung optimierten Werte.

Auch **„Karte neu anordnen“** verwendet unmittelbar die gespeicherten Featurevektoren: kein Modellladen und kein erneuter Bildimport. Neue Vektoren sind beim Aktualisieren nur für neue/geänderte Bilder oder nach einem Wechsel des Bildmodells nötig.

Die Ordnerstruktur zeigt verschachtelte, farbige Flächen ähnlich einer WinDirStat-Treemap. Die Fläche richtet sich nach der **Bildanzahl**. Bilder liegen in ihrem jeweiligen Ordnerbereich; Unterordner bilden eigene Bereiche. Ein Klick auf einen Ordnernamen zoomt in dessen Bereich. Originalbild-, Explorer- und Pfadaktionen funktionieren wie in der Ähnlichkeitskarte. Die Ordneransicht braucht kein KI-Modell; „Ordner aktualisieren“ liest den Bestand und erzeugt nur die nötigen Vorschaubilder und Ordnerpositionen.

Die letzte Ansicht wird pro Projekt gespeichert. Beim Umschalten in derselben Sitzung bleiben Zoom und Kartenposition je Ansicht erhalten. Die KI-Koordinaten werden durch die Ordneransicht nicht verändert. Neue/geänderte Fotos können bereits in der Ordneransicht erscheinen, bevor ihre KI-Merkmale berechnet wurden; die Ähnlichkeitsansicht weist dann auf die ausstehende Aktualisierung hin.

### Optionale Textsuche auf Deutsch und Englisch

Bei der Installation mit `python -m pip install ".[text]"` auswählbar; derselbe
Befehl ergänzt die Erweiterung auch später. Links unter **„Bilder suchen“** bei
Bedarf **„Textsuche einrichten“** wählen und das Textmodell separat bereitstellen (rund 1,55 GB Download, einmalig
für alle Projekte). Danach lokal nach Motiven wie „Hund im Schnee“ oder „dog in
the snow“ suchen. Die vorhandenen KI-Bildmerkmale und Kartenpositionen werden
wiederverwendet. Ohne Erweiterung bleiben alle bisherigen Funktionen nutzbar.
[Installation, Bedienung und Lizenzhinweise](docs/TEXT_SEARCH.md).

### Was ein Projekt speichert

Ein Projekt ist ein **persistenter Bildkatalog** der ausgewählten Wurzelordner einschließlich ihrer Unterordner. Es enthält Dateiverweise, Vorschaubilder, KI-Merkmale sowie die gespeicherten Layouts aller Ansichten. Die Originalbilder bleiben an ihrem Quellort; für Originalpixel und externe Bildanzeige müssen sie dort erreichbar sein. Öffnen führt keinen neuen Ordnerscan und keine neue KI-Kartierung aus. Aktualisieren ist für neue, geänderte oder entfernte Dateien gedacht. Die Ordner-Treemap kann sich dabei neu aufteilen; bestehende KI-Positionen bleiben beim Ergänzen stabil.

### Tastaturnavigation in allen Ansichten

- **Pfeiltasten:** Karte verschieben; **Umschalt + Pfeil:** größere Strecke.
- **Plus/Minus:** hinein-/herauszoomen.
- **Pos1:** gesamte Karte anzeigen.

Die Karte bzw. Kartenfläche muss den Tastaturfokus haben; nach Ansichtswechsel und Verarbeitung wird er dorthin gesetzt. Eingabefelder und native Auswahllisten behalten ihre normale Tastaturbedienung.

### Vollbild der Atlasansicht

**F11**, **„Vollbild (F11)“** in der Werkzeugleiste oder **⛶** direkt bei den Karten-Zoomknöpfen schaltet auf bildschirmfüllende Karte. Seitenleiste, Werkzeugleiste und Expertenpanel werden ausgeblendet. **Escape**, nochmals **F11** oder **×** bei den Kartenknöpfen führt zurück. Fensterzustand, Seitenleisten und deren Aufteilung werden wiederhergestellt. Funktioniert in Raster-, freier und Ordneransicht; die vorhandene Karte bleibt geladen.

### Zeitraum nach Aufnahmezeitpunkt

**„Zeitraum“** unter **„Filter“** oder **◷** bei den Kartenknöpfen öffnet den Zeitfilter, auch im Vollbild. Die hervorgehobene Schaltfläche zeigt an, dass die Zeitauswahl geöffnet ist.

- **Von / Bis einschließlich:** Datum über den Kalender wählen, Uhrzeit sekundengenau eingeben. Beide Grenzen sind eingeschlossen.
- **Zwei Zeitregler:** Start und Ende verschieben; die Felder zeigen die gewählten Zeitpunkte. Die obere Griffhälfte steuert den Start, die untere das Ende, auch bei gleichem Zeitpunkt.
- **Letzte 30 / 365 Tage:** Zeitraum vor dem jüngsten gespeicherten Aufnahmezeitpunkt. **Gesamter Zeitraum** schaltet den Filter aus und zeigt wieder alle Bilder.
- **Ohne Aufnahmezeitpunkt einbeziehen:** fehlende oder noch nicht eingelesene Aufnahmezeiten zusätzlich zeigen. Die Statuszeile unterscheidet bekannte, fehlende und noch einzulesende Zeiten.

Maßgeblich ist ausschließlich **EXIF `DateTimeOriginal`**, als gespeicherte Kamerazeit ohne Zeitzonenumrechnung. Dateiänderungsdatum, EXIF-Änderungsdatum und Dateiname werden nicht als Aufnahmezeit ausgegeben. Dateien ohne diesen EXIF-Wert bleiben ohne Aufnahmezeitpunkt; reine XMP- oder separate Sidecar-Datumsangaben werden derzeit nicht ausgewertet.

Beim ersten Öffnen des Zeitfilters werden Aufnahme-Metadaten im Hintergrund eingelesen. **Abbrechen** im Auswahlbereich oder in der Seitenleiste stoppt den Vorgang; gespeicherte Teilergebnisse bleiben erhalten. **Aufnahmezeiten einlesen** setzt fort bzw. prüft neue/geänderte Dateien. Nach dem erstmaligen Anlegen des Index aktualisiert die Anwendung ihn auch bei **Kartieren / Aktualisieren** bzw. **Ordner aktualisieren** automatisch.

Zeitraum und Option werden pro Projekt gespeichert. Gefiltert werden sichtbare Bilder, Übersichtskacheln und Bildtreffer in allen drei Ansichten. Positionen, Zoom und Featurevektoren bleiben erhalten; es gibt kein neues UMAP-Layout und keine KI-Inferenz. In der Ordneransicht bleiben die Flächen bestehen; bei aktivem Filter werden die ungefilterten Ordneranzahlen ausgeblendet. Die Kopfzeile zeigt die sichtbare Zahl im Verhältnis zur Gesamtzahl.

Beim Kartieren zeigt die Seitenleiste vier Phasen: Ordner prüfen, Bilder analysieren, Karte berechnen und speichern. Für bekannte Arbeitsmengen erscheinen Prozent, bearbeitete Bilder bzw. Optimierungsschritte und eine geschätzte Restzeit der aktuellen Phase. Laufzeit und Phase bleiben auch während längerer Vorbereitungen sichtbar. Beim ersten Ordnerscan und bei Bibliotheksaufrufen ohne zählbare Arbeit bleibt der Balken unbestimmt; es wird kein erfundener Gesamtfortschritt angezeigt.

Vorhandene Bildgewichte benötigen keinen Download; die Analyse startet beim Aktualisieren automatisch. Fehlen sie, erscheint **„Bildmodell herunterladen“**. Ein nötiger Download zeigt MiB, Prozent und Übertragungsrate, danach folgen getrennte Statusmeldungen für Initialisierung, Laden und GPU-Übertragung. Beim Projektwechsel bleibt das Modell geladen; die Farbdemo verdrängt es ebenfalls nicht aus dem Speicher.

Die vorbereitete Karte aus **180 erzeugten Testbildern**, mit echtem SigLIP 2 auf der GPU kartiert, lässt sich sofort öffnen:

```powershell
.\.venv\Scripts\python.exe -m atlas gui --project .atlas-work/semantic/project
```

Es wurden keine persönlichen Fotoordner eingelesen. Die bereits heruntergeladenen Gewichte sind im gemeinsamen Cache `%LOCALAPPDATA%\Bilderatlas\models` verfügbar. Alle Projekte verwenden dieselbe passende Modellrevision. Beim ersten Einsatz nach einem Programmneustart wird das Modell automatisch von der SSD in RAM/GPU geladen; ein Projektwechsel innerhalb der Anwendung benötigt diese Initialisierung nicht erneut.

Ältere Projekt-Caches unter `Projekt\models` werden bei Bedarf einmalig lokal übernommen; die bisherigen Dateien bleiben erhalten. Der Cachepfad kann über `BILDERATLAS_MODEL_CACHE` auf einen anderen lokalen Speicherort gelegt werden. Die Übernahme der vorbereiteten Gewichte ist auf diesem Rechner bereits erfolgt.

## Lokal und offen

Bilddateien, Pfade, Merkmale und Ähnlichkeitskarten bleiben auf deinem Rechner. Internet wird für die Paketinstallation, die ausdrücklich ausgelöste Modellbereitstellung und die optionale Ortskarte benötigt. Die Bilderkarte verwendet einen gegen fremde Browser-Anfragen gesperrten Dienst auf `127.0.0.1`; die Anzeigeskripte sind lokal enthalten. Bildverarbeitung und Bildersammlung funktionieren nach der Einrichtung offline. Nur die optionale Straßenkarte kann ohne Verbindung fehlen. [Details und Prüfungen](docs/PRIVACY.md).

Der eigene Anwendungscode steht unter der [MIT-Lizenz](LICENSE), Copyright (c) 2026 Thomas Naiser. Fremdsoftware behält ihre ursprünglichen Autoren und Lizenzen. Ein HEIC-Decoder wird weder mitgeliefert noch gebaut oder heruntergeladen. Bei Bedarf beschafft und installiert der Nutzer eine kompatible Erweiterung selbst direkt beim Drittanbieter; deren eigene Lizenzbedingungen gelten weiterhin. Qt behält seine LGPL-Bedingungen. Die gewählten SigLIP-2-Gewichte sind unter Apache 2.0 verfügbar. Der ausdrücklich erlaubte NVIDIA-CUDA-Unterbau ist nicht vollständig quelloffen; CPU-Betrieb ist möglich. [Komponenten und Lizenzen](docs/THIRD_PARTY.md), [Lizenzprüfung und offene Installer-Fragen](docs/LICENSE_REVIEW.md).

## Was diese Version kann

- Rekursiver, inkrementeller Katalog mit mehreren Quellen, persistenten Identitäten und Wiederaufnahme nach Abbruch.
- JPEG, PNG, WebP, AVIF, BMP, GIF und TIFF; HEIC/HEIF mit separat installiertem Decoder. Bei Animationen/Mehrbilddateien wird eine Darstellung je Datei kartiert.
- Defekte oder über 64 Megapixel große Bilder werden einzeln mit Fehler im Katalog und im Importprotokoll erfasst. Reparse-Points/Junctions/Symlinks werden ausgelassen.
- Gebatchte lokale KI-Inferenz, CUDA FP16 mit Verringerung der Teilbatchgröße bei Inferenz-Speichermangel; CPU FP32 als Alternative.
- Persistente Referenzkarte aus höchstens 10.000 Landmark-Bildern. Weitere Bilder werden über ANN-Nachbarn interpoliert; es handelt sich um UMAP-basierte Kartierung, nicht um ein vollständiges UMAP-Fit aller Bilder.
- Überlappungsfreie Bildplätze. Gelöschte Bilder bleiben intern mit reserviertem Platz erhalten, damit ein später wieder verfügbares Bild seine Position zurückbekommt. Globales Neuanordnen gibt diese Plätze frei.
- Farbige Übersicht, Vorschaubilder und bedarfsgeladene Originalpixel im selben Kartenviewer. In sehr dichten/weit entfernten Bereichen werden repräsentative Farben aus vorhandenen Thumbnails gezeigt; beim Hineinzoomen echte Bilddetails. Kein Vorladen sämtlicher Originale.
- Begrenzte Browser-, Thumbnail- und Originalbild-Speichercaches. Kachel-Festplattenbudget 256 MiB; Bereinigung nach je 64 neuen Kacheln, daher ist ein begrenzter Überhang möglich. Persistente Merkmale und Thumbnails gehören zum Projektbestand; alte nicht mehr referenzierte Thumbnail-/Referenzdateien werden in v0.1 noch nicht automatisch bereinigt.

Pixelebene meint native räumliche Auflösung. Die Kartendarstellung verwendet 8-Bit-RGB, transparente Bereiche werden auf den dunklen Kartenhintergrund zusammengesetzt. RAW-Entwicklung, HDR/16-Bit-Inspektion und vollständiges ICC-Farbmanagement gehören noch nicht zu dieser Version; für die Originalanzeige wird die Windows-Verknüpfung genutzt.

Die früher türkisfarbenen Dichtemarkierungen sind durch Bildfarben ersetzt. Diese Farben werden bei Bedarf lokal aus Vorschaubildern ermittelt und in `preview-colors.sqlite` im Projekt gespeichert; der Speicher enthält höchstens 8192 Farben gleichzeitig. Die Übersicht fasst höchstens 4096 räumliche Farbvertreter pro Kachel zusammen. Fehlende Vorschaubilder erhalten eine rötliche Ersatzmarkierung und werden später erneut versucht. Eine neue Renderer-Kennung umgeht alte türkisfarbene Kacheln automatisch – kein Löschen des Projekts und keine neue KI-Kartierung erforderlich.

## Gemessener Stand

Zielrechner: Windows, Python 3.11.9, CUDA-kompatible NVIDIA-Grafikkarte geeignetem Grafikspeicher. Alle folgenden Daten sind synthetisch; sie belegen unterschiedliche Teile des Systems.

| Prüfung | Ergebnis |
|---|---|
| 100.000 Katalogeinträge, 300 räumliche Abfragen | p95 **0,47 ms** |
| Bereits erzeugte Kacheln desselben Tests | etwa **3–4 ms** pro Kachel |
| 100.000 synthetische 768d-Vektoren, echte PCA/UMAP/ANN/Platzierung | **157,8 s**, 100.000 eindeutige Plätze |
| Unverändertes 100k-Layout nochmals prüfen | **0,81 s** |
| Echte SigLIP-2-GPU-Sonde, Batch 32, inklusive Vorverarbeitung | **153,8 Bilder/s**, ohne Dateidekodierung/Scan/Layout |
| Kleiner vollständiger Import, 180 erzeugte PNGs | Bildanalyse einschließlich Lesen/Thumbnail: **3,4–4,2 s**; zusätzlicher Layoutlauf **18–33 s**, u. a. Numba-Start und gleichzeitige Tests |
| Unveränderter 180-Bilder-Lauf | **0,20 s** Pipeline, ohne erneutes Laden des Modells |
| Freie Karte: 100.000 synthetische 2D-Ziele, Platzierung/Speicherung ohne UMAP-Fit | **52,63 s**, keine Überlappung; Raumabfragen p95 **0,843 ms** |
| Kurzer 100k-Pan-/Zoom-Test im echten eingebetteten WebGL-Viewer | **59,0 rAF-Frames/s**, p95 16,8 ms; keine Messung physischer Bildschirm-FPS |

Ein vollständiger Import von 100.000 echten Originaldateien und die subjektive semantische Qualität auf deiner Sammlung sind **noch nicht abgenommen**. Aus den GPU-Sondenzahlen lässt sich keine verlässliche Gesamtdauer für einen echten Fotobestand ableiten. [Prüfprotokoll](docs/VERIFICATION.md).

## Installation auf einem weiteren Windows-Rechner

Python 3.11 x64 und genügend SSD-Speicher verwenden. Die Befehle im heruntergeladenen Repository-Hauptverzeichnis ausführen. Die Standardinstallation enthält keinen HEIC-Decoder. Python-Abhängigkeiten werden durch pip installiert; Browserbibliotheken werden mit festen Versionen und Prüfsummen automatisch beim Paketbau bezogen. Danach benötigt die Bildansicht keine Online-Bibliotheken. [GitHub-Installation, GPU-Auswahl und Paketbau](docs/INSTALLATION.md).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\photospaceviewer.exe gui
```

Für eine CPU-Installation statt der CUDA-Lockdatei zuerst die CPU-Pakete, dann das Projekt installieren:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

## Kommandozeile und Tests

### Optionale HEIC-Unterstützung vom Drittanbieter

Unter **Hilfe → HEIC-Unterstützung …** steht ein Link zur
[Anbieterseite von pillow-heif](https://pypi.org/project/pillow-heif/).
Beschaffung und Installation erfolgen durch den Nutzer nach dessen Anleitung
in derselben Python-Umgebung wie PhotoSpaceViewer. Danach die Anwendung neu starten.
Beispiel: `.\.venv\Scripts\python.exe -m pip install pillow-heif`.
Auch eine bereits installierte kompatible `pi_heif`-Erweiterung wird erkannt.
PhotoSpaceViewer bietet weder Decoderdateien noch einen eigenen Decoder-Download an.

Ohne Erweiterung werden neue HEIC-/HEIF-Dateien mit einem Hinweis übersprungen,
ohne sie als beschädigte Bilder zu zählen. Ihre Katalogeinträge bleiben für eine
spätere Aktualisierung erhalten. Vorhandene HEIC-Karten, Vorschaubilder und
Aufnahmezeitpunkte werden weiterverwendet; neue Aufnahmedaten bleiben bis zur
Verfügbarkeit des Decoders zurückgestellt. Die Originalpixelanzeige solcher
Dateien benötigt weiterhin den Decoder. Andere Formate funktionieren ohne ihn.

Die Lizenz- und gegebenenfalls Patentbedingungen des gewählten Drittanbieter-
Pakets bleiben relevant. Separates Installieren ist keine pauschale Zusicherung,
dass jede Decoder-Kombination oder spätere Weitergabe lizenzkonform wäre.

### Befehle

```powershell
# Explizite Modellbereitstellung; keine Fotos nötig
.\.venv\Scripts\python.exe -m atlas setup-model

# Eine oder mehrere Quellen; spätere Aufrufe verwenden den gespeicherten Bestand
.\.venv\Scripts\python.exe -m atlas index --project D:\AtlasProjekte\MeineKarte --source D:\Fotos --source E:\WeitereFotos
.\.venv\Scripts\python.exe -m atlas index --project D:\AtlasProjekte\MeineKarte

# Offline-Farbdemo; bildet Farbe statt KI-Semantik ab
.\.venv\Scripts\python.exe -m atlas demo --count 180 --view

# Tests; eigener Temp-Ordner im Workspace
New-Item -ItemType Directory -Force .atlas-work | Out-Null
.\.venv\Scripts\python.exe -m pytest -q --basetemp .atlas-work/tests-local

# Messungen: frisches Verzeichnis benutzen, um alte Resultate zu erhalten
.\.venv\Scripts\python.exe scripts/benchmark.py --directory .atlas-work/mein-benchmark
.\.venv\Scripts\python.exe scripts/layout_benchmark.py --directory .atlas-work/mein-layout-benchmark
.\.venv\Scripts\python.exe scripts/gpu_smoke.py
.\.venv\Scripts\python.exe scripts/ui_smoke.py .atlas-work/semantic/project
.\.venv\Scripts\python.exe scripts/ui_motion_smoke.py
```

`Strg+C` bricht CLI-Importe an einem Prüfpunkt ab. Modell-Downloads werden beim nächsten Datenpaket abgebrochen; im normalen App-Start wird dafür der HTTP-Downloader des SDK verwendet. Verbindungsaufbau, Inferenz, Numba-Kompilierung und weitere native Bibliotheksaufrufe können bis zum nächsten Prüfpunkt dauern. Während der UMAP-Optimierung wird Abbruch auch bei Fortschrittsmeldungen geprüft. Derselbe Import setzt gespeicherte Bildmerkmale fort. Die erste Numba-Kompilierung ist langsamer als Folgeläufe.

In der Codex-Sandbox benötigt auch Loopback eine Netzwerkfreigabe. Manche Setuptools-Versionen stolpern über die geschweiften Klammern im Sandbox-Temp-Pfad; ein lokales `TMPDIR` unter `.atlas-work` behebt das. Beides betrifft die Entwicklungsumgebung, nicht den normalen Windows-Start.

Architektur und Entscheidungen: [Konzept](docs/CONCEPT.md), [aktuelle Recherche](docs/RESEARCH.md), [Plan](docs/PLAN.md).
