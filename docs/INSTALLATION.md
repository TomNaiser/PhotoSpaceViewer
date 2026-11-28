# Installation und Paketbau

**Sprache / Language: Deutsch · [English — Installation and package builds](INSTALLATION.en.md)**

Diese Anleitung führt von den Voraussetzungen bis zum ersten Start unter
Windows. Python **3.11 in 64 Bit** ist die bisher geprüfte Umgebung;
macOS/Linux sind noch nicht abgenommen. Ein eigenständiger EXE-Installer ist
noch nicht verfügbar.

Für die normale Nutzung reichen die Schritte 1–4. Textsuche und HEIC sind
optional. [Paketbau und Entwicklung](#quellarchiv-und-wheel-bauen) stehen weiter unten.

## 1. Voraussetzungen prüfen

Du benötigst:

- Windows und installiertes **Python 3.11 (64 Bit)**.
- Internet für Bibliotheken und die später ausdrücklich gestarteten Modelldownloads.
- Mehrere GB freien SSD-Speicher; der Bedarf hängt von der PyTorch-Variante
  und der Größe deiner Sammlung ab. Das Bildmodell benötigt ungefähr 372 MB,
  das optionale Textmodell zusätzlich ungefähr 1,55 GB Download.
- Nur für GPU-Betrieb: eine kompatible NVIDIA-Grafikkarte mit passendem Treiber.
  Ohne diese kannst du die CPU verwenden.

## 2. Programmordner und PowerShell öffnen

1. Auf der Repository-Seite **Code → Download ZIP** wählen.
2. Das Archiv vollständig in einen lokalen Programmordner entpacken.
   Alternativ das Repository mit Git klonen.
3. Im Explorer den Ordner öffnen, in dem `pyproject.toml` und
   `Start-PhotoSpaceViewer.cmd` liegen.
4. In die Explorer-Adresszeile `powershell` eingeben und Enter drücken.
   Alle folgenden Befehle werden in diesem Ordner ausgeführt.

Prüfe zuerst Python:

```powershell
python --version
```

Die Ausgabe muss mit `Python 3.11.` beginnen. Andernfalls zuerst die
[Einrichtungshilfe](#hilfe-bei-der-einrichtung) beachten.

Erstelle dann die eigene Python-Umgebung für PhotoSpaceViewer:

```powershell
python -m venv .venv
```

Der neue Unterordner `.venv` enthält Python und später die Bibliotheken.
Die Umgebung muss nicht aktiviert werden: Die folgenden Befehle verwenden
immer direkt deren `python.exe`. Eine Änderung der PowerShell-Ausführungsrichtlinie
ist dafür nicht nötig.

## 3. CPU oder NVIDIA-GPU wählen

Führe **genau eine** der folgenden Varianten aus. Warte bei jedem Befehl bis
zum Ende und behebe eine Fehlermeldung, bevor du fortfährst.

### Variante A: CPU

Diese Variante benötigt keine NVIDIA-Grafikkarte. Die Bildanalyse läuft auf
dem Prozessor.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

### Variante B: NVIDIA-GPU (CUDA 13.0)

Diese Variante verwendet den bisher geprüften CUDA-13.0-Paketstand und benötigt
eine damit kompatible NVIDIA-Grafikkarte samt Treiber.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install .
```

In der Anwendung unter **Bildanalyse-Einstellungen → Berechnung** die Option
**Automatisch (GPU / CPU)** wählen. Ist CUDA nicht verfügbar, verwendet sie die
CPU. **Nur Prozessor** erzwingt den CPU-Betrieb.

Beide Varianten installieren die Programmbibliotheken, **noch keine KI-Modelle**.
Node.js und npm sind nicht erforderlich. Details zu den beim Bau geladenen
Browserbibliotheken stehen unter [Was bei der Installation geladen wird](#was-bei-der-installation-geladen-wird).

## 4. Starten und erstes Projekt anlegen

```powershell
.\.venv\Scripts\photospaceviewer.exe gui
```

Später genügt ein Doppelklick auf **Start-PhotoSpaceViewer.cmd** im
Programmordner. Behalte den Ordner einschließlich `.venv` bei. Die CMD-Datei
und der von pip erzeugte Startbefehl `photospaceviewer.exe` benötigen diese
Python-Umgebung; sie sind keine eigenständig weitergebbaren Programme.

In der Anwendung:

1. **Neues Projekt** wählen und einen leeren Speicherordner außerhalb aller
   Fotoordner angeben, zum Beispiel `D:\Bildprojekte\Urlaub`.
2. Mit **Ordner hinzufügen** deine Fotoordner auswählen.
3. Falls angeboten, **Bildmodell herunterladen** wählen (ungefähr 372 MB).
   Dieser ausdrücklich gestartete Download wird einmal je Modellrevision
   für alle Projekte benötigt.
4. **Bilderkarte aktualisieren** wählen und den Hintergrundlauf abwarten.

Originalfotos bleiben unverändert. Katalog, Vorschaubilder und Karten liegen
im gewählten Projektordner. Weitere Bedienung:
[Erstes Projekt und erste Bildkarte](../README.de.md#1-erstes-projekt-und-erste-bildkarte).

## Optional: Textsuche ergänzen

Schließe die Anwendung und führe im Programmordner aus:

```powershell
.\.venv\Scripts\python.exe -m pip install ".[text]"
```

Starte die Anwendung erneut. Unter **Bilder suchen → Textsuche einrichten →
Textmodell bereitstellen** den separaten Download von ungefähr 1,55 GB bestätigen.
Die Bibliotheksinstallation allein lädt keine Textgewichte. Auch dieses Modell
wird für alle Projekte mit derselben Revision gemeinsam gespeichert.

Vor der Suche muss das Projekt mit **Bilderkarte aktualisieren** analysiert
worden sein. [Bedienung der Textsuche](../README.de.md#4-bilder-mit-text-finden).

## Optional: HEIC/HEIF ergänzen

Für HEIC/HEIF benötigst du einen separat installierten Decoder. Wenn du ihn
verwenden möchtest, schließe die Anwendung und installiere ihn in derselben Umgebung:

```powershell
.\.venv\Scripts\python.exe -m pip install pillow-heif
```

Danach die Anwendung neu starten und das Projekt aktualisieren. Ein Neubau von
PhotoSpaceViewer ist nicht erforderlich. Eine bereits installierte kompatible
`pi_heif`-Erweiterung wird ebenfalls erkannt. PhotoSpaceViewer liefert keinen
Decoder mit und lädt ihn nicht selbst herunter. Es gelten die
[Anbieterhinweise](https://pypi.org/project/pillow-heif/) und die Bedingungen
des konkreten Pakets samt nativen Codecs.

## Hilfe bei der Einrichtung

| Problem | Nächster Schritt |
|---|---|
| `python` wird nicht gefunden oder öffnet den Microsoft Store | Python 3.11 in 64 Bit installieren und PowerShell neu öffnen. Falls Python bereits installiert ist, `py -3.11 --version` versuchen; bei Erfolg die Umgebung mit `py -3.11 -m venv .venv` erstellen. |
| `python --version` zeigt eine andere Version | Falls Python 3.11 bereits installiert ist, `py -3.11 -m venv .venv` verwenden; andernfalls zuerst Python 3.11 in 64 Bit installieren. |
| pip findet `pyproject.toml` nicht oder meldet, dass `.` kein installierbares Projekt ist | PowerShell im entpackten Programmordner mit `pyproject.toml` öffnen. |
| `.venv\Scripts\python.exe` fehlt | Zuerst Schritt 2 im richtigen Programmordner erfolgreich abschließen. |
| Doppelklick startet nicht | Den Startbefehl aus Schritt 4 in PowerShell ausführen, damit die Fehlermeldung sichtbar bleibt. |
| Textsuche fehlt nach der Nachinstallation | Anwendung neu starten und im Einrichtungsdialog prüfen, ob dieselbe Python-Umgebung verwendet wird. |
| Modell fehlt trotz erfolgreicher Installation | Das Bild- bzw. Textmodell in der Anwendung ausdrücklich herunterladen; Bibliotheken und Gewichte sind getrennt. |

Weitere Hilfe zu Import, GPU-Speicher und Originaldateien:
[Fehlerhilfe im Handbuch](../README.de.md#fehlerhilfe-und-grenzen).
Eine vollständige Neuinstallation auf einem frischen Windows-System ist noch
nicht abgenommen.

## Was bei der Installation geladen wird

pip installiert die Python-Abhängigkeiten. OpenSeadragon und Leaflet werden beim
Bauen des PhotoSpaceViewer-Pakets automatisch aus der npm-Registry bezogen;
Node.js oder npm müssen dafür nicht installiert sein. Versionen, HTTPS-Adressen
und SHA-256-Prüfsummen stehen in `build-support/web-dependencies.json`. Nur die
benötigten Dateien und Original-Lizenzen gelangen ins fertige Wheel. Qt
WebChannel kommt zur Laufzeit aus dem separat installierten PySide6/Qt-Paket.
Der laufende Bildbetrachter lädt keine Bibliotheken aus dem Internet.

Nach Einrichtung und ausdrücklicher Modellbereitstellung arbeitet die
Bildverarbeitung offline. Die optionale Straßenkarte kann Internet benötigen.

## Quellarchiv und Wheel bauen

```powershell
.\.venv\Scripts\python.exe -m pip install "build==1.4.0"
.\.venv\Scripts\python.exe scripts/build_package.py
```

Ergebnis unter `dist/`: Quellarchiv (`.tar.gz`) und installierbares Wheel
(`.whl`). Der isolierte PEP-517-Bau erstellt das Wheel aus dem Quellarchiv und
prüft damit, dass alle benötigten Bauregeln auch ohne Arbeitsordner vorliegen.
Das Wheel enthält vorbereitete Browserbibliotheken, Sprachdateien und
Lizenztexte, aber keine Python-/Qt-/CUDA-Binärbibliotheken, Modellgewichte oder
HEIC-Decoder. Die Python-Abhängigkeiten bezieht pip bei der Installation separat.

```powershell
.\.venv\Scripts\python.exe -m pip install dist/photospaceviewer-0.1.0-py3-none-any.whl
```

Im Quellstand liegen nur Bauregeln, Quellenhinweise und Lizenztexte der
Browserbibliotheken, keine kopierten JavaScript-/CSS-Programmdateien.

## Entwicklung und vorbereiteter Offline-Bau

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

Die bearbeitbare Installation bereitet die Browserdateien ebenfalls vor, unter
`.atlas-work/web-assets`. Wer die Quellen direkt ohne Installation ausführt:

```powershell
.\.venv\Scripts\python.exe scripts/prepare_web_assets.py
```

Die Anbieterarchive liegen unter `.atlas-work/provider-downloads`, alternativ im
Verzeichnis aus `BILDERATLAS_BUILD_CACHE`. Prüfsummen werden bei jedem Bau
kontrolliert. Falsche Prüfsummen und unzulässige Umleitungen brechen den Bau ab.
`BILDERATLAS_BUILD_OFFLINE=1` verbietet neue Browserbibliotheksdownloads; fehlende
oder beschädigte Cachedateien führen dann zu einer Fehlermeldung. Für einen
vollständig netzfreien Bau müssen auch die pip-Bauwerkzeuge und übrigen
Python-Pakete bereits verfügbar sein.

Beim Paketbau werden keine persönlichen Fotoquellen oder Projektdateien
eingelesen. Das Quellarchiv enthält die ausdrücklich bereitgestellten
Dokumentations-Screenshots; deren Herkunft und bereinigte Pfadangaben sind in
[Screenshot-Hinweise](images/README.md) beschrieben.

Für einen Offline-Bau aus dem Quellarchiv den vorbereiteten Archivcache mit
absolutem Pfad angeben. Das Wheel wird in einem temporären Quellverzeichnis gebaut:

```powershell
$env:BILDERATLAS_BUILD_CACHE = (Resolve-Path .atlas-work/provider-downloads).Path
$env:BILDERATLAS_BUILD_OFFLINE = '1'
.\.venv\Scripts\python.exe -m build --no-isolation --outdir dist
.\.venv\Scripts\python.exe scripts/verify_package.py dist
```

`--no-isolation` setzt bereits installierte Bauwerkzeuge voraus, zum Beispiel
über `.\.venv\Scripts\python.exe -m pip install -e ".[test,build]"`. Ein vollständig
frischer Rechner mit Abhängigkeitsdownloads ist weiterhin eine eigene Abnahme.
Das Quellarchiv enthält die verlinkten Handbuch- und Lizenznachweise; das Wheel
enthält nur die Anwendung mit Laufzeitressourcen, keine Test-/Benchmark-Helfer.

## Hinweise für bestehende Installationen

Seit der Umbenennung heißt das Paket `photospaceviewer`, der Startbefehl
`photospaceviewer` und die lokale Startdatei `Start-PhotoSpaceViewer.cmd`.
Der bisherige Befehl `bilderatlas` und `Start-Bilderatlas.cmd` bleiben als
Weiterleitungen verfügbar. Das Python-Modul heißt weiterhin `atlas`.
Vorhandene Speicherpfade unter `Bilderatlas` und die Umgebungsvariablen mit
`BILDERATLAS_` bleiben aus Kompatibilitätsgründen erhalten. Modelle,
Spracheinstellung und Projekthistorie benötigen dadurch keine Migration.

Den bisherigen vollständigen Entwicklungs-/Teststand installiert
`.\.venv\Scripts\python.exe -m pip install -r requirements-lock-cu130.txt`.
Diese Datei enthält auch Testwerkzeuge und ist Windows-/CUDA-spezifisch.
Für die normale Installation genügen die Schritte 1–4 oben.
