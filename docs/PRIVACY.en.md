# Privacy and stored data

**Language / Sprache: English · [Deutsch — Datenschutz und gespeicherte Daten](PRIVACY.md)**

PhotoSpaceViewer processes photos and search text locally. The application has
no photo upload, cloud inference service, or analysis telemetry. It does create
additional files containing private image content and metadata.
**A project folder is neither an anonymised dataset nor a photo backup.**
This description covers version 0.1.0 and normal application workflows.

## What happens to original photos?

- Selected photo folders are scanned recursively. The application identifies
  supported image files and reads them for processing.
- Originals are not overwritten, renamed, moved, or deleted. EXIF data and
  embedded descriptions are not written back to them.
- Original files are not copied in full into the project. Import, EXIF display,
  and deep zoom read them again at their stored source paths.
- **Open original** hands the file to the Windows default application.
  That external application determines what it subsequently saves or transmits.
- Source and project folders must be separate and cannot contain one another.
  Import skips symbolic links and Windows reparse points.

Read errors are recorded per image and do not stop the whole import. Opening
and reading files can affect operating-system features such as access times
or external backup software; PhotoSpaceViewer does not write image changes
into the originals.

## What is analysed?

| Processing | Data read and result |
|---|---|
| Inventory and changes | Full file path, file size, and modification time. Preparation also calculates a SHA-256 checksum over the original file. This is not encryption. |
| Image preparation | The file is decoded, EXIF orientation is applied, and an RGB representation is created. Transparency is placed on a dark background. The complete decoded image may temporarily be in memory. |
| Preview | A separate JPEG thumbnail of at most 256 × 256 pixels is saved, preserving aspect ratio. |
| AI image features | A working copy of at most 512 × 512 pixels passes through SigLIP 2 preprocessing: resizing, centre cropping to 224 × 224, and normalisation. The model produces an image vector. It runs locally for inference and is not further trained on users' photos. |
| Map layout | Stored image vectors are processed into two-dimensional positions. Folder view uses the folder hierarchy and image counts without AI inference. |
| Capture time | The date filter or enabled time influence caches EXIF `DateTimeOriginal` in the project. File dates are not substitutes and no time-zone conversion is applied. |
| Capture location | Enabled location influence caches GPS latitude and longitude in the project. Only displaying the street map needs an external map service. |
| EXIF display | On request, other available metadata is read and displayed, such as camera model, author, serial numbers, or comments. A complete EXIF dump is not stored in the project catalogue. |
| Text search | The entered phrase is converted locally into a text vector and compared with stored image vectors. Image search uses the stored vector of the selected example image. |

There is no separate face-recognition, person-identification, or OCR pipeline,
automatic keyword tagging, or generated image description. Faces and visible
text can still influence AI features as part of the image content.

### What do feature vectors look like?

The current image model produces **768 numbers per image**. This schematic,
shortened example does not come from a user's photo:

```text
[0.012, -0.043, 0.008, ..., 0.027]  # 768 numbers in total
```

The numbers jointly describe image content. An individual position cannot
reliably be read as “dog”, “red”, or another fixed property. Vectors are
normalised to length 1; search compares their directions using cosine
similarity. A high search score is not a probability.

The vector is stored in `atlas.sqlite` as a binary `float32` block in
`images.vector`: **768 × 4 = 3,072 bytes per analysed image**, excluding
database, index, and other storage overhead. The model identifier and
preprocessing are recorded separately in the model key. A vector is neither
a JPEG copy nor encryption or guaranteed anonymisation. It enables content
comparisons and should be treated as a sensitive image derivative. Dates and
GPS are stored separately; they do not change the 768 stored image features
used for image and text search.

## What is in the project directory?

Some files are created only when the corresponding view or feature is used.

| File or folder | Contents |
|---|---|
| `atlas.sqlite` | Project catalogue with file references, image features, selected metadata, map positions, and settings; see below. Original image files are not included as BLOBs. |
| `atlas.sqlite-wal`, `atlas.sqlite-shm` | Temporary SQLite companion files for transactions and concurrent access. In particular, the WAL can contain data not yet incorporated into the main file. |
| `thumbs/<SHA-256>.jpg` | Recognisable JPEG previews of at most 256 × 256 pixels. |
| `tiles/*.png` | Rendered map regions for different views, zoom levels, and filters. Deep-zoom tiles can contain details from original pixels. The cache has a default payload budget of 256 MiB with periodic pruning. |
| `preview-colors.sqlite` | Average RGB colour keyed by thumbnail checksum, used for distant overview rendering. |
| `reference-*.npz` | Numeric projection references: reduced features of selected reference images, image IDs, coordinates, and PCA parameters. Metadata weighting can also include derived capture-time/GPS values and their parameters. |
| `import.lock` and temporary working files | A lock against concurrent project changes and intermediate files during writes. A crash may leave remnants. |
| `models/` in older projects | Public model weights previously stored there. They may remain in the old project after adoption into the shared cache. |

