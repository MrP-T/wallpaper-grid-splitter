# Wallpaper Grid Splitter – Automatic Wallpaper Collage Detector

Wallpaper Grid Splitter is a desktop application written in Python that
automatically detects and splits wallpaper collage images into individual
wallpaper panels.

Unlike traditional image splitters, Wallpaper Grid Splitter analyses the image,
detects the grid layout automatically, measures divider widths, and crops each
wallpaper panel without requiring the user to manually specify the grid.

## Features

| Feature | Status |
| --- | --- |
| Drag and drop image support | Supported |
| Browse for image | Supported |
| Live image preview | Supported |
| Automatic grid detection | Supported |
| Manual grid selection | Supported |
| Automatic divider detection | Supported |
| Automatic divider width measurement | Supported |
| Automatic divider removal | Supported |
| Pixel-accurate cropping | Supported |
| Output folder selection | Supported |
| PNG image export | Supported |
| Detection confidence reporting | Supported |
| Divider trimming | Supported |
| Manual override when automatic detection is disabled | Supported |

## Supported Grid Layouts

| Layout | Panels |
| --- | ---: |
| 2x2 | 4 |
| 2x3 | 6 |
| 3x2 | 6 |
| 3x3 | 9 |
| 4x4 | 16 |

## Detection Process

Wallpaper Grid Splitter runs detection against the full-resolution source image
before exporting any panels.

1. Load image.
2. Analyse the full-resolution image.
3. Detect horizontal divider bands.
4. Detect vertical divider bands.
5. Determine grid dimensions.
6. Measure divider thickness.
7. Calculate crop boundaries.
8. Remove divider lines.
9. Export each wallpaper panel.

## Illustrative Detection Output

The following is an illustrative release-style summary. The current application
shows saved file counts, output location, tile dimensions, detected grid text,
and detection confidence/review messages in the GUI.

```text
Wallpaper Grid Splitter v2.0

Grid detected : 4 × 4
Images created : 16
Divider width : 2 px
Detection confidence : 98%
Completed successfully
```

## Why This Project Is Different

Most image splitters require the user to manually specify the number of rows and
columns. Wallpaper Grid Splitter automatically analyses the image and determines
the correct grid layout before splitting.

The application detects divider bands rather than relying on a single centre
line, so it can remove 1-pixel, 2-pixel, 3-pixel, and wider divider lines while
preserving the outside edges of the original image.

## Choosing a Processing Mode

| Mode | When it is useful | Important behaviour |
| --- | --- | --- |
| Automatic single-image detection | A collage has visible divider bands and the grid layout is unknown | The preview provides an opportunity to review low-confidence detection before export. |
| Manual grid selection | The grid is known, or automatic detection needs a fallback | Select the appropriate grid size and optional divider trimming. |
| Batch folder splitting | Multiple source images need processing | Low-confidence automatic detections are skipped for review rather than silently exporting uncertain crops. |

This distinction helps users decide when the convenience of automatic detection is suitable and when manual confirmation is preferable.

## Requirements

| Requirement | Version |
| --- | --- |
| Python | 3.11+ |
| Pillow | See `requirements.txt` |
| Tkinter | Included with many Python distributions |
| tkinterdnd2 | See `requirements.txt` |

On some Linux distributions, Tkinter is packaged separately from Python and may
need to be installed with the system package manager.

## Installation

Clone the repository:

```bash
git clone https://github.com/PTrimbyDev/wallpaper-grid-splitter.git
cd wallpaper-grid-splitter
```

Create and activate a virtual environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Standalone Desktop Builds

Wallpaper Grid Splitter can be packaged as standalone desktop software with
PyInstaller. The generated application does not require Python to be installed
on the end user's machine.

Build outputs are written to `dist/`.

### Build Requirements

| Tool | Purpose |
| --- | --- |
| PyInstaller | Creates standalone desktop executables |
| Pillow | Image loading, preview, and export |
| Tkinter | Native desktop UI |
| tkinterdnd2 | Drag-and-drop support |
| Inno Setup | Optional Windows installer |
| appimagetool | Optional Linux AppImage creation |

Install build dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
```

### Linux Executable

Run the Linux build script:

```bash
./scripts/build_linux.sh
```

The script creates `.venv` if needed, installs `requirements-build.txt`, removes
old `build/` and `dist/` output, and runs PyInstaller.

To force a specific Python interpreter:

```bash
PYTHON_BIN=python3.11 ./scripts/build_linux.sh
```

The standalone executable is created at:

```text
dist/Wallpaper Grid Splitter
```

The script also prepares an AppImage staging directory at:

```text
dist/appimage/WallpaperGridSplitter.AppDir
```

If `appimagetool` is installed, create an AppImage with:

```bash
appimagetool dist/appimage/WallpaperGridSplitter.AppDir \
  dist/WallpaperGridSplitter-2.0-x86_64.AppImage
