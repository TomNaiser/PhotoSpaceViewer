# Fremdbibliotheken: Bezug beim Paketbau

**Bezugsverfahren ab 22.11.2026:** Im aktuellen Quellstand liegen keine kopierten
JavaScript-/CSS-Programmdateien von OpenSeadragon, Leaflet oder Qt WebChannel.
`build-support/web-dependencies.json` legt Anbieteradressen, Versionen und
SHA-256-Prüfsummen fest. Der pip-/PEP-517-Bau bezieht OpenSeadragon und Leaflet
aus der npm-Registry und übernimmt nur benötigte Dateien samt Original-Lizenzen
ins Wheel. Ein Herkunfts-/Prüfsummenbeleg liegt dort als `THIRD_PARTY_BUILD.json`
bei. Qt WebChannel kommt aus dem separat installierten Qt-Paket.
[Installation und Bau](INSTALLATION.md).

**Aktuelle Entscheidung vom 22.11.2026:** Der eigene Anwendungscode steht unter MIT, Copyright (c) 2026 Thomas Naiser. Ein HEIC-Decoder wird nicht mitgeliefert, gebaut, angeboten oder heruntergeladen. Er ist keine Pflichtabhängigkeit. Der Nutzer beschafft und installiert eine kompatible Erweiterung bei Bedarf direkt beim Drittanbieter. Der zuvor erstellte lokale Decoder-Build und seine Quellen gehören nicht mehr zum öffentlichen Projekt-/Paketumfang. [Lizenzprüfung und offene Installer-Pflichten](LICENSE_REVIEW.md).

## Optionale HEIC-Erweiterung