### How much disk space does a project need?

There is no fixed percentage of the original photo size. Storage depends on
image count, content, original format, and which zoom levels have been viewed.
Small or already highly compressed originals can have a larger relative project
footprint than large original files.

| Component | Storage requirement |
|---|---|
| JPEG thumbnail | At most 256 × 256 pixels, JPEG quality 85. Actual file size depends on image content; there is no fixed byte size per thumbnail. |
| Image vector | Exactly 3,072 bytes per AI-analysed image, excluding database overhead. For 100,000 images this is about 293 MiB for vectors alone. Folder-only imports do not yet produce AI vectors. |
| Photo-map tiles | A default payload budget of 256 MiB for the whole project, not per image or view. Pruning runs periodically; this is not a hard limit for the whole project directory or every intermediate state. |
| Catalogue, colour cache, and references | Additional space depending on image/folder counts, metadata, settings, and reference generations. SQLite indexes and temporary transaction files also take space. |

**An arithmetic example, not a measurement:** for a 3 MB original and an assumed
20 KB JPEG thumbnail, the thumbnail takes about **0.7%** of the original size.
Add 3,072 bytes for its vector and a share of other project data. Here KB means
1,000 bytes and MB means 1,000,000 bytes. For 100,000 such assumed thumbnails,
`thumbs/` would take 2 GB, plus vectors, tiles, database, and references.
This establishes neither a typical compression ratio nor import performance
with 100,000 photos.