```

### Windows Executable

Run the Windows build script from PowerShell:

```powershell
.\scripts\build_windows.ps1
```

The standalone executable is created at:

```text
dist\Wallpaper Grid Splitter.exe
```

The PyInstaller configuration uses GUI mode, so no terminal window opens when
the application starts.

### Windows Installer

The repository includes an Inno Setup script for installer preparation:

```text
packaging\inno\wallpaper-grid-splitter.iss
```

After creating the Windows executable, install Inno Setup and run:

```powershell
iscc packaging\inno\wallpaper-grid-splitter.iss
```

The installer output is written to:

```text
dist\installer\
```

### Packaging Notes

- Application name: `Wallpaper Grid Splitter`
- Version: `2.0`
- PyInstaller spec: `WallpaperGridSplitter.spec`
- Icon assets: `assets/`
- Add `assets/icon.ico` before final Windows release builds.
- Add `assets/icon.png` before final Linux release builds.
- Keep `assets/icon.svg` as the source/scalable icon.
- Drag-and-drop support is preserved by bundling the `tkinterdnd2` package data.
- Pillow image plugins are collected through the PyInstaller spec.
- If a platform icon file is missing, the build output warns instead of silently
  pretending a release icon was used.
- Development folders and temporary outputs such as `.venv`, `__pycache__`,
  `.idea`, `exports`, `output`, and `tmp` are excluded from source control and
  are not intentionally bundled.
- Run final package builds on the target operating system before publishing
  release binaries.

## Quick Start

Start the application:

```bash
python main.py
```

Basic workflow:

1. Drag an image into the preview area, or click **Browse Image**.
2. Enable **Detect grid automatically**.
3. Review the detected grid and preview lines.
4. Click **Choose Output Folder**.
5. Click **Split Image**.
6. Review the completion message and exported PNG files.

Manual workflow:

1. Disable **Detect grid automatically**.
2. Select a grid preset, such as `3x3` or `4x4`.
3. Choose an output folder.
4. Split the image.

When automatic detection confidence is low, the application shows the possible
grid in the preview and asks for confirmation before exporting.

## Usage Notes

| Control | Purpose |
| --- | --- |
| **Browse Image** | Select a single collage image. |
| **Detect grid automatically** | Analyse divider bands and infer the grid. |
| **Grid size** | Manual fallback when automatic detection is disabled. |
| **Trim divider borders** | Remove thin divider pixels during manual splits. |
| **Choose Output Folder** | Select where exported PNG files are written. |
| **Split Image** | Export the selected image into wallpaper panels. |
| **Split Folder** | Process supported images in the selected folder. |

## Output

Wallpaper Grid Splitter exports numbered PNG files:

```text
output/
├── wallpaper_01.png
├── wallpaper_02.png
├── wallpaper_03.png
└── wallpaper_04.png
```

Each output tile is cropped from the original image. The application does not
stretch or resample wallpaper panels during splitting.

## Screenshots

### Main Window

> Screenshot placeholder: application window with an image loaded and automatic
> grid detection enabled.

### Detection Preview

> Screenshot placeholder: preview showing detected divider band edges.

### Export Result

> Screenshot placeholder: successful split message showing grid, tile count,
> divider width, and confidence.

## Troubleshooting

| Problem | Recommended Action |
| --- | --- |
| Drag and drop is unavailable | Install dependencies with `python -m pip install -r requirements.txt`. The app still supports **Browse Image** without drag and drop. |
| Automatic detection reports low confidence | Review the preview lines. Confirm if they are correct, or disable automatic detection and choose the grid manually. |
| Batch automatic detection skips an image | Open that image individually, review the detected lines, or use manual grid selection. Low-confidence batch detections are skipped to avoid silently exporting incorrect crops. |
| Tkinter is missing on Linux | Install the distribution Tk package, often named `python3-tk` or similar. |
| Windows build uses a default icon | Add `assets/icon.ico` before running the Windows build script. |
| Linux AppImage staging uses the SVG icon | Add `assets/icon.png` before final Linux release packaging. |
| Output files are not created | Confirm that an output folder is selected and writable. |

## Frequently Asked Questions

### Does the app require Python after packaging?

No. PyInstaller builds are standalone desktop executables and do not require
Python to be installed on the end user's machine.

### Can I disable automatic detection?

Yes. Disable **Detect grid automatically** and select a supported grid layout
manually.

### Does the app stretch or resize wallpaper panels?

No. Exported panels are cropped from the original image. The splitter does not
stretch or resample panels during export.

### Why are low-confidence batch images skipped?

Batch processing has no per-image confirmation step. Low-confidence automatic
detections are skipped and included in the final review report so incorrect
crops are not silently exported.

### Where are settings stored?

Settings are stored in the operating-system user configuration directory. Local
`settings.json` files are ignored and should not be committed.

## Future Roadmap

- [x] Batch folder processing
- [x] PyInstaller standalone executable configuration
- [x] Linux build script
- [x] AppImage staging preparation
- [x] Windows build script
- [x] Inno Setup installer preparation
- [ ] Drag-to-adjust crop lines
- [ ] Zoomable preview
- [ ] Additional image formats
- [ ] User preferences
- [ ] Signed Windows release installer
- [ ] Final Linux AppImage release artifact
- [ ] macOS build

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full
development guide.

## License

This project is released under the MIT License. See [LICENSE](LICENSE) for
details.

## Release Notes

See [CHANGELOG.md](CHANGELOG.md) for Version 2.0 release notes.
