# Installation and package builds

**Language / Sprache: English · [Deutsch — Installation und Paketbau](INSTALLATION.md)**

This guide takes you from prerequisites to your first launch on Windows.
**64-bit Python 3.11** is the environment validated so far; macOS and Linux
have not been validated. There is no standalone EXE installer yet.

For normal use, complete steps 1–4. Text search and HEIC are optional.
[Package builds and development](#build-a-source-archive-and-wheel) are covered below.

## 1. Check prerequisites

You need:

- Windows with **64-bit Python 3.11** installed.
- Internet access for libraries and the model downloads you explicitly request later.
- Several GB of free SSD space. Total storage depends on the PyTorch variant
  and collection size. The image-model download is approximately 372 MB;
  the optional text model adds approximately 1.55 GB.
- For GPU processing only: a compatible NVIDIA GPU and driver.
  CPU processing is available without an NVIDIA GPU.

## 2. Open the program folder and PowerShell

1. On the repository page, choose **Code → Download ZIP**.
2. Extract the entire archive into a local program folder.
   Alternatively, clone the repository with Git.
3. In File Explorer, open the folder containing `pyproject.toml` and
   `Start-PhotoSpaceViewer.cmd`.
4. Type `powershell` into the File Explorer address bar and press Enter.
   Run all following commands from this folder.

Check Python first:

```powershell
python --version
```

The output must start with `Python 3.11.`. Otherwise, see
[setup help](#setup-help) before continuing.

Create the separate Python environment for PhotoSpaceViewer:

```powershell
python -m venv .venv
```

The new `.venv` subfolder contains Python and, after installation, the libraries.
You do not need to activate it: the following commands call its `python.exe`
directly. No change to the PowerShell execution policy is needed.

## 3. Choose CPU or NVIDIA GPU

Run **one** of the following two options. Wait for each command to finish and
resolve any error before continuing.

### Option A: CPU

This option runs image analysis on the processor and requires no NVIDIA GPU.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

### Option B: NVIDIA GPU (CUDA 13.0)

This option uses the CUDA 13.0 package versions validated so far. It requires
a compatible NVIDIA GPU and driver.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install .
```

In the application, select **Image analysis settings → Processing →
Automatic (GPU / CPU)**. Automatic uses the CPU when CUDA is unavailable.
**CPU only** forces CPU processing.

Both options install the program libraries, **not the AI models**.
Node.js and npm are not required. For details about the browser libraries
obtained during the build, see [what installation downloads](#what-installation-downloads).

## 4. Launch and create your first project

```powershell
.\.venv\Scripts\photospaceviewer.exe gui
```

For later launches, double-click **Start-PhotoSpaceViewer.cmd** in the program
folder. Keep the folder, including `.venv`, in place. Both the CMD launcher and
the pip-generated `photospaceviewer.exe` command require that Python environment;
they are not standalone programs you can distribute separately.

In the application:

1. Choose **New project** and an empty directory outside all photo folders,
   for example `D:\PhotoProjects\Holiday`.
2. Choose **Add folder** to select your photo folders.
3. If offered, choose **Download image model** (approximately 372 MB).
   This explicit download is needed once per model revision and shared across projects.
4. Choose **Update image map** and wait for the background task to finish.

Original photos remain unchanged. The catalogue, thumbnails, and maps are stored
in your chosen project directory. For further instructions, see
[create a project](../README.md#1-create-a-project).

## Optional: add text search

Close the application and run this from the program folder:

```powershell
.\.venv\Scripts\python.exe -m pip install ".[text]"
```

Restart the application. Choose **Find images → Set up text search → Prepare text
model** and confirm the separate download of approximately 1.55 GB. Installing
the libraries alone does not download text-model weights. This model is also
shared across projects using the same revision.

Before searching, analyse the project with **Update image map**.
See [text search in the user manual](../README.md#4-find-images-with-text).

## Optional: add HEIC/HEIF

HEIC/HEIF requires a separately installed decoder. If you want to use it,
close the application and install it into the same environment:

```powershell
.\.venv\Scripts\python.exe -m pip install pillow-heif
```

Restart the application and update the project. You do not need to rebuild
PhotoSpaceViewer. An existing compatible `pi_heif` extension is also recognised.
PhotoSpaceViewer does not include or download a decoder. The
[provider's information](https://pypi.org/project/pillow-heif/) and the terms
of the specific package, including its native codecs, apply.

## Setup help

| Problem | Next step |
|---|---|
| `python` is not found or opens the Microsoft Store | Install 64-bit Python 3.11 and reopen PowerShell. If Python is already installed, try `py -3.11 --version`; if successful, create the environment with `py -3.11 -m venv .venv`. |
| `python --version` shows another version | If Python 3.11 is already installed, use `py -3.11 -m venv .venv`; otherwise, install 64-bit Python 3.11 first. |
| pip cannot find `pyproject.toml` or says `.` is not an installable project | Open PowerShell in the extracted program folder containing `pyproject.toml`. |
| `.venv\Scripts\python.exe` is missing | Complete step 2 successfully in the correct program folder first. |
| Double-clicking does not launch the application | Run the launch command from step 4 in PowerShell so that you can read the error message. |
| Text search is unavailable after adding the libraries | Restart the application and check that the setup dialog uses the same Python environment. |
| A model is missing despite successful installation | Explicitly download the image or text model in the application; libraries and model weights are separate. |

For import, GPU memory, and original-file issues, see
[troubleshooting in the user manual](../README.md#troubleshooting-and-limits).
A complete fresh installation on a clean Windows system has not yet been validated.

## What installation downloads

pip installs Python dependencies. When building the PhotoSpaceViewer package,
OpenSeadragon and Leaflet are obtained automatically from the npm registry;
Node.js and npm do not need to be installed. Versions, HTTPS addresses, and
SHA-256 checksums are recorded in `build-support/web-dependencies.json`.
Only the required files and original licences are included in the wheel.
Qt WebChannel comes from the separately installed PySide6/Qt package at runtime.
The running image viewer does not download libraries from the internet.

After setup and explicit model preparation, image processing works offline.
The optional street map may need internet access.

## Build a source archive and wheel

```powershell
.\.venv\Scripts\python.exe -m pip install "build==1.4.0"
.\.venv\Scripts\python.exe scripts/build_package.py
```

The results appear in `dist/`: a source archive (`.tar.gz`) and an installable
wheel (`.whl`). The isolated PEP 517 build creates the wheel from the source archive,
checking that all build rules are available without the original working folder.
The wheel contains prepared browser libraries, translations, and licence texts.
It does not contain Python/Qt/CUDA binaries, model weights, or HEIC decoders.
pip obtains Python dependencies separately during installation.

```powershell
.\.venv\Scripts\python.exe -m pip install dist/photospaceviewer-0.1.0-py3-none-any.whl
```

The source tree contains build rules, provenance, and licence texts for browser
libraries, rather than copies of their JavaScript/CSS program files.

## Development and prepared offline builds

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

The editable installation also prepares browser files in `.atlas-work/web-assets`.
To run sources directly without installation, prepare them with:

```powershell
.\.venv\Scripts\python.exe scripts/prepare_web_assets.py
```

Provider archives are cached in `.atlas-work/provider-downloads`, or the directory
set by `BILDERATLAS_BUILD_CACHE`. Checksums are verified on every build. Incorrect
checksums and disallowed redirects stop the build. `BILDERATLAS_BUILD_OFFLINE=1`
prevents new browser-library downloads; missing or corrupt cache files then cause
an error. A fully offline build also requires the pip build tools and all other
Python packages to be available already.

Package builds do not read personal photo sources or project files. The source
archive includes the screenshots explicitly provided for documentation; see
[screenshot provenance](images/README.md) for their origin and sanitised paths.

For an offline build from the source archive, supply an absolute path to the
prepared archive cache. The wheel is built in a temporary source directory:

```powershell
$env:BILDERATLAS_BUILD_CACHE = (Resolve-Path .atlas-work/provider-downloads).Path
$env:BILDERATLAS_BUILD_OFFLINE = '1'
.\.venv\Scripts\python.exe -m build --no-isolation --outdir dist
.\.venv\Scripts\python.exe scripts/verify_package.py dist
```

`--no-isolation` requires build tools to be installed already, for example using
`.\.venv\Scripts\python.exe -m pip install -e ".[test,build]"`.
A fresh machine requiring dependency downloads remains a separate validation task.
The source archive includes the linked manuals and licensing evidence; the wheel
contains the application and runtime resources, without test or benchmark helpers.

## Notes for existing installations

Following the rename, the package and launch command are `photospaceviewer`, and
the local launcher is `Start-PhotoSpaceViewer.cmd`. The former `bilderatlas`
command and `Start-Bilderatlas.cmd` remain available as aliases. The Python module
is still named `atlas`. Existing storage paths under `Bilderatlas` and environment
variables starting with `BILDERATLAS_` are retained for compatibility. Models,
language preferences, and recent-project history need no migration.

To install the previous complete development/test environment, use
`.\.venv\Scripts\python.exe -m pip install -r requirements-lock-cu130.txt`.
This file also includes test tools and is specific to Windows/CUDA.
For normal installation, steps 1–4 above are sufficient.
