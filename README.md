# PhotoSpaceViewer

**Language / Sprache: English · [Deutsch — README & Handbuch](README.de.md)**

**Explore your photos as a map.** PhotoSpaceViewer is a free, open-source local
AI photo organizer and image viewer for Windows. Find visually similar images,
browse zoomable photo similarity maps, and use semantic image search with English
or German phrases. Image analysis and search run on your computer; original
photos remain unchanged.

[Installation and building](docs/INSTALLATION.en.md) ·
[Licences](NOTICE.md)

**The whole collection at a glance:** many image clusters form a shared map.
The grouping settings are open on the right.

![Overview of image clusters with the map settings panel open](docs/images/map-settings.png)

[Install](#install-and-start) · [User manual](#user-manual) ·
[Troubleshooting](#troubleshooting-and-limits) · [Privacy and licences](#privacy-and-licences) ·
[Development](#command-line-and-development) · [Documentation](#documentation)

## Features

- Image grid, free similarity map, and folder structure views.
- Add entire folder trees or a whole drive: all supported images in the selected
  folder and its subfolders are included when you update the project.
- Multiple photo sources, incremental updates, and saved projects.
- Local SigLIP 2 image analysis with optional NVIDIA acceleration and a CPU path.
- Optional English/German text search, adjustable similarity threshold, and map filtering.
- Capture-date filters, searchable EXIF metadata, and an optional GPS location map.
- On-demand detail up to original resolution. Source photographs remain unchanged.
- German and English interface. Application code licensed under MIT.

**Status:** early version 0.1.0, Windows first. A complete import of 100,000 real
photographs and other operating systems have not been validated. The map shows
visual similarity; it does not provide reliable classification labels.

## Screenshots

**Zoom into the map:** the similarity map groups related images.
Individual clusters become visible; the overview in the upper right helps
you stay oriented.

![Similarity map with image clusters and a navigation overview](docs/images/similarity-map.png)

**Down to individual subjects:** zooming further reveals the photographs
within a cluster – here, electronics and hardware.

![Detailed cluster of electronics and hardware photographs](docs/images/similarity-detail.png)

## Install and start

There is no standalone Windows installer yet. Set up PhotoSpaceViewer once
using PowerShell; afterwards, you can start it by double-clicking the launcher.

### 1. Prepare Python and the program folder

- Windows with **64-bit Python 3.11**.
- Internet access for setup and several GB of free SSD space for libraries,
  models, and project data.
- Choose CPU processing or NVIDIA GPU acceleration in step 2 below.
  The GPU option requires a compatible NVIDIA GPU and driver.

Download the repository using **Code → Download ZIP** and extract it completely,
or clone it with Git. Open the program folder containing `pyproject.toml` and
`Start-PhotoSpaceViewer.cmd`. To open PowerShell there, type `powershell` into
the File Explorer address bar and press Enter.

Check your Python version:

```powershell
python --version
```

The output must start with `Python 3.11.`. If Python is missing or a different
version appears, see [setup help](docs/INSTALLATION.en.md#setup-help).

### 2. Install — choose CPU or NVIDIA GPU

Run these commands one at a time in the same PowerShell window. Wait for each
command to finish. If a command reports an error, resolve it before continuing.

First, create the separate Python environment:

```powershell
python -m venv .venv
```

Then run **one** of the following two options:

#### Option A: CPU

Runs image analysis on the processor; no NVIDIA GPU is required.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install .
```

#### Option B: NVIDIA GPU (CUDA 13.0)

Runs image analysis using the CUDA 13.0 package versions validated so far;
requires a compatible NVIDIA GPU and driver.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install .
```

In the application, select **Image analysis settings → Processing →
Automatic (GPU / CPU)**. Automatic uses the CPU when CUDA is unavailable;
**CPU only** forces CPU processing.

Both options install the program libraries into `.venv`. You do not need to
activate the environment. **AI models are downloaded later, only when you
explicitly request them.** See the [full installation guide](docs/INSTALLATION.en.md)
for setup help and build details.

### 3. Start and load your first images

```powershell
.\.venv\Scripts\photospaceviewer.exe gui
```

For later launches, double-click **Start-PhotoSpaceViewer.cmd** in the program
folder. Keep the program folder, including `.venv`, in place.

In the application: **New project** → choose an empty directory outside your
photo folders → **Add folder** → **Download image model** (if offered,
approximately 372 MB) → **Update image map**.
See [Create a project](#1-create-a-project) for progress, cancellation, and later updates.

### Optional: text search and additional image formats

The installation above is enough to browse images and find similar images.
To search using words, follow [text search setup](#4-find-images-with-text).
It requires additional libraries and a separately confirmed text-model download
of approximately 1.55 GB.

[HEIC/HEIF setup](#8-language-and-image-formats) ·
[CPU/GPU setup, help, and package builds](docs/INSTALLATION.en.md)

## User manual

Many explanations are available as **tooltips** on buttons and input fields:
hover over a control briefly. When models are available, redundant readiness
labels are hidden to keep the sidebar compact.

### 1. Create a project

1. Choose **New project** and an empty project directory outside your photo folders,
   for example `D:\PhotoProjects\Holiday`.
2. Choose **Add folder** and select one or more photo folders. Subfolders are included.
3. If prompted, choose **Download image model**. This explicit download is shared
   by projects using the same model revision.
4. Choose **Update image map**. Scanning, analysis, layout, and saving run in the background.
5. Explore the finished map. Update again after adding, changing, or removing images.

**One folder selection can cover your whole collection.** For example, add
`D:\` to include all accessible, supported images on that drive, including every
subfolder, when you update the project. You do not need to add subfolders
individually. You can add more source folders later.

If `D:\` is a source, keep the project directory on another drive, for example
`C:\PhotoProjects\Drive-D`. The project must be outside every selected source.

**Cancel** stops at a suitable checkpoint. Saved features are reused when you resume.
Individual damaged files do not stop the import; inspect the expandable **Activity log**.
The first layout can take longer because libraries need to initialise and compile.

To browse folders without the image model, select **Folder structure** in the top
bar and choose **Update folders**.

### 2. Navigate and open originals

| Action | Control |
|---|---|
| Zoom | Mouse wheel or Plus/Minus |
| Pan | Drag or arrow keys |
| Pan further | Shift + arrow key |
| Show the whole map | Home key or house button |
| Open original | Click an image |
| Image actions | Right-click: open, reveal in Explorer, copy path, EXIF |
| Full screen | F11 or full-screen button |
| Exit full screen | Escape or F11 again |

Keyboard navigation requires focus on the map. A fast drag continues briefly
after release; grabbing the map again stops it. Use the minimap for orientation.
Higher-resolution regions load as you zoom, up to original resolution. Originals
must still be accessible at their saved paths. External viewing uses your Windows
file association.

### 3. Choose a view

| View | Purpose |
|---|---|
| **Image grid** | Similar images on regular image slots |
| **Similarity map** | Free layout with clusters of similar subjects |
| **Folder structure** | Nested regions sized by image count |

All views share one catalogue. Switching does not analyse images again. A missing
layout may be built once from existing features. Each view retains its zoom and
position during the session; the last selected view is saved with the project.

Adding images preserves existing positions in the similarity layouts. Folder
regions can be rearranged when their contents change. Click a folder label to
zoom into it. Nearby neighbours are more meaningful than distances between remote clusters.

### Find images similar to an example

Right-click an analysed image and choose **Find similar images**. This works in
the image grid, similarity map, folder view, and the context menu of a search result.

The panel shows **Similar to: filename** and ranks other images by similarity;
the reference image itself is excluded. **Auto**, the minimum similarity, and
**Only search results in atlas** work as with text search. Click a result to locate
it on the map; right-click it to continue searching from that image.

Image search reuses stored AI features and needs no text model, new weights, or
additional image analysis. If features are missing, use **Update image map** first.
Searching does not change image positions.

### 4. Find images with text

To add the optional libraries later, run this in the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install ".[text]"
```

Restart the application. Choose **Find images → Set up text search → Prepare text
model** and confirm the approximately 1.55 GB download. The setup dialog also shows
a copyable command using the application's actual Python interpreter.

First analyse the project with **Update image map**. Enter a phrase such as
**“dog in the snow”** or **“Hund im Schnee”** on the left and choose **Find images**
or press Enter.

- Up to 100 matching results appear on the right, best matches first.
- Thumbnails show the complete image with its original aspect ratio, including
  portraits and panoramas.
- Each new search starts at the top of the list.
- Click a list result to locate it on the map; double-click or press Enter to open
  the original. Right-click for image actions.
- Use **↑/↓** in the result list to browse images and show the selected result
  on the map. Keyboard focus stays in the list.
- The list searches the entire active collection. Selecting a result can disable
  the date filter so that the image can be shown.

**Similarity is not a probability.** Scores range from −1 to 1; higher scores
indicate a closer match to the phrase. Even an unsuccessful query has relatively
closest images. The application does not generate image captions or keyword labels.

#### Threshold and map filtering

**Auto** proposes a minimum similarity for each query using scores across the
whole collection. It can omit relevant images or include irrelevant ones. Raise
the threshold for fewer results; lower it for more. Editing the value disables
Auto; enabling Auto again applies its suggestion. **−1** includes every image
with a valid score.

Enable **Only search results in atlas** to show **all images above the threshold**,
including matches beyond the first 100 list items, in every view. Positions remain
unchanged. An active date filter further restricts the map. Search text and search
filters are not saved with the project.

### 5. Dates and metadata

Choose **Date range** or the clock button. On first use, let the application read
capture dates; this can be cancelled and resumed. Both endpoints are inclusive.
Use calendars, time fields, sliders, or the last 30/365 days options.
**Full date range** resets the filter.

The source is EXIF **DateTimeOriginal**, without time-zone conversion. File dates
and filenames are not substituted. Include images without a capture date if you
want them to remain visible. The filter affects all maps without changing image
positions or features.

Right-click an image to see available capture time and GPS coordinates.
**Show EXIF** opens searchable metadata with copy support. **Map (Internet)**
opens an optional street map for geotagged images. Its provider receives your
IP address and requested map region; photographs and file paths are not transmitted.

### 6. Change the layout

**Image analysis settings → Rearrange image map** rebuilds similarity layouts from saved
AI features. It replaces existing positions but does not download a model or
analyse source images again. Folder structure uses a separate layout.

Project-specific **Map settings** provide:

| Setting | Default | Effect |
|---|---|---|
| Comparison images | 30 | Local groups versus broader neighbourhoods |
| Minimum distance | 0.15 | Compactness of groups |
| Spread | 2.0 | Distribution of groups |
| Time influence (%) | 0 (off) | Include capture times alongside image content |
| Time proximity (hours) | 24 | Interval within which time differences matter |
| Location influence (%) | 0 (off) | Include GPS capture locations alongside image content |
| Location proximity (km) | 10 | Range within which location differences matter |
| Image spacing | 16 | Minimum spacing in the free map |
| Map scale | 1.0 | Extent of the free map |

**Restore defaults** changes the fields only. **Apply changes** starts the required
calculation. The first three parameters and optional metadata affect both
similarity views; spacing and scale affect only the free map. These operations
reuse saved image features.

**Capture time and location:** try time influence **30**, time proximity **24 hours**,
location influence **30**, and location proximity **10 km**, then apply. These are
starting values, not automatically optimised weights. **0** disables a channel;
**100** gives it the same weight as image content. These values are not probabilities.
Beyond the selected time interval or geographic range, that additional distance
stops increasing. Missing values are omitted from each pairwise comparison.
Only EXIF capture times and valid GPS coordinates are used. Camera times are
compared without time-zone conversion; file modification times are not substitutes.

Enabling a channel first reads the required EXIF data locally in the background
and caches it in the project. No model download or internet connection is needed.
**Text search and “Find similar images” remain unchanged.** Applying recalculates
map positions; subsequent additions preserve existing positions. Folder structure
is independent of these options.

### 7. Open, back up, and move projects

A project stores the catalogue, absolute source paths, thumbnails, AI features,
and layouts. **It does not copy your original photographs.** Opening a saved
project does not rescan the collection. Recent projects are listed in the Open
menu; clearing that list removes the history only.

- **Back up:** close the application and copy the complete project directory.
  Back up original photographs separately; a project backup is not a photo backup.
- **Move a project:** close the application, move the complete project directory,
  and open it at the new location. Original photos must remain accessible at
  their saved absolute paths.
- **Move photo folders:** source paths are not rewritten automatically. Retain
  drive letters and paths where possible. For a new source structure, create a
  new project; there is currently no relinking assistant.
- **Remove a project:** close the application and delete only its project
  directory. Originals and the shared model cache are stored separately.

#### Deleted, moved, or temporarily unavailable photos

Opening a project does not check every original again. The stored path is used
until you explicitly update the collection.

| Situation | Behaviour |
|---|---|
| An original disappears before an update | Existing previews and cached map tiles may remain visible. Opening the original fails; the error appears in the status line. New original-resolution detail and EXIF cannot be read. |
| A new tile needs an unreadable original | The renderer draws a red frame around the image area. This is not a persistent missing-file badge: cached tiles and previews can still look normal. |
| A file is missing after a complete, successful scan of its available source folder | **Update image map** (or **Update folders** in folder view) marks the old record inactive and removes it from the updated map and new searches. Stored paths, vectors, metadata, previews, and older tiles are not fully erased. |
| A file is renamed or moved within the scanned sources | Its new path is treated as a new catalogue entry. Image-map updating analyses it again; folder-only updating needs no AI. There is no automatic move detection or transfer of its previous identity or map position. |
| An entire configured source folder or drive is unavailable | Its existing entries are retained. The Activity log reports the unavailable source; reconnect it or restore its original path. Moving a whole configured source folder can also produce this situation. |
| A scan is cancelled or reports read errors | A source that was not completely scanned does not receive a full missing-file reconciliation. The application does not treat all unvisited files as deleted. |
| A file returns at its original path | Updating can reactivate its existing entry. If its size and modification time still match, stored features can be reused; otherwise it is processed again. |

There is currently no dedicated list of missing originals or consistent warning
icon on every affected image. Restoring the original path is the way to reconnect
an existing record; there is no relinking assistant. If a permanently moved
source would leave unwanted old entries, a new project can catalogue its new
location without carrying over those old paths.

Models are shared by revision in `%LOCALAPPDATA%\Bilderatlas\models`. Language
preferences and recent-project history also live under `%LOCALAPPDATA%\Bilderatlas`.
The earlier directory name is retained for compatibility. Use
`BILDERATLAS_MODEL_CACHE` to select another local model-cache location.

[Project disk space explained](docs/PRIVACY.en.md#how-much-disk-space-does-a-project-need).

### 8. Language and image formats

Select **Language / Sprache → English** or **Deutsch**, then restart. Translation
files are local; no translation service is contacted.

Supported formats include JPEG, PNG, WebP, AVIF, BMP, GIF, and TIFF. Animated and
multi-image files contribute one representation per file. HEIC/HEIF requires an
optional, user-installed decoder. **Help → HEIC support** links to its provider;
the application does not distribute or download a decoder. Example:

```powershell
.\.venv\Scripts\python.exe -m pip install pillow-heif
```

Restart and update afterwards. Without a decoder, new HEIC files are deferred.
Existing thumbnails remain usable; original-resolution access still requires the
decoder. Third-party packages retain their own licensing terms.

## Troubleshooting and limits

| Problem | What to check |
|---|---|
| Launcher cannot find Python | Complete installation in the repository root; `.venv` must exist there |
| Text search still unavailable | Use the interpreter shown in the setup dialog, install libraries, restart |
| Image/text model missing | Prepare that model explicitly; libraries and weights are separate |
| No compatible image features | Update the image map; folder-only imports do not yet have AI features |
| Older stored features | Update the image map to replace older colour features with AI; positions will change |
| GPU out of memory | Close other GPU applications or choose CPU only |
| First layout takes longer | Allow library initialisation/compilation; inspect progress and Activity log |
| Original unavailable | Connect the drive and check its saved source path; see [missing or moved photos](#deleted-moved-or-temporarily-unavailable-photos) |
| Missing HEIC images | Install an optional decoder, restart, update |
| Blank location map | Check internet access; local image browsing remains available |

Images above 64 megapixels are deferred with an error. RAW development,
HDR/16-bit inspection, and complete ICC colour management are not included;
the map uses 8-bit RGB. Old unreferenced thumbnail/reference files are not yet
cleaned up automatically.

## Privacy and licences

Image analysis, text encoding, and layout run locally. The application code has
no photo upload, cloud inference service, or analysis telemetry. Internet is used
for installation, explicitly requested model downloads, and the optional street
map.

Originals are read without modifying or copying the full files into the project.
The project stores recognisable previews and map tiles, full source paths,
768-number image vectors, and optionally capture times and GPS coordinates.
Projects and caches are not encrypted by the application. Public model weights,
language preferences, recent-project paths, and street-map tiles are stored
separately under `%LOCALAPPDATA%\Bilderatlas` by default.

[What is analysed, what the database contains, and every storage location](docs/PRIVACY.en.md) ·
[Feature vectors explained](docs/PRIVACY.en.md#what-do-feature-vectors-look-like).
Treat project folders as private photo data; they are not backups of the originals.

For confidential security reporting, see [SECURITY.md](SECURITY.md).

Application code: [MIT](LICENSE), © 2026 Thomas Naiser. Dependencies and model
weights retain their own licences. See [third-party notices](docs/THIRD_PARTY.md)
and [licensing evidence and limits](docs/THIRD_PARTY.md). A future bundled
Windows distribution needs its own review of the actual included components.

## Command line and development

PhotoSpaceViewer was developed predominantly with the help of generative AI.
Automated tests and manual functional checks accompany development.
The use of AI does not guarantee that the software is free of defects.

Run commands from the repository root:

```powershell
.\.venv\Scripts\photospaceviewer.exe setup-model
.\.venv\Scripts\photospaceviewer.exe gui --project "D:\PhotoProjects\Holiday"
.\.venv\Scripts\photospaceviewer.exe index --project "D:\PhotoProjects\Holiday" --source "D:\Photos"
.\.venv\Scripts\photospaceviewer.exe index --project "D:\PhotoProjects\Holiday"
.\.venv\Scripts\photospaceviewer.exe setup-text-model
.\.venv\Scripts\photospaceviewer.exe search --project "D:\PhotoProjects\Holiday" --query "dog in the snow" --limit 20
```

`--device cpu` selects the processor. `index --rebuild` explicitly permits a
complete rearrangement. Ctrl+C requests cancellation at the next checkpoint;
native library calls may need to finish first.

For development tests and package builds:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test,build]"
.\.venv\Scripts\python.exe -m pytest -q --basetemp .atlas-work/tests-local
.\.venv\Scripts\python.exe scripts/build_package.py
```

[Build details](docs/INSTALLATION.en.md) · [Architecture and sources](docs/RESEARCH.md) ·
[Development status and open validation](docs/PLAN.md)

## Documentation

For a compact project overview and direct Markdown sources, see the
[AI-agent documentation index](llms.txt).

| Start here | Contents |
|---|---|
| [English user manual](#user-manual) | Projects, views, image similarity search, semantic text search, metadata |
| [Deutsches README & Handbuch](README.de.md) | German installation guide and user manual |
| [Installation and package builds](docs/INSTALLATION.en.md) | CPU/GPU setup, optional extensions, development (English) |
| [Architecture and primary sources](docs/RESEARCH.md) | Image models, projection, map rendering, local processing (German) |
| [Development status](docs/PLAN.md) | Implemented features, validation results, known limits (German) |
| [Privacy and stored data](docs/PRIVACY.en.md) | Originals, analysis, feature vectors, database contents, storage locations (English) |
| [Licences and third-party software](docs/THIRD_PARTY.md) | Dependencies and licensing evidence (German) |
| [Security reporting](SECURITY.md) | How to report vulnerabilities confidentially (English) |

Package name: `photospaceviewer`; Python module: `atlas`. See
[pyproject.toml](pyproject.toml) for the version, dependencies, and command entry
points. Source entry points: [CLI](atlas/__main__.py),
[desktop interface](atlas/desktop.py), [import and layout pipeline](atlas/pipeline.py),
[project catalogue](atlas/catalog.py).
