#!/usr/bin/env python3
"""
MUI Map Builder for Windows.

Standard-library implementation:
- Geo bounds / tile math
- Geoapify, custom XYZ, local-only tile workflows
- Optional Meshtastic official zoom 1-6 base map
- Raw MBR + FAT32 .img writer for balenaEtcher
- Tkinter UI on Windows
"""

from __future__ import annotations

import concurrent.futures
import dataclasses
import math
import os
import queue
import shutil
import struct
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Iterable


APP_NAME = "MUI Map Builder"
USER_AGENT = "MUIMapBuilder/1.0 (Windows; offline map builder)"
BASE_MAP_URL = "https://raw.githubusercontent.com/meshtastic/device-ui/master/maps/osm.zip"
STYLE_NAME = "openstreetmap"


@dataclasses.dataclass(frozen=True)
class GeoBounds:
    north: float
    south: float
    east: float
    west: float


@dataclasses.dataclass(frozen=True)
class TileCoordinate:
    z: int
    x: int
    y: int


def clamp_latitude(latitude: float) -> float:
    return min(85.05112878, max(-85.05112878, latitude))


def x_tile(longitude: float, zoom: int) -> int:
    n = 1 << zoom
    raw = math.floor((longitude + 180.0) / 360.0 * n)
    return min(n - 1, max(0, raw))


def y_tile(latitude: float, zoom: int) -> int:
    lat = math.radians(clamp_latitude(latitude))
    n = 1 << zoom
    raw = math.floor((1.0 - math.asinh(math.tan(lat)) / math.pi) / 2.0 * n)
    return min(n - 1, max(0, raw))


def tile_ranges(bounds: GeoBounds, zoom: int) -> list[tuple[range, range]]:
    min_y = y_tile(bounds.north, zoom)
    max_y = y_tile(bounds.south, zoom)
    y_range = range(min(min_y, max_y), max(min_y, max_y) + 1)
    west_x = x_tile(bounds.west, zoom)
    east_x = x_tile(bounds.east, zoom)
    if bounds.west <= bounds.east:
        return [(range(min(west_x, east_x), max(west_x, east_x) + 1), y_range)]
    max_index = (1 << zoom) - 1
    return [(range(west_x, max_index + 1), y_range), (range(0, east_x + 1), y_range)]


def coordinates(bounds: GeoBounds, min_zoom: int, max_zoom: int) -> list[TileCoordinate]:
    result: list[TileCoordinate] = []
    for z in range(min_zoom, max_zoom + 1):
        for xs, ys in tile_ranges(bounds, z):
            for x in xs:
                for y in ys:
                    result.append(TileCoordinate(z, x, y))
    return result


def tile_count(bounds: GeoBounds, min_zoom: int, max_zoom: int) -> int:
    total = 0
    for z in range(min_zoom, max_zoom + 1):
        for xs, ys in tile_ranges(bounds, z):
            total += len(xs) * len(ys)
    return total


def bounds_from_center_radius(lat: float, lon: float, radius_km: float) -> GeoBounds:
    radius_m = radius_km * 1000.0
    earth_radius = 6_378_137.0
    lat_delta = math.degrees(radius_m / earth_radius)
    lon_delta = math.degrees(radius_m / (earth_radius * math.cos(math.radians(lat))))
    return GeoBounds(lat + lat_delta, lat - lat_delta, lon + lon_delta, lon - lon_delta)


def lon_to_world_pixel(lon: float, zoom: float) -> float:
    scale = 256.0 * (2.0**zoom)
    return (lon + 180.0) / 360.0 * scale


def lat_to_world_pixel(lat: float, zoom: float) -> float:
    lat = clamp_latitude(lat)
    latr = math.radians(lat)
    scale = 256.0 * (2.0**zoom)
    return (1.0 - math.asinh(math.tan(latr)) / math.pi) / 2.0 * scale


def world_pixel_to_lon(x: float, zoom: float) -> float:
    scale = 256.0 * (2.0**zoom)
    return x / scale * 360.0 - 180.0


def world_pixel_to_lat(y: float, zoom: float) -> float:
    scale = 256.0 * (2.0**zoom)
    n = math.pi - 2.0 * math.pi * y / scale
    return math.degrees(math.atan(math.sinh(n)))


def style_root(job: Path) -> Path:
    return job / "maps" / STYLE_NAME


