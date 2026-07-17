#!/usr/bin/env python3
import math
import os
import shutil
import struct
import time
import zlib

CENTER_LAT = 22.5772
CENTER_LON = 113.9222
RADIUS_METERS = 20_000.0
EARTH_RADIUS = 6_378_137.0
TILE_SIZE = 256
OUT_ROOT = "/tmp/mui-radar-fixed"
STYLE = "radar"
ZOOMS = range(13, 18)

# 8-bit indexed palette. Index 0 is background.
PALETTE = [
    (0, 4, 0),
    (0, 70, 24),
    (0, 120, 42),
    (0, 190, 70),
    (80, 255, 135),
    (160, 255, 190),
]


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def indexed_png(indices: bytearray) -> bytes:
    rows = bytearray()
    for y in range(TILE_SIZE):
        rows.append(0)  # PNG filter: none
        start = y * TILE_SIZE
        rows.extend(indices[start : start + TILE_SIZE])

    plte = bytearray()
    for r, g, b in PALETTE:
        plte.extend((r, g, b))
    while len(plte) < 256 * 3:
        plte.extend((0, 0, 0))

    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", TILE_SIZE, TILE_SIZE, 8, 3, 0, 0, 0))
        + png_chunk(b"PLTE", bytes(plte))
        + png_chunk(b"IDAT", zlib.compress(bytes(rows), level=9))
        + png_chunk(b"IEND", b"")
    )


def x_tile(lon: float, z: int) -> int:
    n = 1 << z
    return max(0, min(n - 1, math.floor((lon + 180.0) / 360.0 * n)))


def y_tile(lat: float, z: int) -> int:
    lat = max(-85.05112878, min(85.05112878, lat))
    latr = math.radians(lat)
    n = 1 << z
    return max(0, min(n - 1, math.floor((1.0 - math.asinh(math.tan(latr)) / math.pi) / 2.0 * n)))


