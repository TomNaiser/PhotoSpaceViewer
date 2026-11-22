# Lokaler Betrieb

Die Anwendung hat keinen Bilder-Upload, kein Cloud-Inferenz-API und keine Analyse-Telemetrie. Bildinhalte, Pfade, Merkmalsvektoren und Ähnlichkeitskarten bleiben lokal. Eine ausdrücklich per Ortsklick aufgerufene Straßenkarte benötigt Internet; ihr Anbieter erhält IP-Adresse und angeforderte Kartenausschnitte. Die Entwicklung und alle bisherigen Prüfungen verwenden ausschließlich erzeugte Bilder bzw. Vektoren; persönliche Fotoordner wurden nicht durchsucht.

## Netzwerkgrenzen

- `atlas/server.py` bindet ausschließlich an `127.0.0.1`, mit zufälligem Port und zufälligem Sitzungstoken. Das ist Kommunikation zwischen dem eingebetteten Viewer und dem lokalen Python-Prozess. Der Dienst stellt ausschließlich lesende GET-Endpunkte bereit.
- `atlas/desktop.py` blockiert Browser-Ressourcen außerhalb dieses exakten lokalen URL-Präfixes mit einem `QWebEngineUrlRequestInterceptor`. Ein zusätzliches Content-Security-Policy-Header beschränkt Skripte und Verbindungen. OpenSeadragon und Leaflet werden nur beim Paketbau mit festen Versionen und Prüfsummen aus der npm-Registry bezogen und sind danach lokale Paketdateien. Qt WebChannel kommt aus dem separat installierten Qt-Paket. Kein CDN ist im laufenden Viewer nötig; der Paketbau verwendet keine Fotos oder Projektpfade.
- `atlas/embedding.py` lädt das KI-Modell normalerweise mit `local_files_only=True`. Die Modellbereitstellung hat eine ausdrückliche eigene Aktion (`setup-model` bzw. Schaltfläche). Sie lädt eine festgelegte öffentliche Gewichtsdatei von Hugging Face herunter; keine Bilder oder Bildpfade werden dabei übertragen. Hugging-Face-Telemetrie wird vor dem Bibliotheksimport deaktiviert.
- Die erstmalige Python-Paketinstallation benötigt die Paketquellen. Danach laufen Import, Bildinferenz und Kartenansicht ohne Internetzugriff. GPU-Berechnungen erfolgen lokal.

### Optionale Ortskarte

„Karte (Internet)“ steht nur bei auswertbaren GPS-Koordinaten zur Verfügung. Sie öffnet ein getrenntes Fenster mit beim Paketbau vorbereitetem, lokal verfügbarem Leaflet. Dessen Browser darf ebenfalls nur mit seinem eigenen Loopback-Dienst kommunizieren. Ein begrenzter nativer Kachelabruf lädt ausschließlich die angeforderten HTTPS-Kacheln des konfigurierten Anbieters; Weiterleitungen werden abgewiesen. Kein Foto, Dateiname oder Bildpfad ist in dieser Schnittstelle vorhanden. Der Quellenverweis überträgt nur die lokale Serverherkunft, keinen Sitzungstoken und keine privaten URL-Pfade. Es findet keine Ortsnamensuche statt.

Der Kacheldienst sieht die IP-Adresse und die durch Kacheladressen bestimmten geografischen Ausschnitte. Die Anzeige kennzeichnet den Internetzugriff vor dem Klick und erklärt ihn im Fenster. Ohne Verbindung bleibt die Bildersammlung vollständig nutzbar; nur die Ortskarte kann fehlen. Die bisherige Netzwerksperre der Bilderkarte wird nicht erweitert. Es werden keine Cookies gespeichert oder an Kartenanbieter gesendet.

Angeforderte Kacheln werden unter `%LOCALAPPDATA%\Bilderatlas\map-cache\tiles.sqlite` lokal zwischengespeichert, mit 256 MiB Nutzdatenbudget. HTTP-Laufzeiten, `no-store`, ETag und Änderungsdatum werden berücksichtigt; bei fehlender verwertbarer Laufzeit gilt die vom Standardanbieter geforderte Sieben-Tage-Vorgabe. Es gibt keine Vorab- oder Massenladefunktion. Dieser Cache kann Rückschlüsse auf betrachtete Orte erlauben und gehört nicht ins GitHub-Repository.

## Speicherung

Die gewählte Programmsprache wird benutzerbezogen unter
`%LOCALAPPDATA%/Bilderatlas/settings.json` gespeichert. Die Datei enthält die
Spracheinstellung und gehört nicht zum Bildkatalog. Die Übersetzungen sind
lokale Anwendungsdateien; es gibt keinen Online-Übersetzungsdienst.

Das gewählte Projekt enthält `atlas.sqlite`, `thumbs/`, `reference-*.npz`, `tiles/` und eine lokale Importsperre. SQLite enthält vollständige Dateipfade und Merkmalsvektoren; die Dateien sind bewusst lokale Projektartefakte und werden von der Anwendung nicht hochgeladen. Originale werden ausschließlich gelesen. Der Browser verwendet ein eigenes flüchtiges Qt-Profil.

Die öffentlichen KI-Gewichte liegen getrennt und projektübergreifend unter `%LOCALAPPDATA%\Bilderatlas\models`, optional am mit `BILDERATLAS_MODEL_CACHE` festgelegten lokalen Pfad. Dieser Modellcache enthält keine Fotos oder Foto-Embeddings. Bereits vorhandene Gewichte älterer Projekte unter `models/` werden einmalig lokal kopiert und bleiben im alten Projekt erhalten. Projektwechsel und spätere App-Starts benötigen keinen erneuten Download derselben Revision. Nur die Initialisierung in RAM/GPU ist nach einem App-Neustart erneut nötig.

## Geprüft

- Offline-Pipeline mit gesperrtem Python-Socket-Connect im Test.
- Browser-URL-Filter akzeptiert den eigenen Loopback-Pfad und verwirft fremde Hosts, Dateizugriffe und andere Sitzungspfade.
- Echte SigLIP-2-Inferenz nach der Bereitstellung mit `local_files_only=True`, einschließlich CPU-/GPU-Vergleich, ohne Internetfreigabe ausgeführt.

Lizenzstand und die erlaubte CUDA-Ausnahme stehen in `THIRD_PARTY.md`. Der eigene Anwendungscode steht unter der [MIT-Lizenz](../LICENSE), Copyright (c) 2026 Thomas Naiser. Die [Hinweise zu Fremdsoftware](../NOTICE.md) grenzen davon abweichende Lizenzbedingungen ausdrücklich ab.
