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

203 automatisierte Tests bestanden, eine Plattformausnahme. Paketbau,
Dokumentverweise und installiertes Wheel geprüft. Die Umstellung alter
Farbmerkmale auf das unterstützte KI-Modell ist regressionsgeprüft.
Die Screenshot-Beispiele bestehen ausschließlich aus erzeugten Bildern.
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
