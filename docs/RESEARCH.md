# Architektur und technische Quellen

## Verarbeitung

Die Anwendung liest Originale und speichert Katalog, Vorschaubilder, Merkmale
und Layouts in einem getrennten Projekt. SQLite-Raumindizes und bedarfsabhängige
Kacheln begrenzen Arbeit und Speicher der Darstellung. Die Qt-Oberfläche
verwendet einen auf den eigenen Loopback-Dienst begrenzten Browser.

## Bild- und Textmerkmale

SigLIP 2 liefert normalisierte Bildmerkmale für die Ähnlichkeitssuche.
Das Bildmodell ist `timm/vit_base_patch16_siglip_224.v2_webli`, Revision
`4c3661e5ac879a276ddc5ddc6d3f0ecc78fd5d82`. Der optionale Textturm verwendet
`google/siglip2-base-patch16-224`, Revision
`75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2`. Text- und Bildvektoren werden
über Kosinusähnlichkeit verglichen. Scores sind keine Trefferwahrscheinlichkeiten.

Quellen: [SigLIP-2-Paper](https://arxiv.org/abs/2502.14786),
[Bildmodell](https://huggingface.co/timm/vit_base_patch16_siglip_224.v2_webli),
[Textmodell](https://huggingface.co/google/siglip2-base-patch16-224),
[timm](https://github.com/huggingface/pytorch-image-models),
[Transformers](https://github.com/huggingface/transformers).

## Projektion und Layouts

PCA und eine begrenzte Landmark-UMAP-Karte bilden den Referenzraum.
Weitere Bilder werden über Nachbarn eingeordnet. Vorhandene Plätze bleiben
beim Ergänzen stabil; vollständiges Neuanordnen ist eine ausdrückliche Aktion.
Die freie Karte verwendet ungerundete Ziele und Kollisionsprüfung. Bildraster,
freie Karte und Ordner-Treemap speichern getrennte Layouts desselben Katalogs.
Weit entfernte Clusterabstände sind keine verlässliche inhaltliche Skala.

Quellen: [UMAP](https://umap-learn.readthedocs.io/en/latest/),
[SQLite R*Tree](https://www.sqlite.org/rtree.html),
[OpenSeadragon](https://openseadragon.github.io/).

## Modelle, Geräte und Netzwerk

PyTorch verwendet optional CUDA; ein CPU-Pfad bleibt verfügbar. Modellrevisionen
werden lokal projektübergreifend gespeichert. Nur ausdrücklich ausgelöste
Bereitstellung darf neue Gewichte beziehen. Der Textencoder läuft in einem
separaten lokalen Prozess, damit optionale ML-Imports vom Qt-Prozess getrennt bleiben.
Bildinhalte und Suchtexte werden nicht an einen Inferenzdienst gesendet.

Quellen: [PyTorch-Installation](https://pytorch.org/get-started/locally/),
[Hugging Face Hub](https://huggingface.co/docs/huggingface_hub/),
[Qt for Python](https://doc.qt.io/qtforpython-6/).

## Optionale geografische Karte

Leaflet zeigt GPS-Koordinaten. Ein eigener begrenzter HTTPS-Kachelabruf verwendet
nur den ausgewählten Anbieter und beachtet Cachevorgaben. Ohne Internet bleibt
die lokale Bildkarte verfügbar. Der Anbieter erhält IP-Adresse und Ausschnitt.

Quellen: [Leaflet](https://leafletjs.com/),
[OSM-Lizenz](https://www.openstreetmap.org/copyright),
[Kachelnutzungsregeln](https://operations.osmfoundation.org/policies/tiles/).
Lizenzumfang und Nachweise: [THIRD_PARTY.md](THIRD_PARTY.md).
