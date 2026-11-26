# Lokaler Betrieb

Die Anwendung hat keinen Bilder-Upload, kein Cloud-Inferenz-API und keine Analyse-Telemetrie. Bildinhalte, Pfade, Merkmalsvektoren und Ähnlichkeitskarten bleiben lokal. Eine ausdrücklich per Ortsklick aufgerufene Straßenkarte benötigt Internet; ihr Anbieter erhält IP-Adresse und angeforderte Kartenausschnitte.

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

## Speicherung

Die öffentlichen README-Screenshots wurden gesondert für die Dokumentation
bereitgestellt. Sie zeigen auch echte Fotos; lokale Pfadangaben im
Einstellungsbild wurden undurchsichtig abgedeckt. Diese ausgewählten Bilddateien
sind Bestandteil der Dokumentation und des Quellarchivs. Die Anwendung erstellt
oder veröffentlicht solche Screenshots nicht automatisch.
[Herkunft und Bearbeitung](images/README.md).

Die gewählte Programmsprache wird benutzerbezogen unter
`%LOCALAPPDATA%/Bilderatlas/settings.json` gespeichert. Die Datei enthält die
Spracheinstellung und gehört nicht zum Bildkatalog. Die Übersetzungen sind
lokale Anwendungsdateien; es gibt keinen Online-Übersetzungsdienst.

Das gewählte Projekt enthält `atlas.sqlite`, `thumbs/`, `reference-*.npz`, `tiles/` und eine lokale Importsperre. SQLite enthält vollständige Dateipfade und Merkmalsvektoren; die Dateien sind bewusst lokale Projektartefakte und werden von der Anwendung nicht hochgeladen. Originale werden ausschließlich gelesen. Der Browser verwendet ein eigenes flüchtiges Qt-Profil.

Bei aktivierter Zeit-/Ortsgewichtung werden EXIF-Aufnahmezeiten und GPS-Koordinaten
zusätzlich im Projektkatalog zwischengespeichert. Numerische Projektionsreferenzen
können diese Angaben ebenfalls enthalten. Auch nach dem Ausschalten der Gewichtung
bleiben bereits gespeicherte Angaben im Projekt. Projektordner enthalten private
Daten und gehören nicht in ein öffentliches Repository. Die Auswertung verwendet
keinen Kartendienst, keine Ortsnamensuche und keinen Netzwerkzugriff; Text- und
Bildsuche verwenden weiterhin ausschließlich die ursprünglichen Bildmerkmale.

Die öffentlichen KI-Gewichte liegen getrennt und projektübergreifend unter `%LOCALAPPDATA%\Bilderatlas\models`, optional am mit `BILDERATLAS_MODEL_CACHE` festgelegten lokalen Pfad. Dieser Modellcache enthält keine Fotos oder Foto-Embeddings. Bereits vorhandene Gewichte älterer Projekte unter `models/` werden einmalig lokal kopiert und bleiben im alten Projekt erhalten. Projektwechsel und spätere App-Starts benötigen keinen erneuten Download derselben Revision. Nur die Initialisierung in RAM/GPU ist nach einem App-Neustart erneut nötig.

## Geprüft

- Offline-Pipeline mit gesperrtem Python-Socket-Connect im Test.
- Browser-URL-Filter akzeptiert den eigenen Loopback-Pfad und verwirft fremde Hosts, Dateizugriffe und andere Sitzungspfade.
- Echte SigLIP-2-Inferenz nach der Bereitstellung mit `local_files_only=True`, einschließlich CPU-/GPU-Vergleich, ohne Internetfreigabe ausgeführt.

Lizenzhinweise zur GPU-Unterstützung stehen in `THIRD_PARTY.md`. Der eigene Anwendungscode steht unter der [MIT-Lizenz](../LICENSE), Copyright (c) 2026 Thomas Naiser. Die [Hinweise zu Fremdsoftware](../NOTICE.md) grenzen davon abweichende Lizenzbedingungen ausdrücklich ab.
