#!/bin/zsh
set -euo pipefail

ROOT=${0:A:h}
TMP=$(mktemp -d /tmp/mui-map-builder-test.XXXXXX)
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/tile-main.swift" <<'SWIFT'
import Foundation

@main
struct TileMathCheck {
    static func main() {
        precondition(TileMath.xTile(longitude: -0.1214328476, zoom: 15) == 16372)
        precondition(TileMath.yTile(latitude: 51.5003646652, zoom: 15) == 10897)
        let bounds = GeoBounds(north: 22.6, south: 22.5, east: 114.1, west: 114.0)
        let count = TileMath.tileCount(bounds: bounds, minZoom: 7, maxZoom: 10)
        precondition(TileMath.coordinates(bounds: bounds, minZoom: 7, maxZoom: 10).count == count)
        let dateLine = GeoBounds(north: 10, south: -10, east: -170, west: 170)
        precondition(TileMath.tileCount(bounds: dateLine, minZoom: 7, maxZoom: 7) > 0)
        print("TileMath OK")
    }
}
SWIFT

swiftc -parse-as-library \
    "$ROOT/Sources/TileMath.swift" \
    "$TMP/tile-main.swift" \
    -o "$TMP/tile-check"
"$TMP/tile-check"

mkdir -p "$TMP/local/maps/carto/7/104" "$TMP/local-job"
printf 'local-tile' > "$TMP/local/maps/carto/7/104/55.png"

cat > "$TMP/local-main.swift" <<SWIFT
import Foundation

@main
struct LocalCheck {
    static func main() throws {
        let source = URL(fileURLWithPath: "$TMP/local")
        let job = URL(fileURLWithPath: "$TMP/local-job")
        let summary = LocalTileImporter.summary(for: source)
        precondition(summary.files == 1)
        try LocalTileImporter.merge(from: source, into: job)
        let output = job.appendingPathComponent("maps/openstreetmap/7/104/55.png")
        let value = try String(contentsOf: output, encoding: .utf8)
        precondition(value == "local-tile")
        print("Local tile import OK")
    }
}
SWIFT

swiftc -parse-as-library \
    "$ROOT/Sources/ProcessRunner.swift" \
    "$ROOT/Sources/LocalTileImporter.swift" \
    "$TMP/local-main.swift" \
    -o "$TMP/local-check"
"$TMP/local-check"

mkdir -p "$TMP/content/maps/openstreetmap/7/1"
printf 'tile-test' > "$TMP/content/maps/openstreetmap/7/1/2.png"

cat > "$TMP/image-main.swift" <<SWIFT
import Foundation

@main
struct ImageCheck {
    static func main() throws {
        let content = URL(fileURLWithPath: "$TMP/content")
        let output = URL(fileURLWithPath: "$TMP/test.img")
        try ImageBuilder.build(from: content, outputURL: output, sizeMB: 128)
        precondition(FileManager.default.fileExists(atPath: output.path))
        print(output.path)
    }
}
SWIFT

swiftc -parse-as-library \
    "$ROOT/Sources/ProcessRunner.swift" \
    "$ROOT/Sources/ImageBuilder.swift" \
    "$TMP/image-main.swift" \
    -o "$TMP/image-check"
"$TMP/image-check"

ATTACH=$(hdiutil attach "$TMP/test.img" -nobrowse)
DISK=$(print -r -- "$ATTACH" | awk 'NR==1{print $1}')
MOUNT=$(print -r -- "$ATTACH" | awk '/\/Volumes\//{sub(/^.*\/Volumes\//,"/Volumes/"); print; exit}')
trap 'hdiutil detach "$DISK" >/dev/null 2>&1 || true; rm -rf "$TMP"' EXIT
test -f "$MOUNT/maps/openstreetmap/7/1/2.png"
test "$(cat "$MOUNT/maps/openstreetmap/7/1/2.png")" = "tile-test"
hdiutil detach "$DISK" >/dev/null
echo "MBR + FAT32 IMG OK"
