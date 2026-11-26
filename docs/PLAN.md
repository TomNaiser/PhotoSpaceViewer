# Entwicklungsstand und nächste Abnahmen

Stand: 26.11.2026. Produktumfang und Bedienung stehen in [README.md](../README.md).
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