def local_tile_root(selected: Path) -> Path:
    candidates = [
        selected / "maps" / STYLE_NAME,
        selected / STYLE_NAME,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    maps = selected / "maps"
    if maps.exists():
        for child in sorted(maps.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                return child
    return selected


def merge_local_tiles(selected: Path, job: Path) -> tuple[int, int]:
    source = local_tile_root(selected)
    destination = style_root(job)
    files = 0
    bytes_total = 0
    for path in source.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            continue
        rel = path.relative_to(source)
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        files += 1
        bytes_total += target.stat().st_size
    return files, bytes_total


def prepare_base_map(cache_dir: Path, job: Path, progress: Callable[[str], None]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    archive = cache_dir / "mui-osm-base-1-6.zip"
    if not archive.exists():
        progress("Downloading Meshtastic base map 1-6...")
        request = urllib.request.Request(BASE_MAP_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                raise RuntimeError(f"Base map download failed: HTTP {response.status}")
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                shutil.copyfileobj(response, tmp)
                tmp_path = Path(tmp.name)
        tmp_path.replace(archive)
    progress("Extracting Meshtastic base map...")
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(job)
    if not style_root(job).exists():
        raise RuntimeError("Base map archive did not contain maps/openstreetmap")


def build_url(template: str, c: TileCoordinate) -> str:
    return (
        template.replace("{z}", str(c.z))
        .replace("{x}", str(c.x))
        .replace("{y}", str(c.y))
        .replace("{s}", "a")
    )


def download_one(template: str, c: TileCoordinate, job: Path) -> int:
    target = style_root(job) / str(c.z) / str(c.x) / f"{c.y}.png"
    if target.exists():
        return 0
    url = build_url(template, c)
    last: Exception | None = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "image/png,image/*;q=0.9,*/*;q=0.1",
                },
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status < 200 or response.status >= 300:
                    raise RuntimeError(f"HTTP {response.status}")
                data = response.read()
            if not data:
                raise RuntimeError("empty response")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(target)
            return len(data)
        except Exception as exc:  # noqa: BLE001 - preserve last network error.
            last = exc
            time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"Download failed: {url} ({last})")


def download_tiles(
    coords: list[TileCoordinate],
    template: str,
    job: Path,
    progress: Callable[[int, int, int], None],
    workers: int = 8,
) -> None:
    done = 0
    bytes_total = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = [executor.submit(download_one, template, c, job) for c in coords]
        for future in concurrent.futures.as_completed(futures):
            bytes_total += future.result()
            done += 1
            progress(done, len(coords), bytes_total)


def directory_size(path: Path) -> int:
    total = 0
    for file in path.rglob("*"):
        if file.is_file():
            total += file.stat().st_size
    return total


def suggested_image_size_mb(content_bytes: int) -> int:
    required = int(content_bytes * 1.25 + 96 * 1024 * 1024)
    for choice in (256, 512, 768, 950, 1536, 2048, 4096, 8192, 16384, 32768):
        if choice * 1024 * 1024 >= required:
            return choice
    return math.ceil(required / 1024 / 1024)


def short_name_checksum(short_name: bytes) -> int:
    checksum = 0
    for b in short_name:
        checksum = (((checksum & 1) << 7) + (checksum >> 1) + b) & 0xFF
    return checksum


def sanitize_83_part(text: str, limit: int) -> str:
    allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$%'-_@~`!(){}^#&"
    out = "".join(ch if ch in allowed else "_" for ch in text.upper())
    out = out.strip(" .")
    return (out or "_")[:limit]


def needs_lfn(name: str) -> bool:
    stem, dot, suffix = name.partition(".")
    if not dot:
        return not (name.upper() == name and len(name) <= 8)
    return not (stem.upper() == stem and suffix.upper() == suffix and len(stem) <= 8 and len(suffix) <= 3)


class DirNode:
    def __init__(self, path: Path, name: str, parent: "DirNode | None"):
        self.path = path
        self.name = name
        self.parent = parent
        self.children: list[DirNode | FileNode] = []
        self.first_cluster = 0
        self.size = 0
        self.short_names: dict[str, bytes] = {}


class FileNode:
    def __init__(self, path: Path, name: str, parent: DirNode):
        self.path = path
        self.name = name
        self.parent = parent
        self.first_cluster = 0
        self.size = path.stat().st_size


class Fat32ImageWriter:
    def __init__(self, source_dir: Path, output_img: Path, size_mb: int, volume_label: str = "MUI_MAP"):
        self.source_dir = source_dir
        self.output_img = output_img
        self.size_bytes = size_mb * 1024 * 1024
        self.volume_label = volume_label[:11].upper()
        self.bytes_per_sector = 512
        self.sectors_per_cluster = 8
        self.reserved_sectors = 32
        self.num_fats = 2
        self.partition_start = 2048
        self.total_sectors = self.size_bytes // self.bytes_per_sector
        self.partition_sectors = self.total_sectors - self.partition_start
        self.fat_size_sectors = self._compute_fat_size()
        self.fat_start = self.partition_start + self.reserved_sectors
        self.data_start = self.fat_start + self.num_fats * self.fat_size_sectors
        self.cluster_size = self.bytes_per_sector * self.sectors_per_cluster
        self.cluster_count = (self.partition_start + self.partition_sectors - self.data_start) // self.sectors_per_cluster
        self.fat = [0] * (self.cluster_count + 2)
        self.fat[0] = 0x0FFFFFF8
        self.fat[1] = 0x0FFFFFFF
        self.next_cluster = 2
        self.root = self._scan_tree(source_dir)
        self.root.first_cluster = self._allocate_chain(1)[0]

    def _compute_fat_size(self) -> int:
        fat_size = 1
        while True:
            data_sectors = self.partition_sectors - self.reserved_sectors - self.num_fats * fat_size
            clusters = data_sectors // self.sectors_per_cluster
            needed = math.ceil((clusters + 2) * 4 / self.bytes_per_sector)
            if needed == fat_size:
                return needed
            fat_size = needed

    def _scan_tree(self, root_path: Path) -> DirNode:
        root = DirNode(root_path, "", None)

        def scan(node: DirNode) -> None:
            for child in sorted(node.path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if child.name.startswith("."):
                    continue
                if child.is_dir():
                    d = DirNode(child, child.name, node)
                    node.children.append(d)
                    scan(d)
                elif child.is_file():
                    node.children.append(FileNode(child, child.name, node))

        scan(root)
        return root

    def _allocate_chain(self, clusters: int) -> list[int]:
        if clusters <= 0:
            return []
        start = self.next_cluster
        end = start + clusters
        if end >= len(self.fat):
            raise RuntimeError("Image is too small for content")
        chain = list(range(start, end))
        for a, b in zip(chain, chain[1:]):
            self.fat[a] = b
        self.fat[chain[-1]] = 0x0FFFFFFF
        self.next_cluster = end
        return chain

    def _cluster_offset(self, cluster: int) -> int:
        sector = self.data_start + (cluster - 2) * self.sectors_per_cluster
        return sector * self.bytes_per_sector

    def _short_name_for(self, parent: DirNode, name: str) -> bytes:
        if name in parent.short_names:
            return parent.short_names[name]
        stem, dot, ext = name.partition(".")
        used = set(parent.short_names.values())
        if not needs_lfn(name):
            candidate = (stem.upper().ljust(8) + ext.upper().ljust(3)).encode("ascii")
            if candidate not in used:
                parent.short_names[name] = candidate
                return candidate
        stem83 = sanitize_83_part(stem, 6)
        ext83 = sanitize_83_part(ext, 3) if dot else ""
        index = 1
        while True:
            base = f"{stem83[: max(1, 8 - len(str(index)) - 1)]}~{index}"
            candidate = (base.ljust(8) + ext83.ljust(3)).encode("ascii", "replace")
            if candidate not in used:
                parent.short_names[name] = candidate
                return candidate
            index += 1

    def _lfn_entries(self, name: str, checksum: int) -> list[bytes]:
        chars = [ord(ch) for ch in name]
        entries: list[bytes] = []
        chunks = [chars[i : i + 13] for i in range(0, len(chars), 13)] or [[]]
        for index, chunk in enumerate(chunks, start=1):
            sequence = index
            if index == len(chunks):
                sequence |= 0x40
            data = chunk + [0x0000]
            while len(data) < 13:
                data.append(0xFFFF)
            entry = bytearray(32)
            entry[0] = sequence
            for pos, value in zip((1, 3, 5, 7, 9), data[0:5]):
                struct.pack_into("<H", entry, pos, value)
            entry[11] = 0x0F
            entry[12] = 0
            entry[13] = checksum
            for pos, value in zip((14, 16, 18, 20, 22, 24), data[5:11]):
                struct.pack_into("<H", entry, pos, value)
            struct.pack_into("<H", entry, 26, 0)
            for pos, value in zip((28, 30), data[11:13]):
                struct.pack_into("<H", entry, pos, value)
            entries.append(bytes(entry))
        entries.reverse()
        return entries

    def _short_entry(self, short_name: bytes, attr: int, first_cluster: int, size: int) -> bytes:
        entry = bytearray(32)
        entry[0:11] = short_name
        entry[11] = attr
        # Minimal FAT dates: 2026-01-01 00:00:00.
        fat_date = ((2026 - 1980) << 9) | (1 << 5) | 1
        fat_time = 0
        struct.pack_into("<H", entry, 14, fat_time)
        struct.pack_into("<H", entry, 16, fat_date)
        struct.pack_into("<H", entry, 18, fat_date)
        struct.pack_into("<H", entry, 20, (first_cluster >> 16) & 0xFFFF)
        struct.pack_into("<H", entry, 22, fat_time)
        struct.pack_into("<H", entry, 24, fat_date)
        struct.pack_into("<H", entry, 26, first_cluster & 0xFFFF)
        struct.pack_into("<I", entry, 28, size)
        return bytes(entry)

    def _directory_bytes(self, node: DirNode) -> bytes:
        entries: list[bytes] = []
        dot = b".          "
        dotdot = b"..         "
        entries.append(self._short_entry(dot, 0x10, node.first_cluster, 0))
        parent_cluster = node.parent.first_cluster if node.parent else node.first_cluster
        entries.append(self._short_entry(dotdot, 0x10, parent_cluster, 0))
        for child in node.children:
            short = self._short_name_for(node, child.name)
            checksum = short_name_checksum(short)
            if needs_lfn(child.name):
                entries.extend(self._lfn_entries(child.name, checksum))
            attr = 0x10 if isinstance(child, DirNode) else 0x20
            entries.append(self._short_entry(short, attr, child.first_cluster, child.size))
        data = b"".join(entries) + b"\x00" * 32
        pad = (-len(data)) % self.cluster_size
        return data + (b"\x00" * pad)

    def _assign_clusters(self, node: DirNode) -> None:
        for child in node.children:
            if isinstance(child, DirNode):
                child.first_cluster = self._allocate_chain(1)[0]
                self._assign_clusters(child)
        for child in node.children:
            if isinstance(child, FileNode):
                clusters = math.ceil(child.size / self.cluster_size) if child.size else 0
                chain = self._allocate_chain(clusters)
                child.first_cluster = chain[0] if chain else 0

        # Directory size depends on child entries, allocate more if needed.
        data_len = len(self._directory_bytes(node))
        needed = max(1, math.ceil(data_len / self.cluster_size))
        current_chain = self._chain_for(node.first_cluster)
        if needed > len(current_chain):
            extra = self._allocate_chain(needed - len(current_chain))
            self.fat[current_chain[-1]] = extra[0]

    def _chain_for(self, first_cluster: int) -> list[int]:
        if not first_cluster:
            return []
        chain = [first_cluster]
        while self.fat[chain[-1]] < 0x0FFFFFF8:
            chain.append(self.fat[chain[-1]])
        return chain

    def _mbr(self) -> bytes:
        mbr = bytearray(512)
        part = bytearray(16)
        part[0] = 0x00
        part[1:4] = b"\xFE\xFF\xFF"
        part[4] = 0x0C
        part[5:8] = b"\xFE\xFF\xFF"
        struct.pack_into("<I", part, 8, self.partition_start)
        struct.pack_into("<I", part, 12, self.partition_sectors)
        mbr[446:462] = part
        mbr[510:512] = b"\x55\xAA"
        return bytes(mbr)

    def _boot_sector(self) -> bytes:
        bs = bytearray(512)
        bs[0:3] = b"\xEB\x58\x90"
        bs[3:11] = b"MSWIN4.1"
        struct.pack_into("<H", bs, 11, self.bytes_per_sector)
        bs[13] = self.sectors_per_cluster
        struct.pack_into("<H", bs, 14, self.reserved_sectors)
        bs[16] = self.num_fats
        struct.pack_into("<H", bs, 17, 0)
        struct.pack_into("<H", bs, 19, 0)
        bs[21] = 0xF8
        struct.pack_into("<H", bs, 22, 0)
        struct.pack_into("<H", bs, 24, 63)
        struct.pack_into("<H", bs, 26, 255)
        struct.pack_into("<I", bs, 28, self.partition_start)
        struct.pack_into("<I", bs, 32, self.partition_sectors)
        struct.pack_into("<I", bs, 36, self.fat_size_sectors)
        struct.pack_into("<H", bs, 40, 0)
        struct.pack_into("<H", bs, 42, 0)
        struct.pack_into("<I", bs, 44, self.root.first_cluster)
        struct.pack_into("<H", bs, 48, 1)
        struct.pack_into("<H", bs, 50, 6)
        bs[64] = 0x80
        bs[66] = 0x29
        struct.pack_into("<I", bs, 67, 0x20260717)
        bs[71:82] = self.volume_label.ljust(11).encode("ascii", "replace")
        bs[82:90] = b"FAT32   "
        bs[510:512] = b"\x55\xAA"
        return bytes(bs)

    def _fsinfo(self) -> bytes:
        fsinfo = bytearray(512)
        struct.pack_into("<I", fsinfo, 0, 0x41615252)
        struct.pack_into("<I", fsinfo, 484, 0x61417272)
        free_count = max(0, self.cluster_count - self.next_cluster + 2)
        struct.pack_into("<I", fsinfo, 488, free_count)
        struct.pack_into("<I", fsinfo, 492, self.next_cluster)
        struct.pack_into("<I", fsinfo, 508, 0xAA550000)
        return bytes(fsinfo)

    def write(self, progress: Callable[[str], None] | None = None) -> None:
        self._assign_clusters(self.root)
        if progress:
            progress("Writing FAT32 image...")
        with open(self.output_img, "wb") as image:
            image.truncate(self.size_bytes)
            image.seek(0)
            image.write(self._mbr())
            boot = self._boot_sector()
            fsinfo = self._fsinfo()
            for base in (self.partition_start, self.partition_start + 6):
                image.seek(base * self.bytes_per_sector)
                image.write(boot)
                image.seek((base + 1) * self.bytes_per_sector)
                image.write(fsinfo)

            fat_bytes = bytearray(self.fat_size_sectors * self.bytes_per_sector)
            for index, value in enumerate(self.fat):
                if index * 4 + 4 <= len(fat_bytes):
                    struct.pack_into("<I", fat_bytes, index * 4, value)
            for fat_index in range(self.num_fats):
                image.seek((self.fat_start + fat_index * self.fat_size_sectors) * self.bytes_per_sector)
                image.write(fat_bytes)

            self._write_directory(image, self.root)
            self._write_files(image, self.root, progress)

    def _write_cluster_chain(self, image, first_cluster: int, data: bytes) -> None:
        chain = self._chain_for(first_cluster)
        for i, cluster in enumerate(chain):
            chunk = data[i * self.cluster_size : (i + 1) * self.cluster_size]
            image.seek(self._cluster_offset(cluster))
            image.write(chunk.ljust(self.cluster_size, b"\x00"))

    def _write_directory(self, image, node: DirNode) -> None:
        self._write_cluster_chain(image, node.first_cluster, self._directory_bytes(node))
        for child in node.children:
            if isinstance(child, DirNode):
                self._write_directory(image, child)

    def _write_files(self, image, node: DirNode, progress: Callable[[str], None] | None) -> None:
        count = 0
        for child in self._walk_files(node):
            count += 1
            if progress and count % 500 == 0:
                progress(f"Writing files into image... {count}")
            if child.first_cluster == 0:
                continue
            with open(child.path, "rb") as src:
                chain = self._chain_for(child.first_cluster)
                for cluster in chain:
                    data = src.read(self.cluster_size)
                    image.seek(self._cluster_offset(cluster))
                    image.write(data.ljust(self.cluster_size, b"\x00"))

    def _walk_files(self, node: DirNode) -> Iterable[FileNode]:
        for child in node.children:
            if isinstance(child, FileNode):
                yield child
            else:
                yield from self._walk_files(child)


def write_attribution(job: Path, provider: str) -> None:
    if provider == "geoapify":
        text = (
            "Map tiles: © Geoapify, © OpenMapTiles\n"
            "Map data: © OpenStreetMap contributors\n"
            "https://www.geoapify.com/\n"
            "https://www.openstreetmap.org/copyright\n"
        )
    elif provider == "custom":
        text = (
            "Custom XYZ map source selected by the user.\n"
            "The user is responsible for the source license and required attribution.\n"
        )
    else:
        text = "Local map tiles selected by the user.\n"
    (job / "ATTRIBUTION.txt").write_text(text, encoding="utf-8")


def build_job(
    bounds: GeoBounds,
    min_zoom: int,
    max_zoom: int,
    provider: str,
    geoapify_key: str,
    custom_template: str,
    local_folder: Path | None,
    include_base: bool,
    output_img: Path,
    progress_text: Callable[[str], None],
    progress_ratio: Callable[[float], None],
) -> None:
    if min_zoom > max_zoom:
        raise ValueError("Minimum zoom cannot be greater than maximum zoom")
    with tempfile.TemporaryDirectory(prefix="MUIMapJob-") as tmp:
        job = Path(tmp)
        if include_base:
            cache = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MUIMapBuilder" / "Cache"
            prepare_base_map(cache, job, progress_text)

        if local_folder:
            progress_text("Merging local tiles...")
            merge_local_tiles(local_folder, job)

        coords = coordinates(bounds, min_zoom, max_zoom)
        write_attribution(job, provider)

        if provider != "local":
            if provider == "geoapify":
                key = geoapify_key.strip()
                if not key:
                    raise ValueError("Geoapify API key is required")
                template = f"https://maps.geoapify.com/v1/tile/osm-bright/{{z}}/{{x}}/{{y}}.png?apiKey={key}"
            else:
                template = custom_template.strip()
                if "{z}" not in template or "{x}" not in template or "{y}" not in template:
                    raise ValueError("Custom XYZ URL must contain {z}, {x}, {y}")

            def dl_progress(done: int, total: int, bytes_total: int) -> None:
                progress_text(f"Downloading tiles {done:,}/{total:,} ({bytes_total / 1024 / 1024:.1f} MB)")
                progress_ratio(0.85 * done / max(total, 1))

            download_tiles(coords, template, job, dl_progress)

        content_bytes = directory_size(job)
        size_mb = suggested_image_size_mb(content_bytes)
        progress_text(f"Building image ({size_mb} MB)...")
        progress_ratio(0.9)
        Fat32ImageWriter(job, output_img, size_mb, volume_label="MUI_MAP").write(progress_text)
        progress_ratio(1.0)


def run_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("980x900")

    events: queue.Queue[tuple[str, object]] = queue.Queue()

    provider = tk.StringVar(value="geoapify")
    include_base = tk.BooleanVar(value=True)
    north = tk.StringVar(value="22.86")
    south = tk.StringVar(value="22.38")
    east = tk.StringVar(value="114.63")
    west = tk.StringVar(value="113.72")
    center_lat = tk.StringVar(value="22.5772")
    center_lon = tk.StringVar(value="113.9222")
    radius_km = tk.StringVar(value="20")
    min_zoom = tk.IntVar(value=7)
    max_zoom = tk.IntVar(value=16)
    geoapify_key = tk.StringVar()
    custom_url = tk.StringVar(value="https://example.com/tiles/{z}/{x}/{y}.png")
    local_folder = tk.StringVar()
    output_path = tk.StringVar(value=str(Path.home() / "Downloads" / "MUI_MAP.img"))
    status = tk.StringVar(value="Ready")
    progress_value = tk.DoubleVar(value=0.0)
    updating_from_map = False

    class MapSelector(ttk.Frame):
        def __init__(
            self,
            master,
            north_var: tk.StringVar,
            south_var: tk.StringVar,
            east_var: tk.StringVar,
            west_var: tk.StringVar,
            on_change: Callable[[], None],
        ):
            super().__init__(master)
            self.north_var = north_var
            self.south_var = south_var
            self.east_var = east_var
            self.west_var = west_var
            self.on_change = on_change
            self.width = 720
            self.height = 330
            self.selection_margin_x = 92
            self.selection_margin_y = 58
            self.center_lat = 22.5772
            self.center_lon = 113.9222
            self.zoom = 10.0
            self.drag_start: tuple[int, int, float, float] | None = None
            self.canvas = tk.Canvas(
                self,
                width=self.width,
                height=self.height,
                bg="#071208",
                highlightthickness=1,
                highlightbackground="#31533a",
            )
            self.canvas.pack(fill="x", expand=False)
            hint = ttk.Label(
                self,
                text="Drag the map to move the blue selection box. Mouse wheel zooms. The selected bounds are filled below.",
            )
            hint.pack(anchor="w", pady=(4, 0))
            self.canvas.bind("<ButtonPress-1>", self.on_press)
            self.canvas.bind("<B1-Motion>", self.on_drag)
            self.canvas.bind("<ButtonRelease-1>", self.on_release)
            self.canvas.bind("<MouseWheel>", self.on_wheel)
            self.canvas.bind("<Button-4>", self.on_wheel)
            self.canvas.bind("<Button-5>", self.on_wheel)
            self.fit_to_bounds()

        @property
        def selection_rect(self) -> tuple[int, int, int, int]:
            return (
                self.selection_margin_x,
                self.selection_margin_y,
                self.width - self.selection_margin_x,
                self.height - self.selection_margin_y,
            )

        def screen_to_geo(self, sx: float, sy: float) -> tuple[float, float]:
            center_x = lon_to_world_pixel(self.center_lon, self.zoom)
            center_y = lat_to_world_pixel(self.center_lat, self.zoom)
            wx = center_x + sx - self.width / 2
            wy = center_y + sy - self.height / 2
            return world_pixel_to_lat(wy, self.zoom), world_pixel_to_lon(wx, self.zoom)

        def current_bounds(self) -> GeoBounds:
            left, top, right, bottom = self.selection_rect
            n, w = self.screen_to_geo(left, top)
            s, e = self.screen_to_geo(right, bottom)
            return GeoBounds(
                north=max(n, s),
                south=min(n, s),
                east=e,
                west=w,
            )

        def set_bounds_vars(self) -> None:
            nonlocal updating_from_map
            b = self.current_bounds()
            updating_from_map = True
            try:
                self.north_var.set(f"{b.north:.8f}")
                self.south_var.set(f"{b.south:.8f}")
                self.east_var.set(f"{b.east:.8f}")
                self.west_var.set(f"{b.west:.8f}")
            finally:
                updating_from_map = False
            self.on_change()

        def fit_to_bounds(self) -> None:
            try:
                b = GeoBounds(
                    float(self.north_var.get()),
                    float(self.south_var.get()),
                    float(self.east_var.get()),
                    float(self.west_var.get()),
                )
            except ValueError:
                return
            self.center_lat = (b.north + b.south) / 2.0
            self.center_lon = (b.east + b.west) / 2.0
            left, top, right, bottom = self.selection_rect
            target_w = max(1, right - left)
            target_h = max(1, bottom - top)
            best_zoom = 2.0
            for z in [i / 2 for i in range(4, 35)]:
                west_x = lon_to_world_pixel(b.west, z)
                east_x = lon_to_world_pixel(b.east, z)
                north_y = lat_to_world_pixel(b.north, z)
                south_y = lat_to_world_pixel(b.south, z)
                if abs(east_x - west_x) <= target_w and abs(south_y - north_y) <= target_h:
                    best_zoom = z
            self.zoom = max(2.0, min(17.0, best_zoom))
            self.draw()

        def on_press(self, event) -> None:
            self.drag_start = (event.x, event.y, self.center_lat, self.center_lon)

        def on_drag(self, event) -> None:
            if not self.drag_start:
                return
            start_x, start_y, start_lat, start_lon = self.drag_start
            dx = event.x - start_x
            dy = event.y - start_y
            center_x = lon_to_world_pixel(start_lon, self.zoom) - dx
            center_y = lat_to_world_pixel(start_lat, self.zoom) - dy
            self.center_lon = max(-180.0, min(180.0, world_pixel_to_lon(center_x, self.zoom)))
            self.center_lat = clamp_latitude(world_pixel_to_lat(center_y, self.zoom))
            self.draw()
            self.set_bounds_vars()

        def on_release(self, _event) -> None:
            self.drag_start = None
            self.set_bounds_vars()

        def on_wheel(self, event) -> None:
            delta = 1 if getattr(event, "delta", 0) > 0 or getattr(event, "num", None) == 4 else -1
            self.zoom = max(2.0, min(18.0, self.zoom + delta * 0.5))
            self.draw()
            self.set_bounds_vars()

        def draw(self) -> None:
            c = self.canvas
            c.delete("all")
            c.create_rectangle(0, 0, self.width, self.height, fill="#071208", outline="")
            self.draw_grid()
            left, top, right, bottom = self.selection_rect
            c.create_rectangle(left, top, right, bottom, fill="#1266ff", stipple="gray75", outline="")
            c.create_rectangle(left, top, right, bottom, outline="#58a6ff", width=3, dash=(10, 7))
            c.create_line(self.width / 2 - 10, self.height / 2, self.width / 2 + 10, self.height / 2, fill="#a8ffbf", width=2)
            c.create_line(self.width / 2, self.height / 2 - 10, self.width / 2, self.height / 2 + 10, fill="#a8ffbf", width=2)
            b = self.current_bounds()
            c.create_text(
                12,
                12,
                anchor="nw",
                fill="#c7f9d2",
                text=f"center {self.center_lat:.5f}, {self.center_lon:.5f}   zoom {self.zoom:.1f}",
                font=("Consolas", 10),
            )
            c.create_text(
                12,
                self.height - 12,
                anchor="sw",
                fill="#8fd19e",
                text=f"N {b.north:.5f}  S {b.south:.5f}  E {b.east:.5f}  W {b.west:.5f}",
                font=("Consolas", 10),
            )

        def draw_grid(self) -> None:
            c = self.canvas
            center_x = lon_to_world_pixel(self.center_lon, self.zoom)
            center_y = lat_to_world_pixel(self.center_lat, self.zoom)
            tile_size = 256
            left_world = center_x - self.width / 2
            top_world = center_y - self.height / 2
            first_tx = math.floor(left_world / tile_size)
            last_tx = math.floor((left_world + self.width) / tile_size)
            first_ty = math.floor(top_world / tile_size)
            last_ty = math.floor((top_world + self.height) / tile_size)

            for tx in range(first_tx, last_tx + 1):
                sx = tx * tile_size - left_world
                c.create_line(sx, 0, sx, self.height, fill="#173f24")
            for ty in range(first_ty, last_ty + 1):
                sy = ty * tile_size - top_world
                c.create_line(0, sy, self.width, sy, fill="#173f24")

            visible_west = world_pixel_to_lon(left_world, self.zoom)
            visible_east = world_pixel_to_lon(left_world + self.width, self.zoom)
            lon_step = self.nice_degree_step(abs(visible_east - visible_west) / 8.0)
            start_lon = math.floor(min(visible_west, visible_east) / lon_step) * lon_step
            lon = start_lon
            while lon <= max(visible_west, visible_east) + lon_step:
                sx = lon_to_world_pixel(lon, self.zoom) - left_world
                if 0 <= sx <= self.width:
                    c.create_line(sx, 0, sx, self.height, fill="#286a3b")
                    c.create_text(sx + 3, 28, anchor="nw", fill="#6fbf82", text=f"{lon:.2f}°", font=("Consolas", 8))
                lon += lon_step

            visible_north = world_pixel_to_lat(top_world, self.zoom)
            visible_south = world_pixel_to_lat(top_world + self.height, self.zoom)
            lat_step = self.nice_degree_step(abs(visible_north - visible_south) / 8.0)
            lat = math.floor(min(visible_north, visible_south) / lat_step) * lat_step
            while lat <= max(visible_north, visible_south) + lat_step:
                if -85.0 <= lat <= 85.0:
                    sy = lat_to_world_pixel(lat, self.zoom) - top_world
                    if 0 <= sy <= self.height:
                        c.create_line(0, sy, self.width, sy, fill="#286a3b")
                        c.create_text(8, sy + 3, anchor="nw", fill="#6fbf82", text=f"{lat:.2f}°", font=("Consolas", 8))
                lat += lat_step

        @staticmethod
        def nice_degree_step(raw: float) -> float:
            for step in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 45):
                if step >= raw:
                    return step
            return 90.0

    def parse_bounds() -> GeoBounds:
        return GeoBounds(float(north.get()), float(south.get()), float(east.get()), float(west.get()))

    def apply_center_radius() -> None:
        b = bounds_from_center_radius(float(center_lat.get()), float(center_lon.get()), float(radius_km.get()))
        north.set(f"{b.north:.8f}")
        south.set(f"{b.south:.8f}")
        east.set(f"{b.east:.8f}")
        west.set(f"{b.west:.8f}")
        update_estimate()
        map_selector.fit_to_bounds()

    def choose_local() -> None:
        folder = filedialog.askdirectory(title="Choose local tile folder")
        if folder:
            local_folder.set(folder)

    def choose_output() -> None:
        file = filedialog.asksaveasfilename(
            title="Save IMG",
            defaultextension=".img",
            filetypes=[("Raw image", "*.img"), ("All files", "*.*")],
        )
        if file:
            output_path.set(file)

    def fit_map_to_typed_bounds() -> None:
        map_selector.fit_to_bounds()
        update_estimate()

    estimate_text = tk.StringVar()

    def update_estimate(*_args) -> None:
        try:
            count = tile_count(parse_bounds(), int(min_zoom.get()), int(max_zoom.get()))
            avg = 12 * 1024
            base = 75 * 1024 * 1024 if include_base.get() else 0
            est = count * avg + base
            estimate_text.set(f"Tiles: {count:,}    Estimated content: {est / 1024 / 1024:.1f} MB")
        except Exception:
            estimate_text.set("Tiles: --")

    def build() -> None:
        try:
            b = parse_bounds()
            mz = int(min_zoom.get())
            xz = int(max_zoom.get())
            out = Path(output_path.get())
            out.parent.mkdir(parents=True, exist_ok=True)
            local = Path(local_folder.get()) if local_folder.get().strip() else None
        except Exception as exc:
            messagebox.showerror(APP_NAME, str(exc))
            return

        build_button.configure(state="disabled")
        progress_value.set(0)
        status.set("Starting...")

        def worker() -> None:
            try:
                build_job(
                    b,
                    mz,
                    xz,
                    provider.get(),
                    geoapify_key.get(),
                    custom_url.get(),
                    local,
                    include_base.get(),
                    out,
                    lambda text: events.put(("status", text)),
                    lambda ratio: events.put(("progress", ratio)),
                )
                events.put(("done", out))
            except Exception as exc:  # noqa: BLE001 - show GUI error.
                events.put(("error", exc))

        threading.Thread(target=worker, daemon=True).start()

    def poll_events() -> None:
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == "status":
                    status.set(str(value))
                elif kind == "progress":
                    progress_value.set(float(value) * 100.0)
                elif kind == "done":
                    build_button.configure(state="normal")
                    status.set(f"Complete: {value}")
                    messagebox.showinfo(APP_NAME, f"Image created:\n{value}")
                elif kind == "error":
                    build_button.configure(state="normal")
                    status.set(f"Failed: {value}")
                    messagebox.showerror(APP_NAME, str(value))
        except queue.Empty:
            pass
        root.after(200, poll_events)

    pad = {"padx": 10, "pady": 6}
    frame = ttk.Frame(root)
    frame.pack(fill="both", expand=True, padx=16, pady=16)
    map_selector = MapSelector(frame, north, south, east, west, update_estimate)

    ttk.Label(frame, text="Area", font=("", 13, "bold")).grid(row=0, column=0, sticky="w", **pad)
    map_selector.grid(row=1, column=0, columnspan=5, sticky="we", **pad)
    ttk.Label(frame, text="Center lat/lon + radius km").grid(row=2, column=0, sticky="w", **pad)
    ttk.Entry(frame, textvariable=center_lat, width=14).grid(row=2, column=1, sticky="w", **pad)
    ttk.Entry(frame, textvariable=center_lon, width=14).grid(row=2, column=2, sticky="w", **pad)
    ttk.Entry(frame, textvariable=radius_km, width=10).grid(row=2, column=3, sticky="w", **pad)
    ttk.Button(frame, text="Apply", command=apply_center_radius).grid(row=2, column=4, sticky="w", **pad)

    labels = [("North", north), ("South", south), ("East", east), ("West", west)]
    for i, (label, var) in enumerate(labels, start=3):
        ttk.Label(frame, text=label).grid(row=i, column=0, sticky="w", **pad)
        ttk.Entry(frame, textvariable=var, width=20).grid(row=i, column=1, sticky="w", **pad)
    ttk.Button(frame, text="Fit map to typed bounds", command=fit_map_to_typed_bounds).grid(row=7, column=0, columnspan=2, sticky="w", **pad)

    ttk.Label(frame, text="Zoom", font=("", 13, "bold")).grid(row=8, column=0, sticky="w", **pad)
    ttk.Spinbox(frame, from_=1, to=20, textvariable=min_zoom, width=8, command=update_estimate).grid(row=9, column=1, sticky="w", **pad)
    ttk.Label(frame, text="to").grid(row=9, column=2, sticky="w", **pad)
    ttk.Spinbox(frame, from_=1, to=20, textvariable=max_zoom, width=8, command=update_estimate).grid(row=9, column=3, sticky="w", **pad)
    ttk.Checkbutton(frame, text="Include Meshtastic global base map 1-6", variable=include_base, command=update_estimate).grid(
        row=10, column=0, columnspan=4, sticky="w", **pad
    )
    ttk.Label(frame, textvariable=estimate_text).grid(row=11, column=0, columnspan=5, sticky="w", **pad)

    ttk.Label(frame, text="Map source", font=("", 13, "bold")).grid(row=12, column=0, sticky="w", **pad)
    ttk.Radiobutton(frame, text="Geoapify", variable=provider, value="geoapify").grid(row=13, column=0, sticky="w", **pad)
    ttk.Entry(frame, textvariable=geoapify_key, width=58, show="*").grid(row=13, column=1, columnspan=4, sticky="we", **pad)
    ttk.Radiobutton(frame, text="Custom XYZ", variable=provider, value="custom").grid(row=14, column=0, sticky="w", **pad)
    ttk.Entry(frame, textvariable=custom_url, width=58).grid(row=14, column=1, columnspan=4, sticky="we", **pad)
    ttk.Radiobutton(frame, text="Local tiles only", variable=provider, value="local").grid(row=15, column=0, sticky="w", **pad)
    ttk.Entry(frame, textvariable=local_folder, width=58).grid(row=15, column=1, columnspan=3, sticky="we", **pad)
    ttk.Button(frame, text="Choose", command=choose_local).grid(row=15, column=4, sticky="w", **pad)

    ttk.Label(frame, text="Output", font=("", 13, "bold")).grid(row=16, column=0, sticky="w", **pad)
    ttk.Entry(frame, textvariable=output_path, width=58).grid(row=17, column=0, columnspan=4, sticky="we", **pad)
    ttk.Button(frame, text="Save As", command=choose_output).grid(row=17, column=4, sticky="w", **pad)

    ttk.Progressbar(frame, variable=progress_value, maximum=100).grid(row=18, column=0, columnspan=5, sticky="we", **pad)
    ttk.Label(frame, textvariable=status, wraplength=880).grid(row=19, column=0, columnspan=5, sticky="we", **pad)
    build_button = ttk.Button(frame, text="Build IMG", command=build)
    build_button.grid(row=20, column=0, sticky="w", **pad)

    for var in (north, south, east, west, min_zoom, max_zoom):
        var.trace_add("write", update_estimate)
    update_estimate()
    poll_events()
    root.mainloop()


if __name__ == "__main__":
    if "--cli-test-fat32" in sys.argv:
        source = Path(sys.argv[sys.argv.index("--cli-test-fat32") + 1])
        output = Path(sys.argv[sys.argv.index("--cli-test-fat32") + 2])
        Fat32ImageWriter(source, output, 64).write(print)
    else:
        run_gui()
