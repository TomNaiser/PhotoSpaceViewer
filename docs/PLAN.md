# Entwicklungsstand und nächste Abnahmen

Stand: 28.11.2026. Produktumfang und Bedienung: [English](../README.md) · [Deutsch](../README.de.md).
Technische Entscheidungen und Primärquellen: [RESEARCH.md](RESEARCH.md).

## Umgesetzt

- Persistenter Katalog, rekursive Quellen und inkrementelle Aktualisierung.
- Lokale SigLIP-2-Bildanalyse, optionaler Textencoder und CPU-/CUDA-Pfad.
- Bildraster, freie Ähnlichkeitskarte, Ordnerstruktur und Originalpixel-Zoom.
- Stabile bestehende Bildpositionen beim Ergänzen der Ähnlichkeitskarten.
- Zeitraumfilter, EXIF-Ansicht, optionale GPS-Ortskarte und Vollbild.
- Textsuche mit automatischer/manueller Schwelle und optionalem Atlasfilter.
- Bildsuche über „Ähnliche Bilder finden“ im Bildkontextmenü und in Suchtreffern;
  verwendet vorhandene Merkmale ohne Textmodell oder erneute Inferenz.
- Deutsch/Englisch, gespeicherte Projekte und gemeinsamer Modellcache.
- Aktuelle Handbücher in beiden Sprachen; Herkunftshinweise für Beispielbilder.
- Öffentliche Dokumentation auf aktuelle Handbücher, Architektur, Datenschutz
  und Lizenznachweise begrenzt. Alte interne Berichte sind ausgeschlossen.
- Getrennter Bezug von Modellgewichten und optionalen HEIC-Erweiterungen.

## Letzter funktionaler Nachweis

Letzter vollständiger Regressionstest: 227 bestanden, eine Plattformausnahme.
Die anschließenden UI- und Dokumentänderungen wurden separat mit gezielten
Prüfungen abgenommen; der letzte dieser Läufe umfasste 32 Tests. Paketbau und
Dokumentverweise sind geprüft; die Wheel-Installation war Teil einer früheren
Abnahme. Die Umstellung alter
Farbmerkmale auf das unterstützte KI-Modell ist regressionsgeprüft.
Der ursprüngliche Screenshot-Beispieldatensatz besteht aus erzeugten Bildern.
Zusätzliche bereitgestellte Sammlungsscreenshots sind separat dokumentiert;
sichtbare lokale Ordnerpfade wurden vor der Aufnahme ins Repository abgedeckt.
Keine allgemeine Plagiats-, Patent- oder Markenfreigabe wird daraus abgeleitet.
Die Dokumentbereinigung wurde zusätzlich mit zehn gezielten Paket-/Importprüfungen
abgenommen. Eine explizite Dokumentliste begrenzt den Inhalt des Quellarchivs;
veraltete interne Notizen werden nicht ausgeliefert.

## Noch offen

- Vollständige Neuinstallation auf einem frischen Windows-System.
- End-to-End-Abnahme mit 100.000 echten Originalbildern und gemessenem Ressourcenbedarf.
- Suchqualität auf unterschiedlichen realen Bildbeständen und Sprachen.
- Dauerhafte Bildschirm-FPS sowie physische Touch-/Stiftbedienung.
- Zusätzliche Betriebssysteme und ein eigenständiger Binärinstaller.
- Nach Anlage des öffentlichen Repositorys den vertraulichen Sicherheitsmeldeweg prüfen
  und bei GitHub private Sicherheitsmeldungen aktivieren;
  die Datei `SECURITY.md` allein schaltet den Meldeweg nicht frei.

Neue Messungen müssen Datensatz, Softwareversionen und geeignete Hardwareangaben
nennen; synthetische Rendererprüfungen sind keine Inferenzmessung mit Originalfotos.
Interne Rohprotokolle und persönliche Arbeitsnotizen gehören nicht zur Veröffentlichung.

## Zuletzt behobene Fehler

