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

### Optionale Aufnahmezeit und GPS im Kartenabstand

Eigene Entwurfsentscheidung: Die ursprünglichen Bildvektoren bleiben unverändert.
Nur bei aktivierter Gewichtung erhalten die auf höchstens 48 PCA-Dimensionen
reduzierten Bildmerkmale fünf Zusatzfelder: Zeitgültigkeit, relative Tage,
GPS-Gültigkeit, Breite und Länge in Radiant. Die beiden Gewichte sind standardmäßig
null. Damit bleibt der bisherige euklidische Projektionspfad erhalten.

Der Zusatzabstand verwendet `t = min(|Zeitdifferenz| / Zeitspanne, 1)` und
`g = min(Haversine-km / Ortsradius, 1)`. Mit `v = ||PCA(a)-PCA(b)|| / 2`
berechnen wir `sqrt((v² + wt*t² + wg*g²) / (1 + wt + wg))`.
Prozentwerte werden durch 100 geteilt; sie sind relative Gewichte zum Bildinhalt.
Fehlt ein Wert in einem Bildpaar, entfallen der entsprechende Summand und sein
Gewicht im Nenner. Das vermeidet erfundene Orte oder Zeitpunkte, garantiert aber
bei unvollständigen Daten keine Dreiecksungleichung. Die Nachbarschaftssuche ist
daher als heuristische Anordnung zu verstehen. Es gibt keine Qualitätsgarantie
für bestimmte Gewichtungen. Die Datumsgrenze und die Pole werden über den
Haversine-Abstand berücksichtigt; Kamera-Uhrzeiten werden nicht in UTC umgerechnet.

UMAP und die Zuordnung neuer Bilder verwenden dieselbe Numba-kompilierte
Abstandsfunktion. Referenz, Zeitursprung und Gewichte werden gemeinsam numerisch
gespeichert. Ergänzungen verändern vorhandene Positionen nicht; geänderte
Gewichte werden erst durch ausdrückliches Anwenden neu berechnet. Text- und
Bildsuche vergleichen weiterhin nur die kanonischen Bildvektoren. EXIF wird
abbrechbar und mit wiederaufnehmbaren lokalen Cache-Batches gelesen.

Primärquellen für die verwendeten Mechanismen:
[UMAP: benutzerdefinierte Numba-Abstände](https://umap-learn.readthedocs.io/en/latest/parameters.html),
[scikit-learn: Haversine-Definition und Radiant-Eingaben](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.haversine_distances.html).
Die konkrete Kombination und ihre Vorgaben sind unsere Implementierung,
keine Empfehlung oder Kalibrierung dieser Bibliotheken.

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
