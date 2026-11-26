# Fremdsoftware und Modellgewichte

Der eigene Anwendungscode steht unter [MIT](../LICENSE), © 2026 Thomas Naiser.
Fremdsoftware und Modellgewichte behalten ihre ursprünglichen Urheberhinweise
und Lizenzbedingungen. [NOTICE.md](../NOTICE.md) grenzt die Bestandteile ab.

## Im Anwendungspaket

| Bestandteil | Herkunft und Lizenz |
|---|---|
| OpenSeadragon 6.1.1 | BSD-3-Clause, beim Bau aus festgelegtem npm-Archiv bezogen |
| Leaflet 1.9.4 | BSD-2-Clause, beim Bau aus festgelegtem npm-Archiv bezogen |
| Eigener Python-/Webcode, Übersetzungen und erzeugtes Beispielmaterial | MIT |

Anbieteradressen und SHA-256-Prüfsummen stehen in
[web-dependencies.json](../build-support/web-dependencies.json). Der Bau kopiert
benötigte Dateien samt Originallizenzen und erzeugt einen Prüfsummenbeleg.
Im Quellarchiv liegen Bauregeln und Lizenztexte, keine Kopien dieser Programme.

Originallizenzen: [OpenSeadragon](https://github.com/openseadragon/openseadragon/blob/v6.1.1/LICENSE.txt),
[Leaflet](https://github.com/Leaflet/Leaflet/blob/v1.9.4/LICENSE).
Lokale Texte stehen in `atlas/web/vendor/`; Urheberhinweise bleiben erhalten.

## Separat installierte Bibliotheken

Python-Abhängigkeiten werden von pip bezogen. Das Wheel bündelt keine Qt-,
CUDA-, PyTorch- oder HEIC-Binärdateien. Qt WebChannel kommt zur Laufzeit aus dem
separat installierten Qt-Paket statt aus einer kopierten JavaScript-Datei.

- Qt/PySide6 und Qt WebChannel: jeweilige Open-Source-Lizenzoptionen und weitere
  Fremdkomponenten. [Qt-Lizenzhinweise](https://doc.qt.io/qtforpython-6/licenses.html),
  [LGPL-Pflichten](https://www.qt.io/development/open-source-lgpl-obligations).
- PyTorch/torchvision: BSD-Hauptlizenz und zusätzliche Komponentenhinweise.
  NVIDIA-Treiber und CUDA-Laufzeiten haben eigene Bedingungen.
  [PyTorch-Lizenz](https://github.com/pytorch/pytorch/blob/main/LICENSE),
  [NVIDIA-Bedingungen](https://docs.nvidia.com/cuda/eula/index.html).
- Transformers 5.24.0 und Tokenizers 0.23.3: Apache-2.0.
  [Transformers-Lizenz](https://github.com/huggingface/transformers/blob/v5.24.0/LICENSE),
  [Tokenizers-Lizenz](https://github.com/huggingface/tokenizers/blob/v0.23.3/LICENSE).
- Weitere Pakete behalten ihre jeweiligen Bedingungen. Die Inventare enthalten
  Versionsangaben, Lizenznachweise und Prüfsummen; sie sind keine vollständige
  Quelltextprüfung aller nativen Unterbestandteile.

Inventare: [Standard](DEPENDENCY_LICENSES.json),
[mit optionaler Textsuche](TEXT_DEPENDENCY_LICENSES.json).

## Separat bereitgestellte Gewichte

Bildmodell: [timm/vit_base_patch16_siglip_224.v2_webli](https://huggingface.co/timm/vit_base_patch16_siglip_224.v2_webli),
Revision `4c3661e5ac879a276ddc5ddc6d3f0ecc78fd5d82`.
Textmodell: [google/siglip2-base-patch16-224](https://huggingface.co/google/siglip2-base-patch16-224),
Revision `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2`.
Beide Anbieter nennen Apache-2.0. Die Anwendung lädt Gewichte nur nach einer
expliziten Bereitstellungsaktion; sie sind kein Teil des Git- oder Wheel-Inhalts.
Bei späterer Gewichtsweitergabe gelten die zugehörigen Lizenz-/Hinweispflichten.

## Optionale HEIC-Erweiterung und Ortskarte

Ein HEIC-Decoder wird nicht mitgeliefert, gebaut oder heruntergeladen.
Eine freiwillig direkt vom Drittanbieter installierte Erweiterung behält ihre
Bedingungen einschließlich nativer Codecs. Eine separate Installation ist keine
pauschale Zusicherung der Lizenz- oder Patentfreiheit jeder Kombination.
[Anbieter von pillow-heif](https://github.com/bigcat88/pillow_heif).

Die Ortskarte verwendet optional OpenStreetMap-Kacheln. Sichtbare Attribution,
[ODbL-Hinweise](https://www.openstreetmap.org/copyright) und
[Dienstregeln](https://operations.osmfoundation.org/policies/tiles/) gelten weiter.
Kachelcache und private Projekte gehören nicht ins öffentliche Repository.

## Grenzen einer Binärweitergabe

Ein späterer eigenständiger Windows-Installer muss separat anhand seiner
konkreten Dateien geprüft werden. Originallizenzen, erforderliche Hinweise,
gegebenenfalls passender Quelltext und Austauschmöglichkeiten von Bibliotheken
werden nicht durch die MIT-Lizenz des eigenen Codes ersetzt. Ein allgemeiner
Herstellerlink ist kein universeller Erfüllungsnachweis.