- Nach Hintergrundarbeit werden Bedienelemente erst nach dem tatsächlichen
  Thread-Ende wieder freigegeben. Ein vorab zugestelltes Ergebnissignal kann
  die Ansichten nicht mehr dauerhaft sperren.
- Verspätete Kachelfehler einer vorherigen Ansicht werden nach einem Wechsel
  ignoriert. Fehler der aktuellen Ansicht bleiben sichtbar.

Nachweis: beide Fehler vor der Korrektur reproduziert, danach beide ursprünglichen
Sonden erfolgreich; 27 gezielte Qt-, Projektwechsel-, Such- und Kacheltests
bestanden. Zusätzliche echte Ansichtswechsel mit isoliertem Katalog und eigenem
Cache ohne Kachelfehler oder dauerhaft gesperrte Ansichtsbuttons geprüft.

## Suche nach ähnlichen Bildern

Kontextaktion in allen Ansichten und der Ergebnisliste. Das Referenzbild wird
aus Treffern, Schwellenberechnung und Atlasfilter ausgeschlossen. Rangfolge,
Abbruch, automatische/manuelle Grenze und begrenzte Trefferliste verwenden
die vorhandene Suchinfrastruktur; Originale und Kartenpositionen bleiben erhalten.

Nachweis: 68 gezielte Such-, Prozess-, Sprach- und Filtertests bestanden.
Echter Qt-Ablauf in DE/EN mit erzeugten Bildern in allen drei Ansichten geprüft,
einschließlich Weitersuchen aus einem Treffer und Filtern aller passenden Bilder.
Textmodell und Bildinferenz waren dabei absichtlich gesperrt. Keine neue
Abhängigkeit oder Modellgewichte erforderlich.

## Optionale Aufnahmezeit und Aufnahmeort für die Kartenanordnung

Zeit- und GPS-Einfluss sind getrennt je Projekt einstellbar und standardmäßig
ausgeschaltet. Zeitspanne und geografischer Radius begrenzen den jeweiligen
Zusatzabstand. Die kanonischen Bildvektoren sowie Text- und Bildsuche bleiben
unverändert. Fehlende EXIF-Werte werden paarweise ausgelassen; Kamerazeiten
werden ohne Zeitzonenumrechnung verglichen. Die Ordneransicht bleibt unabhängig.

EXIF wird im Hintergrund mit Fortschritt, Abbruch und wiederaufnehmbaren
Cache-Batches gelesen. Anwenden berechnet aus gespeicherten Bildmerkmalen eine
neue Referenz; spätere Ergänzungen verwenden deren eingefrorene Parameter und
erhalten die bisherigen Positionen. Handbücher, technische Begründung und
Datenschutzhinweise wurden ergänzt. Projektkatalog und Referenzen können GPS
enthalten und sind keine öffentlichen Repository-Dateien.

Nachweis: elf neue Prüfungen zu EXIF, fehlenden/ungültigen Angaben, Datumsgrenze,
Polen, Gewichtung, beiden Nachbarschaftsindizes, Abbruch/Wiederaufnahme und
inkrementeller Positionsstabilität bestanden. Suchergebnisse und gespeicherte
Bildvektoren bleiben nachweislich unverändert. Gesamtsuite: 227 bestanden,
eine Plattformausnahme. Offline-Paketbau und Paketprüfung erfolgreich.
Echte Qt-Bedienung in Deutsch und Englisch mit erzeugten Bildern geprüft:
neun Einstellungen sichtbar, Metadatengewichte angewendet und beim erneuten
Öffnen wiederhergestellt. Standardwerte verändern zunächst nur die Felder.
Bild- und Textmodellinitialisierung waren für diesen Ablauf ausdrücklich gesperrt.

Offen bleiben die Bewertung der Gruppierungsqualität auf echten Reise- und
Ereignissammlungen sowie der Metadatenlauf mit 100.000 Originalen. Die
Gewichtung ist eine einstellbare Heuristik, keine kalibrierte Ereigniserkennung.

