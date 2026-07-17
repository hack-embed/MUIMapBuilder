# MUI Map Builder for Windows

Windows version of MUI Map Builder.

This version uses only the Python standard library. It can download/merge MUI map tiles and create a raw MBR + FAT32 `.img` file for balenaEtcher.

## Features

- Geoapify tile download
- Custom XYZ tile download, using `{z}`, `{x}`, `{y}`
- Local tile folder import
- Local-only image building
- Drag-to-select map area UI
- Optional Meshtastic official zoom 1-6 base map
- MUI-compatible tile layout:

```text
/maps/openstreetmap/z/x/y.png
```

- Raw `.img` writer:
  - MBR partition table
  - FAT32
  - partition starts at sector 2048
  - compatible with balenaEtcher-style SD card writing

## Run from source

1. Install Python 3.11 or newer:
   <https://www.python.org/downloads/windows/>
2. Double-click:

```text
run_windows_app.bat
```

## Build an EXE

On a Windows computer, double-click:

```text
build_windows_exe.bat
```

The output will be:

```text
dist\MUI Map Builder.exe
```

Note: the `.exe` must be built on Windows. PyInstaller does not reliably cross-build Windows executables from macOS.

## Recommended workflow

1. Choose an area:
   - drag the map under the blue selection box, or
   - enter north/south/east/west manually, or
   - enter center latitude/longitude + radius km and click `Apply`.
2. Choose zoom range.
3. Choose map source:
   - `Geoapify`
   - `Custom XYZ`
   - `Local tiles only`
4. Pick output `.img`.
5. Click `Build IMG`.
6. Flash the generated `.img` with balenaEtcher.

## Notes for Meshtastic MUI

Meshtastic MUI detects map styles under:

```text
/maps/<style>/z/x/y.png
```

This app writes the style as:

```text
/maps/openstreetmap
```

On the device, long-press the Map button if you need to choose the `openstreetmap` style.
