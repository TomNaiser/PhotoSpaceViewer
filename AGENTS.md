# ImageViewer

## Arbeitsweise

- Standardmäßig als einzelner Agent arbeiten. Subagents nur auf ausdrücklichen Wunsch des Users; höchstens einen gleichzeitig und nur für eine eng begrenzte, unabhängige Aufgabe einsetzen. Routineerkundung, Recherche und Implementierung selbst erledigen.
- Mit dem Konzept und dem aktuellen Stand in `docs/PLAN.md` beginnen. Nach jedem abgeschlossenen Meilenstein Ergebnis, ausgeführte Prüfungen und offene Grenzen dort nachtragen.
- Technische Entscheidungen zu Bildmodellen, Projektion, GPU und Kartenrenderer anhand aktueller Primärquellen in `docs/RESEARCH.md` begründen. Zielwerte klar von Messungen trennen.
- `References/Prototype` ist Referenzmaterial. Für Änderungen dort zuerst dessen eigene `AGENTS.md` lesen; die neue Anwendung außerhalb dieses Verzeichnisses entwickeln.

## Produktvertrag

- Windows zuerst: rekursive Ordnerauswahl, zusätzliche Wurzelordner, gespeicherte Karten, inkrementelle Aktualisierung, Original mit Standard-Bildanzeige öffnen und im Explorer auswählen.
- Originaldateien nur lesen. Katalog, Embeddings, Vorschaubilder und Karten in einem expliziten Projektverzeichnis speichern. Fehler einzelner Bilder dürfen einen Import nicht abbrechen.
- Lange Arbeiten außerhalb des UI-Threads ausführen, Fortschritt und Abbruch anbieten und wiederaufnehmbare Zwischenergebnisse speichern.
- Für 100.000 Bilder Arbeit und Speicher begrenzen: gebatchte Bilddekodierung und Inferenz, indizierte Abfragen, sichtbarkeitsabhängige Darstellung, begrenzte Textur- und Bildcaches. Vollständige Originale erst bei Bedarf laden.
- In der Ähnlichkeitskarte bestehende Bildpositionen bei Erweiterungen stabil halten; eine globale Neuberechnung als ausdrückliche Aktion anbieten. Modellkennung, Modellversion, Vorverarbeitung, Projektionsparameter und Zufallsseed mitpersistieren.
- Raster-, freie Ähnlichkeits- und Ordneransicht verwenden denselben Projektkatalog, aber getrennte persistente Layouts, Raumindizes und Kachelkennungen. Öffnen und Umschalten berechnen aktuelle Karten nicht neu. Die Ordneransicht darf bei Inhaltsänderungen ihre Treemap neu aufteilen und benötigt keine KI-Inferenz. Zoom, Originalpixel und Bildaktionen müssen in allen Ansichten funktionieren.
- Die freie Karte verwendet ungerundete Projektionspunkte und Rechteck-Kollisionsprüfung ohne Rasterquantisierung. Auch identische Zielpunkte und geänderte Seitenverhältnisse dürfen keine Überlappung verursachen. Neue Bilder erhalten freie Plätze unter Erhalt vorhandener Positionen. Alte Projekte aus der gespeicherten numerischen Referenz übernehmen, ohne KI-Inferenz oder Raster-Neuberechnung.
- Expertenparameter je Projekt validieren und speichern. Defaults setzen zunächst Eingabefelder zurück; erst Anwenden berechnet neu. UMAP-Parameter verwenden gespeicherte Vektoren, Abstand und Maßstab verändern ausschließlich die freie Geometrie. Fortschritt und Abbruch wie beim Import anbieten.
- GPU-Beschleunigung optional erkennen und einen funktionsfähigen CPU-Pfad anbieten. Modellgewichte nur durch eine erkennbare Nutzeraktion herunterladen; Bildinhalte lokal verarbeiten.
- Modellgewichte lokal und projektübergreifend je Modellrevision speichern; vorhandene Projektgewichte ohne erneuten Download übernehmen. Das geladene KI-Modell beim Projektwechsel und bei Verwendung der Farbdemo erhalten. Bildmerkmale und Karten bleiben projektspezifisch.
- Überblick und Detail unterscheiden: tiefer Zoom muss tatsächlich höhere Bildauflösung nachladen. Vergrößerte Vorschaubilder nicht als Pixelansicht bezeichnen.

## Verifikation

- Tests passend zum Risiko ausführen: insbesondere inkrementeller Import, beschädigte Bilder, Pfade mit Unicode, persistente Identitäten, Positionsstabilität und begrenzte Ressourcen.
- Performance mit reproduzierbarem Datensatz und Hardwareangaben messen. Synthetische 100.000-Punkte-Tests belegen den Renderer/Datenpfad, nicht die Inferenzgeschwindigkeit mit 100.000 Originalbildern.
- Abgeschlossene Schritte nur mit Prüfergebnis markieren. Fehlende GPU-, Windows-UI- oder Großdatensatzprüfungen ausdrücklich als offen dokumentieren.
- Vor breiteren Tests zuerst die betroffene Prüfung ausführen. Erfolgreiche breite Prüfungen erst bei neuen Änderungen oder neuen Risiken wiederholen.