## Unverzerrte Suchvorschauen und kürzere Seitenleiste

Suchtreffer zeichnen vollständige Vorschaubilder mit erhaltenem Seitenverhältnis
in gleich großen Vorschauflächen. Die direkte Skalierung vermeidet die zusätzliche
ganzzahlige Icon-Skalierung bei gebrochenen Anzeigemaßstäben. Hochformate und
Panoramen verändern weder die Textspalte noch die Zeilenhöhe.

Erklärungen zur Aktualisierung, Suchsprache und Karteninterpretation stehen als
Tooltips an den jeweiligen Bedienelementen. Redundante Bereitschaftshinweise
entfallen; fehlende Sucherweiterungen und die Einrichtung bleiben sichtbar.
Der lokale Betrieb bleibt als kurzer Hinweis erhalten.

Nachweis: Seitenverhältnisfehler im tatsächlich gezeichneten Listeneintrag vor
der Korrektur reproduziert, danach sieben Bildformate einschließlich extremer
Panoramen erfolgreich geprüft. 31 gezielte Such-, Projektwechsel- und Sprachtests
bestanden; Vorschauen bei 100, 125 und 150 Prozent Anzeigeskalierung geprüft.
Echte Qt-Oberfläche in Deutsch und Englisch mit ausschließlich erzeugten Bildern
und gesperrtem Modellladen geprüft, einschließlich ansichtsabhängiger Tooltips.
Die Prüfungen belegen die Vorschaugeometrie, keine neue Suchqualitätsmessung.

## Tastaturnavigation und README-Screenshots

In der Trefferliste wechseln ↑/↓ die Auswahl und zeigen das gewählte Bild auf
der aktuellen Karte. Der Fokus bleibt in der Liste; Enter öffnet weiterhin das
Original. Leere Listen lösen keinen Kartenaufruf aus, längere Listen scrollen
mit der Auswahl. Mausaktionen und die Suchbewertung bleiben unverändert.

Beide READMEs zeigen drei bereitgestellte Screenshots: Sammlungsübersicht,
Detailgruppe und Karteneinstellungen. Die zwei Pfadangaben im Einstellungsbild
wurden lokal und undurchsichtig abgedeckt; außerhalb dieser Bereiche sind die
Pixel unverändert. Herkunft, Änderungen und die Abgrenzung der Fotorechte sind
in `docs/images/README.md` dokumentiert. Die Paket-Dokumentliste enthält die
neuen Bilddateien ausdrücklich.

Nachweis: 32 gezielte UI-, Such-, Sprach- und Paket-/Dokumenttests bestanden.
Echte Qt-Tastenereignisse in allen drei Ansichten mit erzeugten Bildern geprüft;
die angeforderten Bildgrenzen stimmen mit den jeweiligen Kataloggrenzen überein.
Modellinitialisierung war gesperrt. PNG-Metadaten und die Unverändertheit der
nicht abgedeckten Screenshotbereiche geprüft.
Offline-Paketbau und Paketprüfung einschließlich der drei neuen Bilddateien
und aller lokalen README-Verweise erfolgreich.

## Dokumentationsabgleich

Deutsches und englisches Handbuch mit der aktuellen Suchbedienung, den
Karteneinstellungen und ihren Vorgaben abgeglichen. Hinweise zu proportionalen
Suchvorschauen und Tooltips ergänzt. Öffentliche Dokumentations-Screenshots sind
in Installation und Datenschutz ausdrücklich von privaten Fotoquellen getrennt.
Gesamt- und gezielte Teststände sind entsprechend den tatsächlich ausgeführten
Läufen gekennzeichnet. Alle lokalen Dokumentverweise und 13 Abschnittsverweise
erfolgreich geprüft; für diese Textänderungen war kein neuer Anwendungstest nötig.

## KI-Hinweis und Sicherheitsmeldungen

