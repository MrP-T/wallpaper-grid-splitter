$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt

if (-not (Test-Path "assets\icon.ico")) {
    Write-Warning @(
        "assets\icon.ico is missing; PyInstaller may use its default icon.",
        "Add assets\icon.ico before final Windows release packaging."
    ) -join " "
}

pyinstaller --clean --noconfirm WallpaperGridSplitter.spec

Write-Host "Standalone executable created at: dist\Wallpaper Grid Splitter.exe"
Write-Host "Inno Setup script: packaging\inno\wallpaper-grid-splitter.iss"
Write-Host "To build the installer, install Inno Setup and run:"
Write-Host '  iscc packaging\inno\wallpaper-grid-splitter.iss'
