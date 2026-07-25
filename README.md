# Wallpaper Grid Splitter

Wallpaper Grid Splitter is a Python 3 desktop application for splitting PNG and
JPG wallpaper images into numbered PNG sections.

## Features

- Drag and drop PNG, JPG, and JPEG images
- Drag and drop a folder of collage images for batch processing
- Browse button for selecting an image manually
- Folder picker for selecting many collage images at once
- Image preview with grid lines
- Grid presets: 2 x 2, 3 x 2, 3 x 3, and 4 x 4
- Automatic thin white divider-border trimming between collage panels
- Output folder picker
- Lossless PNG output files
- Error messages for unsupported files, invalid images, missing output folders,
  and images smaller than the selected grid

## Install

Create and activate a virtual environment if you want to keep dependencies local:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the required packages:

```bash
python3 -m pip install -r requirements.txt
```

Tkinter is included with many Python installations. On some Linux systems, it is
packaged separately and may need to be installed through the system package
manager.

## Run

```bash
python3 main.py
```

## Use

1. Drag a PNG/JPG image onto the preview area, or click **Browse Image**.
2. Choose a grid size from the dropdown.
3. Leave **Trim divider borders** enabled to remove thin white lines between
   collage panels, or disable it to keep exact equal-size crops.
4. Click **Choose Output Folder**.
5. Click **Split Image**.

## Batch Folder Processing

1. Click **Choose Image Folder**, or drag a folder onto the app.
2. Choose the grid size that applies to the collage images in that folder.
3. Leave **Trim divider borders** enabled if the collage images have thin white
   divider lines between panels.
4. Click **Choose Output Folder**.
5. Click **Split Folder**.

The app processes PNG, JPG, and JPEG files directly inside the selected folder.
Each source image gets its own output subfolder:

```text
output/
├── collage-one/
│   ├── collage-one_01.png
│   └── collage-one_02.png
└── collage-two/
    ├── collage-two_01.png
    └── collage-two_02.png
```

Images that cannot be opened or cannot be divided evenly by the selected grid
are skipped and shown in the completion summary.

The app saves files named like:

```text
wallpaper_01.png
wallpaper_02.png
wallpaper_03.png
```

The image width and height do not need to divide evenly by the selected grid.
The app calculates integer tile boundaries and puts any extra pixels into the
final column and final row, so the untrimmed output tiles cover the full original
image without cropping or stretching.

When **Trim divider borders** is enabled, the app checks only the tile sides that
touch internal grid boundaries and removes thin near-white divider pixels before
saving. The original image is still split at full resolution, and outside edges
of the overall image are preserved.

## Saved Settings

When the app closes, it remembers the selected rows, columns, and output folder
in `settings.json`. The next time the app opens, those values are restored if
the saved output folder still exists.