Beide READMEs benennen die überwiegende Entwicklung mit generativer KI sowie
begleitende Tests und Funktionsprüfungen, ohne Fehlerfreiheit zuzusichern.
Die verlinkte `SECURITY.md` beschreibt vertrauliche Meldungen auf GitHub und
GitLab, einen datensparsamen Kontaktwunsch bei fehlendem privaten Meldeweg und
die Pflege ohne zugesicherte Reaktionsfristen. Sie enthält keine private E-Mail.
Die tatsächliche Einrichtung des Meldewegs bleibt nach Anlage des Remote-Repos
zu prüfen. Die Sicherheitsdatei wird im Quellarchiv mitgeliefert und durch die
Paketprüfung ausdrücklich verlangt.

Nachweis: zehn gezielte Dokument-/Pakettests bestanden; lokale Dokumentverweise
und 13 Abschnittslinks erfolgreich geprüft. Offline-Paketbau samt neuer
Sicherheitsdatei und Paketprüfung erfolgreich. Keine Anwendung geändert.

## Verständlichere Installation

Beide READMEs führen jetzt über Voraussetzungen und Python-Prüfung zu einer
durchgehenden CPU-Installation, dem ersten Start und dem ersten Projekt.
Die Detailanleitung bietet vor der Paketinstallation eine CPU-/GPU-Auswahl mit
vollständigen Befehlen. Textsuche, HEIC, Paketbau und Kompatibilitätshinweise
stehen in eigenen Abschnitten; typische Einrichtungsfehler haben konkrete
nächste Schritte. Eine Aktivierung der Python-Umgebung ist nicht erforderlich.

Nachweis: alle lokalen Dokumentverweise sowie 26 Abschnittsverweise in den drei
überarbeiteten Dokumenten geprüft. Alle 26 PowerShell-Codeblöcke sind syntaktisch
gültig; Paketversionen, Extras und Startbefehl mit `pyproject.toml` sowie der
Startdatei abgeglichen. `git diff --check` ohne Befund. Nur Dokumentation geändert;
keine erneute Paketinstallation oder Anwendungstests ausgeführt. Die vollständige
Neuinstallation auf einem frischen Windows-System bleibt offen.

## Dokumentierter Datenfluss und Speicherinventar

Die Datenschutzdokumentation beschreibt auf Deutsch und Englisch den Umgang
mit Originalen, Prüfsummen, Vorschaubildern, der SigLIP-2-Vorverarbeitung und
Featurevektoren. Tabellen führen Projektdateien, Katalogtabellen sowie Speicherorte
außerhalb des Projekts auf. Auch Farb- und Kartenkacheln, SQLite-Begleitdateien,
Projekt-Historie, Modellcache, Straßenkarten-Cache, RAM und Zwischenablage sind
erfasst. Beide READMEs verlinken die passende Sprachfassung mit einem Kurzüberblick.

Die Dokumentation nennt ausdrücklich: keine app-eigene Verschlüsselung,
erkennbare Bildinhalte in Vorschauen und Kacheln bis hin zu Originaldetails,
768 `float32`-Werte bzw. 3.072 Byte pro Bildvektor und getrennte EXIF-Daten.
Deaktivieren der Metadatengewichtung oder Ausblenden entfernter Originale
ist keine vollständige Löschung gespeicherter Ableitungen. Betriebssystem,
externe Bildanzeige, Synchronisierung und Backups haben eigene Datenflüsse.
Die englische Datenschutzdatei wird im Quellarchiv ausdrücklich mitgeliefert.