`atlas/heic.py` erkennt bereits vom Nutzer installierte `pillow_heif`- oder
kompatible `pi_heif`-Erweiterungen. Der Hilfeeintrag öffnet ausschließlich die
[Anbieterseite von pillow-heif](https://pypi.org/project/pillow-heif/) im Browser.
Es gibt keinen eingebauten Paketdownload, Paketinstaller oder eigenen Mirror.

Lizenzbedingungen des separat gewählten Pakets einschließlich seiner nativen
Bibliotheken bleiben eigenständig. Insbesondere erklärt der Hersteller seine
Standard-Wheels wegen enthaltener Codecs als GPL; das reine BSD-Metadatenfeld
genügt nicht zur Bewertung. Optionale Installation ist kein pauschaler Nachweis
der Lizenzkompatibilität jeder Kombination oder späteren Weitergabe.
[Originalhinweise des Anbieters](https://github.com/bigcat88/pillow_heif/blob/v1.8.1/LICENSES_bundled.txt).

## Browserbibliotheken im fertigen Paket

- `atlas/web/vendor/openseadragon.min.js`: OpenSeadragon **6.1.1**, unveränderte Distributionsdatei aus dem npm-Paket `openseadragon@6.1.1`, beim Paketbau direkt aus `registry.npmjs.org` bezogen. BSD-3-Clause; vollständiger Text in `OPEN_SEADRAGON_LICENSE.txt`. [Originalprojekt](https://github.com/openseadragon/openseadragon), [Paket](https://www.npmjs.com/package/openseadragon/v/6.1.1).
- Die lokale HTTP-Route `vendor/qwebchannel.js` liest `:/qtwebchannel/qwebchannel.js` aus dem separat installierten PySide6/Qt-Paket; geprüft mit **6.12.0**. Es liegt keine eigene Programmkopie im Quellstand oder Wheel. Verwendete Lizenzoption LGPL-3.0-only; Texte in `LGPL-3.0-only.txt` und `GPL-3.0-only.txt`. [Originalquellen](https://code.qt.io/cgit/qt/qtwebchannel.git/tree/src/webchannel/qwebchannel.js?h=6.12.0).
- SigLIP-2-Bildgewichte werden separat durch `setup-model` bzw. die Schaltfläche einmalig für alle Projekte bereitgestellt. Apache-2.0 laut [timm-Modellkarte](https://huggingface.co/timm/vit_base_patch16_siglip_224.v2_webli); Modellkennung und Revision stehen in `atlas/model_store.py` und im Projektkatalog.
- `atlas/web/vendor/leaflet.js` und `leaflet.css`: **Leaflet 1.9.4**, unveränderte Dateien aus dem npm-Paket `leaflet@1.9.4` beim Paketbau direkt aus `registry.npmjs.org` bezogen. BSD-2-Clause, vollständiger Text in `LEAFLET_LICENSE.txt`; diese Hinweise bei Veröffentlichung und Paketweitergabe beibehalten. [Original-Lizenz](https://github.com/Leaflet/Leaflet/blob/v1.9.4/LICENSE). SHA-256: JS `db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a`, CSS `a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6`.
- Optionale Straßenkarte: OpenStreetMap-Standardkacheln. Sichtbarer, verlinkter Hinweis **© OpenStreetMap-Mitwirkende** bleibt auf der Karte erhalten. Kartendaten stehen unter ODbL; Nutzung des Kacheldienstes unterliegt zusätzlich dessen Nutzungsregeln. Es werden nur aktuell angeforderte Ausschnitte geladen, keine Gebiete vorab heruntergeladen oder Kartenpakete mitgeliefert. App-Kennung, Quellenverweis und lokaler HTTP-Zwischenspeicher sind implementiert. [Quellen-/Lizenzhinweise](https://www.openstreetmap.org/copyright), [Kachelnutzungsregeln](https://operations.osmfoundation.org/policies/tiles/), geprüft am 22.11.2026.

Python- und Qt-Bibliotheken werden durch den Paketmanager installiert und hier nicht als Binärinstaller gebündelt. Getestete Versionen stehen in `requirements-lock-cu130.txt`.

## Optionale Textsuche

Das pip-Extra `text` ergänzt Transformers **5.24.0** und Tokenizers **0.23.3**
(je Apache-2.0). OpenCLIP wird nicht verwendet. Die separat und ausdrücklich
bereitgestellten Textgewichte und Tokenizerdateien stammen aus
[`google/siglip2-base-patch16-224`, Revision 75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2](https://huggingface.co/google/siglip2-base-patch16-224/tree/75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2),
Apache-2.0 laut Anbieter. Zur Laufzeit nur den Textturm laden; keine Gemma-
Sprachmodellgewichte und kein Übersetzungsdienst. Der Apache-Lizenztext ist unter
`atlas/web/vendor/TEXT_SEARCH_LICENSE.txt` und im Über-Dialog zugänglich.
Weitere Pakete behalten ihre eigenen Bedingungen. Konkreter Bestand und
SBOM-Nachweise: `TEXT_DEPENDENCY_LICENSES.json`; Details: `TEXT_SEARCH.md`,
`LICENSE_REVIEW.md`. Diese Erweiterung ändert die MIT-Lizenz des eigenen Codes
nicht. Modellgewichte und Python-Binärpakete werden nicht im Wheel mitgeliefert.

## Open Source / Open Weights und CUDA

Der gewählte Bildencoder ist Open Weights unter Apache-2.0. Die Kernbibliotheken sind Open Source (u. a. OpenSeadragon BSD-3-Clause, Qt/PySide6 mit Open-Source-Lizenzoption, UMAP BSD). Die Anwendung greift auf keine proprietäre KI-API zu.

Der NVIDIA-Treiber und der vollständige CUDA-Runtime-Unterbau sind nicht vollständig Open Source und unterliegen NVIDIAs Bedingungen.  Eine CPU-Installation funktioniert ohne CUDA. [NVIDIA-Lizenz](https://docs.nvidia.com/cuda/eula/index.html), [Qt-Lizenzen](https://doc.qt.io/qtforpython-6/licenses.html).

Der eigene Anwendungscode steht unter der [MIT-Lizenz](../LICENSE). [NOTICE.md](../NOTICE.md) grenzt ihn ausdrücklich von Fremdsoftware ab. Die Lizenzkennung des Anwendungspakets nennt zusätzlich BSD für seine beim Bau übernommenen Browserdateien; sie behauptet keine MIT-Neulizenzierung dieser Dateien. Für Referenzmaterial wird keine neue Lizenz behauptet. DINOv3 wurde recherchiert, ist aber wegen abweichender Lizenz und zusätzlichem Vergleichsbedarf nicht Teil des aktuell eingesetzten Modells.

Die hinzugefügte Kartenbibliothek kann unter Beibehaltung der BSD-Hinweise im GitHub-Repository und im Anwendungspaket weitergegeben werden. Eine eigene Anwendungslizenz wird dadurch nicht festgelegt. Kartenkacheln liegen im lokalen Nutzer-Zwischenspeicher und gehören nicht ins Repository. Der öffentliche Kartendienst ist eine optionale, nicht garantierte Onlinequelle; seine Bedingungen vor einer späteren Veröffentlichung erneut prüfen. Die Bilderkarte und übrigen Funktionen hängen nicht von seiner Verfügbarkeit ab.