For a real collection, use the actual size of its project folder. Some unused
thumbnails and old references currently remain. Model weights and the separate
street-map cache additionally occupy space
[outside the project](#what-is-stored-outside-the-project).

### What is in the database?

| Table or table family | Stored information |
|---|---|
| `roots` | Absolute paths of selected photo root folders. |
| `images` | Stable image ID `id`, full `path` including filename, file `size`, modification time `mtime`, SHA-256 `digest`, width/height, relative thumbnail path `thumb`, model key `model`, vector BLOB `vector`, grid position `x/y`, error text, and import state `active/seen`. Error text can contain private paths. |
| `image_dates` | Read capture time, associated image ID, file state, reader version, error text, and source label. |
| `image_locations` | Read GPS latitude and longitude, image ID, file state, reader version, and error text. |
| `projection_points`, `free_positions`, `folder_positions` | Unrounded projection points and separate positions or image rectangles for the views. |
| `folders` | Folder paths, display labels, hierarchy depth, image counts, and folder-view regions. |
| `bounds`, `free_bounds`, `folder_bounds`, `folder_regions` | Spatial indexes for visible images and folder regions; SQLite creates additional internal tables for them. |
| `meta` | Project/model state, projection method, random seed, parameters and library versions, reference filename, map revisions, map settings, last view, and date filter. Also summaries of the last imports with counts, timings, and possible error messages. |

Search phrases, text vectors, and numeric search scores are not written to the
project catalogue. The result list stays in the window; the local search filter
keeps at most four score sets with image IDs and scores in RAM.
**Rendered filtered map tiles can nevertheless remain in `tiles/`.** They do
not store the search phrase but can show parts of a matching image set.

## What is stored outside the project?

The default Windows locations are below. `%LOCALAPPDATA%` is the local application
data directory of the signed-in Windows user. The earlier name `Bilderatlas`
is retained for compatibility.

| Location | Contents and lifetime |
|---|---|
| `%LOCALAPPDATA%\Bilderatlas\models` | Shared cache of public image/text model weights, tokenizers, configurations, and download bookkeeping. PhotoSpaceViewer does not store user photos, image vectors, or search text there. `BILDERATLAS_MODEL_CACHE` can select a different path. |
| `%LOCALAPPDATA%\Bilderatlas\settings.json` | Saved language preference. |
| `%LOCALAPPDATA%\Bilderatlas\recent-projects.ini` | Up to twelve recently opened project paths. **Open → Clear list** removes this history, not projects. |
| `%LOCALAPPDATA%\Bilderatlas\map-cache\tiles.sqlite` | Separate cache for the optional street map, with a default payload budget of 256 MiB. Contains map images, tile keys, and HTTP cache information, not photos. It can reveal information about viewed places. |
| Program folder, `.venv`, possibly `.atlas-work/`, and package-manager caches | Application, Python libraries, prepared browser files, and provider archives. Development/build artifacts are separate from photo projects; package managers and libraries may maintain their own configuration-dependent caches. |
| RAM and GPU memory | Decoded images, bounded image caches, loaded models, search phrases, text vectors, search scores, and displayed EXIF information. The embedded browser profile is ephemeral; the photo map does not create a persistent browser profile. |

The Activity log is a bounded list in the window, not a dedicated persistent
log file. Error text and import reports may still be in the project catalogue.
Command-line output or redirected console logs can contain paths and search
results. **Copy image path** and the EXIF copy function write to the system
clipboard on user action.

Windows, drivers, and external software can also create page files, crash dumps,
clipboard histories, backups, or synchronised copies. The application does not
guarantee processing or deletion without traces.

## What remains after removal or disabling a feature?

The user manual explains [missing originals, visual feedback, and moved files](../README.md#deleted-moved-or-temporarily-unavailable-photos),
including disconnected drives. The inactivation behaviour below applies after
a complete scan of an available source, including a drive root such as `D:\`.
If a source is entirely disconnected or unreadable, its existing entries are retained.

- If an original is missing during a complete update, its record is initially
  hidden using `active=0`. This does not fully erase existing paths, vectors,
  metadata, previews, and map tiles.
- Setting time/location influence to **0** does not remove previously read
  metadata. Older reference files and unused previews are currently not fully
  cleaned up automatically. Tile pruning does not erase all data about an image.
- After closing the application, you can delete your project folder without
  deleting original photos. The model cache, project history, and street-map
  cache are separate and remain. This is not secure erasure from storage,
  backups, or synchronised copies.
- To back up a project, close the application and copy the whole project
  directory. Back up original photos separately; a project does not replace them.

**PhotoSpaceViewer does not encrypt project files or caches.** Access protection
relies on the operating system, file permissions, and storage location. Even
without original files, projects contain recognisable image content and private
metadata. Do not publish them in repositories or casually place them in shared
or synchronised folders.

## Network boundaries

- The photo server binds only to `127.0.0.1`, using a random port and session
  token. It provides read-only GET endpoints for the embedded viewer. Native
  image actions use the local Qt WebChannel.
- The viewer blocks browser resources outside its exact local URL prefix.
  Content Security Policy further restricts scripts and connections.
  OpenSeadragon and Leaflet are downloaded at package build time with fixed
  versions and SHA-256 verification, then served as local package files.
  Qt WebChannel is supplied by the separately installed Qt package. The
  running viewer needs no CDN; package builds do not read private photo sources.
- Image-model lookup uses `local_files_only=True`. Only explicit model setup
  can download the pinned public weights from Hugging Face. The application
  disables Hugging Face telemetry by default before importing the SDK.
  No photos or photo paths are included in model-download requests.
- Text weights and tokenizer files also need explicit preparation. Installing
  the pip extra, launching, changing projects, and searching do not implicitly
  download models. Tokenizers load from a local revision-bound snapshot with
  `trust_remote_code=False`. Search text is encoded locally without a search
  or translation API.
- Python package installation contacts package sources. Once models are prepared,
  import, image inference, search, and the photo map work offline. GPU processing
  is local. Local filter requests contain a temporary score-set ID and threshold,
  not the search phrase.

### Optional street map

**Map (Internet)** is offered only for valid GPS coordinates and opens a separate
window. Its browser also communicates only with its own loopback server.
A bounded native fetcher obtains requested HTTPS tiles from the configured map
provider and rejects redirects. No photos, filenames, or photo paths are sent.
The referrer contains only the local server origin, not the session token or
private URL paths. There is no place-name lookup and no cookies are sent to the
map provider.

The provider sees your IP address and the geographic regions identified by tile
addresses. Internet use is labelled before opening the map and explained in its
window. Offline use of the photo collection remains available.

The separate map cache respects HTTP lifetimes, `no-store`, ETag, and modification
dates. Without a usable lifetime it uses the default provider's seven-day
fallback. There is no prefetching or bulk-download feature.

## Documentation images and validation scope

Public README screenshots were explicitly provided for documentation. They also
show real photos; local paths in the settings screenshot were covered with
opaque backgrounds. The application does not automatically create or publish
such screenshots. See [provenance and edits](images/README.md).

This description was checked against the database schema, import pipeline,
image preprocessing, tile renderer, and storage functions. Existing checks cover
offline import with Python sockets blocked, unchanged originals, browser URL
filtering, and the boundaries of the local server and street map. Actual
SigLIP 2 inference without internet access after model preparation was checked
in earlier validations. This is not a complete security audit of all dependencies
or the operating system.

Source entry points: [import](../atlas/pipeline.py), [catalogue](../atlas/catalog.py),
[image preparation](../atlas/imaging.py), [image model](../atlas/embedding.py),
[text search](../atlas/text_search.py), [projection references](../atlas/layout.py),
[tiles](../atlas/tiles.py), [metadata](../atlas/map_metadata.py).
Please [report security issues confidentially](../SECURITY.md).
[Licences and third-party software](THIRD_PARTY.md).