Nachweis: Datenbankschema und schreibende Codepfade abgeglichen; Modellformat
und 224-Pixel-Vorverarbeitung anhand der installierten timm-Konfiguration geprüft,
ohne Gewichte zu laden. Ein erzeugtes Bild mit EXIF-Datum durchlief den echten
Import mit einem ausdrücklich synthetischen 768-dimensionalen Encoder.
Geprüft: unveränderte Originalbytes, begrenzte Arbeitskopie, JPEG-Vorschau ohne
EXIF, 3.072-Byte-BLOB, Datums-/GPS-Tabellen, numerische Referenz, Farb- und
Bildkachelcache sowie Erhalt von Vektor und Vorschau bei `active=0`.
Keine privaten Fotos, keine neue Modellinferenz. Alle lokalen Dateiverweise
und 43 Abschnittsverweise geprüft. Offline-Bau von Quellarchiv und Wheel samt
Paketprüfung erfolgreich; `git diff --check` ohne Befund. Keine Anwendungslogik
geändert. Eine vollständige Betriebssystem-/Abhängigkeiten-Sicherheitsprüfung
oder sichere Löschung externer Kopien wird damit nicht nachgewiesen.

## Screenshots vom Überblick zum Detail

Beide READMEs zeigen zuerst die Gesamtübersicht mit den meisten sichtbaren
Clustern und geöffneten Karteneinstellungen, danach einen näheren Kartenausschnitt
und zuletzt die fotonahe Detailgruppe. Begleittexte und Alternativtexte passen
zur neuen Reihenfolge. Die vorhandenen Bilddateien bleiben unverändert.

Nachweis: alle drei Screenshots visuell verglichen; identische Bildreihenfolge
und vorhandene Bildpfade in beiden READMEs geprüft. `git diff --check` ohne
Befund. Reine Dokumentationsänderung, keine Anwendungstests erforderlich.

## Englisch als Standard und bessere Auffindbarkeit

`README.md` enthält das englische Handbuch; `README.de.md` bewahrt die deutsche
Fassung. Beide beginnen mit einer hervorgehobenen Sprachwahl. `README.en.md`
verweist vom bisherigen englischen Dateinamen auf die Standardseite.
Deutsche Abschnittslinks in der Installationsanleitung wurden umgestellt.
Die Screenshot-Reihenfolge bleibt vom Gesamtüberblick bis zur Detailgruppe erhalten.

