# Contributing

Thank you for considering a contribution to Wallpaper Grid Splitter.

## Development Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Running Tests

```bash
python -m unittest discover
```

## Pull Request Guidelines

- Keep changes focused on one feature or fix.
- Include tests for detection, crop-boundary, export, or packaging behavior.
- Do not commit generated files such as `__pycache__`, `build`, `dist`, or test
  output images.
- Do not commit local `settings.json` files or machine-specific paths.
- Avoid changing the grid-detection or image-splitting algorithms unless the
  pull request fixes a verified bug and includes regression tests.

## Release Builds

Release packaging is handled through:

- `WallpaperGridSplitter.spec`
- `scripts/build_linux.sh`
- `scripts/build_windows.ps1`
- `packaging/inno/wallpaper-grid-splitter.iss`

Build outputs belong in `dist/` and should not be committed.
