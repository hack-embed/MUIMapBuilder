# MUI Map Builder

![MUI Map Builder icon](docs/images/usage-01.png)

MUI Map Builder helps Meshtastic Device UI / MUI users create SD-card-ready offline map images. It downloads or imports XYZ map tiles, places them in the MUI-compatible folder structure, and builds a raw `.img` file that can be flashed with Balena Etcher.

## Documentation

Choose the guide for your platform:

| Platform | Guide | What it covers |
| --- | --- | --- |
| macOS | [macOS Guide](docs/macos.md) | Native SwiftUI app, map selection, app build/package notes |
| Windows | [Windows Guide](docs/windows.md) | Python/Tkinter version, drag-map selector, `.exe` build script |
| Chinese full manual | [MUI 一键化烧录 / 用户手册](docs/UserManual.zh-CN.md) | End-to-end SD card workflow, three tile import methods, Etcher flashing |

## What problem does it solve?

Meshtastic MUI reads raster map tiles from an SD card. The required folder layout is simple but easy to get wrong:

```text
/maps/<style>/<z>/<x>/<y>.png
```

For example:

```text
/maps/openstreetmap/12/3421/1677.png
```

This project automates the annoying parts:

- selecting a map region;
- estimating tile count and image size;
- downloading tiles from Geoapify or a custom XYZ provider;
- importing existing local tile folders;
- optionally adding the official Meshtastic global zoom 1–6 base map;
- building a raw MBR + FAT32 `.img` for Balena Etcher.

![macOS app screenshot](docs/images/usage-03.png)

## Supported tile sources

1. **Geoapify**
   - Recommended for normal users.
   - Requires your own Geoapify API key.

2. **Custom XYZ**
   - For self-hosted or licensed tile servers.
   - The URL must contain `{z}`, `{x}`, and `{y}`.

3. **Local tiles only**
   - For existing tile packages.
   - Supported structures:

```text
maps/style/z/x/y.png
style/z/x/y.png
z/x/y.png
```

Important: do not bulk-download from the public OpenStreetMap tile server. Use a provider that allows offline caching/downloads, a paid/free API within its terms, or your own tile server.

## Flashing the generated IMG

Use [Balena Etcher](https://etcher.balena.io/) or another raw-image writer:

![Balena Etcher screenshot](docs/images/usage-02.png)

1. Select the generated `.img`.
2. Select the SD card.
3. Flash.
4. Insert the SD card into the MUI device.
5. If needed, long-press the Map button on the device and choose the `openstreetmap` style.

## Repository layout

```text
.
├── Sources/                  # macOS SwiftUI app source
├── Assets/                   # app icon sources
├── windows/                  # Windows Python/Tkinter app and .exe build script
├── docs/
│   ├── images/               # local documentation images
│   ├── macos.md              # macOS guide
│   ├── windows.md            # Windows guide
│   └── UserManual.zh-CN.md   # full Chinese user manual
├── tools/                    # one-off map/grid generation utilities
├── build-app.sh              # macOS app bundle build script
└── verify-core.sh            # core verification script
```

## License and attribution

Map data and tile styles are subject to the license and terms of the provider you use. The user is responsible for complying with tile provider limits, caching rules, and attribution requirements.

Meshtastic official base map starter kit is provided by the Meshtastic Device UI project.
