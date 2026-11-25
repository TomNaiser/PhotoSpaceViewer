# PhotoSpaceViewer

Copyright (c) 2026 Thomas Naiser. Der eigene PhotoSpaceViewer-Code steht unter der
MIT-Lizenz in `LICENSE`.

Die MIT-Lizenz gilt nicht als Neulizenzierung von Fremdsoftware, Modellgewichten,
Kartendaten oder dem Referenzmaterial unter `References/`. Deren eigene Rechte
und Bedingungen bleiben bestehen. Insbesondere:

- OpenSeadragon: BSD-3-Clause; beim Paketbau bezogen und im Wheel enthalten.
- Leaflet: BSD-2-Clause; beim Paketbau bezogen und im Wheel enthalten.
- Qt WebChannel JavaScript: aus dem separat installierten Qt-Paket geladen,
  verwendete Lizenzoption LGPL-3.0-only; keine eigene Quellkopie im Paket.
- Qt/PySide6: verwendete LGPL-Optionen mit zusätzlichen Fremdkomponenten.
- Ein HEIC-Decoder wird nicht mitgeliefert, gebaut oder heruntergeladen.
  Vom Nutzer separat installierte Erweiterungen behalten ihre eigenen Lizenzen.
- SigLIP-2-Modellgewichte: eigene Apache-2.0-Bedingungen.
- Optionale Textsuche: Transformers und Tokenizers unter Apache-2.0; weitere Paketbedingungen bleiben eigenständig. Keine Gewichte oder Bibliotheksbinärdateien im PhotoSpaceViewer-Paket; `docs/TEXT_SEARCH.md` und `docs/TEXT_DEPENDENCY_LICENSES.json`.
- OpenStreetMap-Daten: ODbL und gesonderte Bedingungen des Kartendienstes.
- NVIDIA-Laufzeiten: eigene Bedingungen; keine MIT-Neulizenzierung.

Originalhinweise in `atlas/web/vendor/` und den jeweiligen
installierten Paketen beibehalten. Weitere Nachweise und Grenzen stehen in
`docs/THIRD_PARTY.md` und `docs/LICENSE_REVIEW.md`.