Beide Handbücher benennen Zweck, lokale Verarbeitung und Suchfunktionen bereits
im Einstieg und enthalten einen Dokumentationsindex mit Code-Einstiegspunkten.
Die Paketmetadaten enthalten eine englische Beschreibung, passende Suchbegriffe,
Klassifikationen und Projektlinks aus dem konfigurierten Git-Remote. Grundlage:
[GitHub-README-Dokumentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
und [PyPA-Paketmetadaten](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).
Das Quellarchiv liefert alle drei README-Dateien aus; die Paketprüfung verlangt sie.

Nachweis: alle lokalen Dateiverweise und 35 Abschnittsverweise geprüft;
Sprachwechsel, Screenshot-Reihenfolge und Paketkonfiguration abgeglichen.
Offline-Bau von Quellarchiv und Wheel samt Paketprüfung erfolgreich. Die
erzeugten Wheel-Metadaten enthalten das vollständige englische README,
Beschreibung, Suchbegriffe, Klassifikationen und Projektlinks. Alle drei
README-Dateien im Quellarchiv stimmen mit dem Arbeitsstand überein.
`git diff --check` ohne Befund. Keine Anwendungslogik geändert.

Die Änderungen sind lokal; eine Veröffentlichung, Suchmaschinenindexierung
oder Änderung der GitHub-Repositorybeschreibung und Topics wurde nicht ausgeführt.
Eine tatsächliche Verbesserung des Suchrankings wurde nicht gemessen.

## Englische Installation und gleichwertige CPU-/GPU-Auswahl

Die vollständige Installations- und Bauanleitung liegt zusätzlich auf Englisch
in `docs/INSTALLATION.en.md` vor. Beide Sprachfassungen verlinken einander.
Das englische README verweist für Einrichtungshilfe, GPU und Paketbau direkt
auf die englische Anleitung. Beide READMEs bieten nach der gemeinsamen
Umgebungserstellung CPU und NVIDIA-GPU als gleichrangige Varianten mit
vollständigen Installationsbefehlen an. Die neue Anleitung wird im Quellarchiv
mitgeliefert und ist Teil der expliziten Dokumentliste der Paketprüfung.

Nachweis: alle lokalen Dateiverweise und 41 Abschnittsverweise geprüft;
sämtliche PowerShell-Codeblöcke der beiden Installationsanleitungen sind
zwischen Deutsch und Englisch identisch. Alle 42 PowerShell-Codeblöcke in
beiden READMEs und beiden Anleitungen sind syntaktisch gültig. Offline-Bau
von Quellarchiv und Wheel einschließlich Paketprüfung erfolgreich.
`git diff --check` ohne Befund. Keine Anwendung geändert; eine vollständige
Neuinstallation auf einem frischen Windows-System bleibt offen.

## Rekursive Quellen als zentrales README-Feature

Beide READMEs heben die Aufnahme ganzer Ordnerbäume und Laufwerke hervor.
Das erste Projekt wird um das konkrete Beispiel `D:\` ergänzt: Beim Aktualisieren
werden zugängliche, unterstützte Bilder einschließlich aller Unterordner erfasst.
Ein Projektordner auf einem anderen Laufwerk verdeutlicht die notwendige
Trennung von Quelle und Projekt.

Nachweis: Aussagen mit rekursivem Scan und der Prüfung auf getrennte Quell-/
Projektpfade abgeglichen. Beispiele und Markdown-Codeblöcke in beiden Fassungen
geprüft; `git diff --check` ohne Befund. Reine Textänderung ohne neue Links oder
Anwendungslogik; keine erneuten Anwendungstests oder Laufwerksimporte ausgeführt.

## Fehlende Originale, sichtbare Hinweise und Speicherbedarf

Beide Handbücher beschreiben fehlende, umbenannte und verschobene Bilder,
getrennte Quellen und wiederkehrende Dateien. Sie unterscheiden gespeicherte
Vorschauen/Kacheln vom roten Fehlerrahmen bei neu gerendertem Originaldetail,
Statuszeilenfehlern und dem Ausblenden nach erkanntem Entfernen. Fehlende
Originale haben derzeit weder eine durchgängige Markierung noch eine eigene
Liste. Die Datenschutztexte verlinken diese Bedienungsdetails.

Bei der damaligen Codeprüfung fiel der Fehler des Löschabgleichs bei
Laufwerkswurzeln auf (inzwischen behoben, siehe „Korrigierter Löschabgleich
für Laufwerkswurzeln“ unten). Eine Windows-Pfadpräfixprobe bestätigt den doppelten
Trenner und den ausbleibenden Treffer für einen darunterliegenden Dateipfad.
Die Dokumentation nannte damals die Einschränkung; in diesem Dokumentationsschritt
wurde keine Anwendungslogik geändert.

Beide Datenschutztexte erläutern zusätzlich den Speicherbedarf: JPEG-Vorschauen
mit maximal 256 Pixeln Kantenlänge und Qualität 85, 3.072 Byte pro Bildvektor,
ein projektweites Bildkachelbudget von 256 MiB mit periodischer Bereinigung und
zusätzliche Datenbanken/Referenzen. Größenverhältnisse sind ausdrücklich
Rechenbeispiele mit angenommenen Vorschaugrößen, keine Sammlungsmessungen.

Nachweis: vier gezielte Importtests zu Änderungen/Löschen, Scanabbruch,
fehlendem Quellordner und Wiederkehr bestanden. Zusätzlicher Ablauf mit einem
erzeugten Bild und synthetischem Encoder bestätigt erhaltene Cachekachel,
roten Rahmen bei frischem Originalzugriff, nutzbare Vorschau, neue Identität beim
Umbenennen und Erhalt alter Merkmale/Vorschau nach Inaktivierung. Speicherrechnung
geprüft. Kein Import eines echten Laufwerks und keine neue KI-Inferenz ausgeführt.
Alle lokalen Dateiverweise und 51 Abschnittsverweise geprüft;
`git diff --check` ohne Befund. Keine neuen Paketdateien für diesen Schritt.

## Korrigierter Löschabgleich für Laufwerkswurzeln

Der Quellenpräfix erhält nur dann einen abschließenden Pfadtrenner, wenn er
noch keinen besitzt. Dadurch bleiben `D:\`, UNC-Freigabewurzeln und `/`
unverändert, während normale Quellordner weiterhin eine eindeutige
Verzeichnisgrenze erhalten. Fehlende Dateien werden nach einem vollständigen
Scan wieder korrekt inaktiv gesetzt; gleichnamige Nachbarordner und andere
Quellen bleiben unberührt. Abbruch- und Erreichbarkeitsschutz bleiben erhalten.
Die inzwischen überholten Einschränkungen wurden aus beiden Handbüchern und
Datenschutzfassungen entfernt; der Fehler steht nicht mehr unter „Noch offen“.

Nachweis: neuer Regressionstest am echten Scan-/SQLite-Abgleich mit virtuellen
Dateisystemwurzeln. Vor der Korrektur drei Wurzelvarianten fehlgeschlagen und
zwei normale Ordner bestanden; danach alle fünf Varianten bestanden. Geprüft
werden fehlende Dateien einschließlich Unicode-Unterpfaden, erhaltene aktuelle
Einträge und Abgrenzung anderer Quellen/Nachbarordner. Gesamte betroffene
Import-Testdatei: 30 bestanden, ein Test übersprungen. Enthalten sind Abbruch,
getrennte Quellen, Wiederaufnahme, Originalschutz und Positionsstabilität.
Keine privaten Laufwerke oder UNC-Freigaben gescannt; kein vollständiger
Laufwerksimport, keine neue GPU-/Windows-UI-Abnahme erforderlich oder behauptet.

## Öffentliche Repository-Metadaten und Agenten-Index

Die GitHub-About-Beschreibung benennt jetzt Windows, lokale KI-Bildorganisation,
Ähnlichkeitskarten, optionale semantische Textsuche und Deep Zoom. 14 passende
Topics sind veröffentlicht und per API zurückgelesen: photo-organizer,
image-viewer, photo-management, image-search, semantic-search, image-similarity,
local-ai, offline-first, siglip, umap, deep-zoom, windows, python und pyside6.

`llms.txt` ergänzt einen kompakten englischen Projektüberblick mit 14 direkten
Verweisen auf öffentliche Handbücher, Status, Lizenz-/Sicherheitsinformationen
und Code-Einstiege. Beide READMEs verlinken den Index. Das Quellarchiv liefert
ihn mit; die Paketprüfung verlangt seine Anwesenheit. Bestehende Fakten und
Grenzen werden kurz benannt, Details bleiben in den jeweiligen Fachdateien.

Der Index ist eine zusätzliche Lesehilfe nach dem
[llms.txt-Vorschlag](https://llmstxt.org/), keine garantierte automatische
Agentenregistrierung. Für Google gelten weiterhin die normalen Anforderungen
an zugängliche, hilfreiche Inhalte; spezielle KI-Dateien sind dort keine
Voraussetzung ([Google-Dokumentation](https://developers.google.com/search/docs/appearance/ai-features)).
Es wurden weder eine Projektwebsite noch ein Release oder eine belegte
Indexierungs-/Rankingverbesserung behauptet.

Nachweis: Beschreibung und Topics am öffentlichen GitHub-Repository erfolgreich
aktualisiert und auf exakte Übereinstimmung geprüft. Alle lokalen Dateilinks,
51 Abschnittsverweise und alle 14 Ziele des Agenten-Index geprüft. Offline-Bau
von Quellarchiv und Wheel samt Paketprüfung erfolgreich; Indexinhalt im
Quellarchiv mit der Arbeitsdatei abgeglichen. Keine Anwendungslogik geändert.