def lon_to_global_pixel(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (1 << z) * TILE_SIZE


def lat_to_global_pixel(lat: float, z: int) -> float:
    lat = max(-85.05112878, min(85.05112878, lat))
    latr = math.radians(lat)
    return (1.0 - math.asinh(math.tan(latr)) / math.pi) / 2.0 * (1 << z) * TILE_SIZE


def lon_for_east_meters(east: float) -> float:
    return CENTER_LON + math.degrees(east / (EARTH_RADIUS * math.cos(math.radians(CENTER_LAT))))


def lat_for_north_meters(north: float) -> float:
    return CENTER_LAT + math.degrees(north / EARTH_RADIUS)


def lat_for_global_pixel(pixel_y: float, z: int) -> float:
    world = (1 << z) * TILE_SIZE
    n = math.pi - 2.0 * math.pi * pixel_y / world
    return math.degrees(math.atan(math.sinh(n)))


def bounds():
    lat_delta = math.degrees(RADIUS_METERS / EARTH_RADIUS)
    lon_delta = math.degrees(RADIUS_METERS / (EARTH_RADIUS * math.cos(math.radians(CENTER_LAT))))
    return (
        CENTER_LAT + lat_delta,
        CENTER_LAT - lat_delta,
        CENTER_LON + lon_delta,
        CENTER_LON - lon_delta,
    )


def draw_v(buf: bytearray, x: int, color: int, width: int):
    half = width // 2
    for xx in range(x - half, x + half + 1):
        if 0 <= xx < TILE_SIZE:
            for y in range(TILE_SIZE):
                buf[y * TILE_SIZE + xx] = max(buf[y * TILE_SIZE + xx], color)


def draw_h(buf: bytearray, y: int, color: int, width: int):
    half = width // 2
    for yy in range(y - half, y + half + 1):
        if 0 <= yy < TILE_SIZE:
            start = yy * TILE_SIZE
            for x in range(TILE_SIZE):
                i = start + x
                if color > buf[i]:
                    buf[i] = color


def grid_step_for_zoom(z: int) -> float:
    # z17 keeps the requested real 5m grid. Lower zooms use radar overview spacing,
    # otherwise sub-pixel 5m lines collapse into a solid green block.
    if z >= 16:
        return 5.0
    if z == 15:
        return 10.0
    if z == 14:
        return 50.0
    return 100.0


def draw_tile(z: int, x: int, y: int) -> bytes:
    buf = bytearray(TILE_SIZE * TILE_SIZE)
    left_px = x * TILE_SIZE
    top_px = y * TILE_SIZE
    right_px = left_px + TILE_SIZE - 1
    bottom_px = top_px + TILE_SIZE - 1

    lon_left = left_px / ((1 << z) * TILE_SIZE) * 360.0 - 180.0
    lon_right = right_px / ((1 << z) * TILE_SIZE) * 360.0 - 180.0
    east_left = math.radians(lon_left - CENTER_LON) * EARTH_RADIUS * math.cos(math.radians(CENTER_LAT))
    east_right = math.radians(lon_right - CENTER_LON) * EARTH_RADIUS * math.cos(math.radians(CENTER_LAT))

    lat_top = lat_for_global_pixel(top_px, z)
    lat_bottom = lat_for_global_pixel(bottom_px, z)
    north_top = math.radians(lat_top - CENTER_LAT) * EARTH_RADIUS
    north_bottom = math.radians(lat_bottom - CENTER_LAT) * EARTH_RADIUS

    step = grid_step_for_zoom(z)
    e = math.floor(min(east_left, east_right) / step) * step
    while e <= max(east_left, east_right) + step:
        local_x = round(lon_to_global_pixel(lon_for_east_meters(e), z) - left_px)
        idx = round(e / step)
        if abs(e) < 0.0001:
            color, width = 5, 3
        elif idx % 10 == 0:
            color, width = 4, 3
        elif idx % 5 == 0:
            color, width = 3, 1
        else:
            color, width = 2 if z >= 16 else 1, 1
        draw_v(buf, int(local_x), color, width)
        e += step

    n = math.floor(min(north_bottom, north_top) / step) * step
    while n <= max(north_bottom, north_top) + step:
        local_y = round(lat_to_global_pixel(lat_for_north_meters(n), z) - top_px)
        idx = round(n / step)
        if abs(n) < 0.0001:
            color, width = 5, 3
        elif idx % 10 == 0:
            color, width = 4, 3
        elif idx % 5 == 0:
            color, width = 3, 1
        else:
            color, width = 2 if z >= 16 else 1, 1
        draw_h(buf, int(local_y), color, width)
        n += step

    return indexed_png(buf)


def main():
    if os.path.exists(OUT_ROOT):
        shutil.rmtree(OUT_ROOT)

    north, south, east, west = bounds()
    total = 0
    ranges = []
    for z in ZOOMS:
        min_x, max_x = x_tile(west, z), x_tile(east, z)
        min_y, max_y = y_tile(north, z), y_tile(south, z)
        count = (max_x - min_x + 1) * (max_y - min_y + 1)
        total += count
        ranges.append((z, min_x, max_x, min_y, max_y, count))

    print(f"Output root: {OUT_ROOT}")
    print(f"Style path: /maps/{STYLE}/z/x/y.png")
    print(f"Bounds N/S/E/W: {north}, {south}, {east}, {west}")
    print(f"Total tiles: {total}")
    for item in ranges:
        print(f"z{item[0]}: x {item[1]}...{item[2]}, y {item[3]}...{item[4]}, tiles {item[5]}")

    done = 0
    start = time.time()
    for z, min_x, max_x, min_y, max_y, count in ranges:
        zroot = os.path.join(OUT_ROOT, "maps", STYLE, str(z))
        for x in range(min_x, max_x + 1):
            xroot = os.path.join(zroot, str(x))
            os.makedirs(xroot, exist_ok=True)
            for y in range(min_y, max_y + 1):
                with open(os.path.join(xroot, f"{y}.png"), "wb") as f:
                    f.write(draw_tile(z, x, y))
                done += 1
                if done == 1 or done % 500 == 0 or done == total:
                    elapsed = max(time.time() - start, 0.001)
                    print(f"Generated {done}/{total} ({done/total*100:.1f}%), {done/elapsed:.0f} tiles/s", flush=True)


if __name__ == "__main__":
    main()
