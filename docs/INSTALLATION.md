# Installation und Paketbau

PhotoSpaceViewer wird als Python-Paket installiert. Python 3.11 x64 unter Windows ist
die geprüfte Umgebung; macOS/Linux sind noch nicht abgenommen. Ein eigenständiger
EXE-Bau oder Installer ist nicht Teil dieses Verfahrens.

Seit der Umbenennung heißt das Paket `photospaceviewer`, der Startbefehl
`photospaceviewer` und die lokale Startdatei `Start-PhotoSpaceViewer.cmd`.
Der bisherige Befehl `bilderatlas` und `Start-Bilderatlas.cmd` bleiben als
Weiterleitungen verfügbar. Das Python-Modul heißt weiterhin `atlas`.
Vorhandene Speicherpfade unter `Bilderatlas` und die Umgebungsvariablen mit
`BILDERATLAS_` bleiben aus Kompatibilitätsgründen erhalten. Modelle,
Spracheinstellung und Projekthistorie benötigen dadurch keine Migration.

## Aus dem heruntergeladenen Repository installieren

Im Hauptverzeichnis des Repositorys:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\photospaceviewer.exe gui
```

`photospaceviewer.exe` ist ein von pip erzeugter Startbefehl und benötigt weiterhin
die Python-Umgebung. Er ist keine eigenständig weitergebbare Programmdatei.
pip installiert die Python-Abhängigkeiten. OpenSeadragon und Leaflet werden beim
Bauen des PhotoSpaceViewer-Pakets automatisch aus der npm-Registry bezogen; Node.js
oder npm müssen dafür nicht installiert sein. Versionen, HTTPS-Adressen und
SHA-256-Prüfsummen stehen in `build-support/web-dependencies.json`. Nur die
benötigten Dateien und Original-Lizenzen gelangen ins fertige Wheel. Qt
WebChannel kommt zur Laufzeit aus dem separat installierten PySide6/Qt-Paket.
Der laufende Bildbetrachter lädt keine Bibliotheken aus dem Internet.

## Aus GitHub beziehen

Auf der Repository-Seite **Code → Download ZIP** wählen und das Archiv entpacken,
oder die dort angezeigte Clone-Adresse verwenden. Danach im entpackten bzw.
geklonten Hauptverzeichnis wie oben installieren. Ein Quellarchiv benötigt keine
bereits vorbereitete `.venv`, kein lokales Testprojekt und keine Modellgewichte.
Die Einrichtung erstellt diese Umgebung erst; Modelle werden separat bereitgestellt.

## Textsuche freiwillig auswählen oder später ergänzen

Bei der Installation aus dem Repository `.\.venv\Scripts\python.exe -m pip install ".[text]"`
statt `.\.venv\Scripts\python.exe -m pip install .` verwenden. Bei einer bestehenden Installation
kann derselbe Befehl später ausgeführt werden. Anschließend in der Anwendung
links **Bilder suchen → Textsuche einrichten → Textmodell bereitstellen** wählen: separater, ausdrücklich
bestätigter Download von rund 1,55 GB, einmalig für alle Projekte. Die
Standardinstallation lädt keine Textgewichte. Befehle für eine reine
Nachinstallation der Bibliotheken und vollständige Bedienung:
[Textsuche im Handbuch](../README.md#4-bilder-mit-text-finden).

## CPU oder NVIDIA-Grafikkarte

Die automatische Gerätewahl verwendet verfügbares CUDA, sonst den Prozessor.
Für eine bewusst gewählte CPU-Paketvariante zuerst PyTorch installieren:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

Für den bisher geprüften CUDA-13.0-Stand alternativ die Quelle
`https://download.pytorch.org/whl/cu130` verwenden; ein kompatibler NVIDIA-Treiber
bleibt Voraussetzung. Den bisherigen vollständigen Entwicklungs-/Teststand
installiert `.\.venv\Scripts\python.exe -m pip install -r requirements-lock-cu130.txt`. Diese Datei enthält
auch Testwerkzeuge und ist Windows-/CUDA-spezifisch.

## HEIC nachträglich vom Drittanbieter installieren

Der Anwender entscheidet selbst über den separaten Bezug. In derselben
Python-Umgebung wie PhotoSpaceViewer:

```powershell
.\.venv\Scripts\python.exe -m pip install pillow-heif
```

Danach die Anwendung neu starten und das Projekt aktualisieren. Der vorhandene
Reader wird erkannt; ein Neubau von PhotoSpaceViewer ist nicht erforderlich. Eine
bereits installierte kompatible `pi_heif`-Erweiterung wird ebenfalls erkannt.
PhotoSpaceViewer liefert keinen Decoder mit und bietet weder Pflichtabhängigkeit
noch Decoderdownload oder -installer. Es gelten die
[Anbieterhinweise](https://pypi.org/project/pillow-heif/) und die Bedingungen des
konkreten Pakets samt nativen Codecs. Für diese Paketumstellung wird kein neuer
Decoder installiert.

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

Nach Einrichtung und ausdrücklicher Modellbereitstellung arbeitet die
Bildverarbeitung offline. Die optionale Straßenkarte kann Internet benötigen.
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
