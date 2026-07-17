# Windows Guide

MUI Map Builder for Windows is a lightweight Python/Tkinter version. It keeps the same core workflow as the macOS version and writes raw MBR + FAT32 `.img` files.

## Requirements

- Windows 10 or Windows 11.
- Python 3.11 or newer if running from source.
- An SD card or microSD card.
- A card reader.
- Balena Etcher for flashing the generated `.img`.

## Run from source

Open the `windows` folder and double-click:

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
windows/dist/MUI Map Builder.exe
```

Note: build the `.exe` on Windows. PyInstaller does not reliably cross-build Windows executables from macOS.

## Basic workflow

1. Drag the map under the blue selection box, or enter bounds manually.
2. Choose zoom levels.
3. Choose a map source:
   - Geoapify;
   - Custom XYZ;
   - Local Tiles Only.
4. Pick an output `.img` path.
5. Click **Build IMG**.
6. Flash the generated image with Balena Etcher.

## Output structure

The generated image contains a MUI-compatible tile folder:

```text
/maps/openstreetmap/z/x/y.png
```

If the MUI device does not immediately show the map, long-press the Map button and select the `openstreetmap` style.

## Implementation notes

The Windows version intentionally avoids Electron and other large dependencies. It uses:

- Python standard library;
- Tkinter UI;
- a built-in raw MBR + FAT32 image writer.

The map selector is a lightweight Web Mercator selector. It provides drag and zoom selection, but it does not load a live basemap in the first Windows version.
