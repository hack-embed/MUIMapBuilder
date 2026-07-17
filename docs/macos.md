# macOS Guide

MUI Map Builder for macOS is the native SwiftUI version of the app.

![macOS app screenshot](images/usage-03.png)

## Requirements

- macOS 14 or newer.
- An SD card or microSD card.
- A card reader or hub.
- Balena Etcher for writing the generated `.img`.
- Optional: a Geoapify API key or a custom XYZ tile source.

## Basic workflow

1. Open **MUI Map Builder**.
2. Move and zoom the map so the blue dashed box covers your target area.
3. Choose the minimum and maximum zoom levels.
4. Keep **Include global zoom 1–6 base map** enabled unless you know you do not need it.
5. Choose a map source:
   - Geoapify;
   - Custom XYZ;
   - Local Tiles Only.
6. Click **Download & Build IMG**.
7. Save the `.img`.
8. Flash it to the SD card with Balena Etcher.
9. Insert the SD card into the MUI device.

## Recommended zoom levels

| Scenario | Recommended zoom |
| --- | --- |
| Global/base view | 1–6 |
| Province/state overview | 7–9 |
| Whole city | 7–13 |
| Common urban area | 7–15 |
| Small detailed area | 7–16 |

Higher zoom levels grow quickly. Each additional zoom level can add up to about four times more tiles.

## Map sources

### Geoapify

Use this when the user does not already have tile files.

![Geoapify entry in app](images/usage-05.png)

Steps:

1. Choose **Geoapify**.
2. Paste your Geoapify API key.
3. Check the estimated request count.
4. Build the image.

### Custom XYZ

Use this for self-hosted or licensed tile services.

The template must contain:

```text
{z}
{x}
{y}
```

Example:

```text
https://example.com/tiles/{z}/{x}/{y}.png
```

### Local tiles

The app accepts these folder layouts:

```text
maps/style/z/x/y.png
style/z/x/y.png
z/x/y.png
```

Local tiles are merged first. If Geoapify or Custom XYZ is also selected, the app downloads only missing tiles.

## Build the macOS app

```bash
cd /path/to/MUIMapBuilder
./build-app.sh
```

The output is:

```text
dist/MUI Map Builder.app
```

The current build script creates a Universal app for Apple Silicon and Intel Macs. It uses ad-hoc signing. For public distribution without Gatekeeper warnings, sign and notarize with an Apple Developer ID.

## Verify core functionality

```bash
./verify-core.sh
```

The verification script checks:

- tile math;
- local tile merging;
- MBR + FAT32 image generation.
