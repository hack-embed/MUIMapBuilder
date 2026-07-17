import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

struct Bounds {
    let north: Double
    let south: Double
    let east: Double
    let west: Double
}

let centerLat = 22.5772
let centerLon = 113.9222
let radiusMeters = 20_000.0
let zoom = 17
let tileSize = 256
let earthRadius = 6_378_137.0
let gridMeters = 5.0
let outRoot = URL(fileURLWithPath: "/tmp/mui-grid-5m-z17", isDirectory: true)
let mapsRoot = outRoot
    .appendingPathComponent("maps", isDirectory: true)
    .appendingPathComponent("openstreetmap", isDirectory: true)
    .appendingPathComponent(String(zoom), isDirectory: true)

func xTile(longitude: Double, zoom: Int) -> Int {
    let n = Double(1 << zoom)
    let raw = Int(floor((longitude + 180.0) / 360.0 * n))
    return min(Int(n) - 1, max(0, raw))
}

func yTile(latitude: Double, zoom: Int) -> Int {
    let clamped = min(85.05112878, max(-85.05112878, latitude))
    let lat = clamped * .pi / 180.0
    let n = Double(1 << zoom)
    let raw = Int(floor((1.0 - asinh(tan(lat)) / .pi) / 2.0 * n))
    return min(Int(n) - 1, max(0, raw))
}

func lonToGlobalPixel(_ lon: Double, zoom: Int) -> Double {
    let n = Double(1 << zoom)
    return (lon + 180.0) / 360.0 * n * Double(tileSize)
}

func latToGlobalPixel(_ latInput: Double, zoom: Int) -> Double {
    let lat = min(85.05112878, max(-85.05112878, latInput)) * .pi / 180.0
    let n = Double(1 << zoom)
    return (1.0 - asinh(tan(lat)) / .pi) / 2.0 * n * Double(tileSize)
}

func longitudeForEastMeters(_ east: Double) -> Double {
    centerLon + east / (earthRadius * cos(centerLat * .pi / 180.0)) * 180.0 / .pi
}

func latitudeForNorthMeters(_ north: Double) -> Double {
    centerLat + north / earthRadius * 180.0 / .pi
}

func makeBounds() -> Bounds {
    let latDelta = radiusMeters / earthRadius * 180.0 / .pi
    let lonDelta = radiusMeters / (earthRadius * cos(centerLat * .pi / 180.0)) * 180.0 / .pi
    return Bounds(
        north: centerLat + latDelta,
        south: centerLat - latDelta,
        east: centerLon + lonDelta,
        west: centerLon - lonDelta
    )
}

func putPixel(_ data: inout [UInt8], x: Int, y: Int, rgba: (UInt8, UInt8, UInt8, UInt8)) {
    guard x >= 0, x < tileSize, y >= 0, y < tileSize else { return }
    let i = (y * tileSize + x) * 4
    data[i] = rgba.0
    data[i + 1] = rgba.1
    data[i + 2] = rgba.2
    data[i + 3] = rgba.3
}

func drawVerticalLine(_ data: inout [UInt8], x: Int, color: (UInt8, UInt8, UInt8, UInt8), width: Int) {
    for dx in (-(width / 2))...(width / 2) {
        let xx = x + dx
        guard xx >= 0, xx < tileSize else { continue }
        for y in 0..<tileSize {
            putPixel(&data, x: xx, y: y, rgba: color)
        }
    }
}

func drawHorizontalLine(_ data: inout [UInt8], y: Int, color: (UInt8, UInt8, UInt8, UInt8), width: Int) {
    for dy in (-(width / 2))...(width / 2) {
        let yy = y + dy
        guard yy >= 0, yy < tileSize else { continue }
        for x in 0..<tileSize {
            putPixel(&data, x: x, y: yy, rgba: color)
        }
    }
}

func pngData(from rgba: [UInt8]) -> Data {
    let provider = CGDataProvider(data: Data(rgba) as CFData)!
    let colorSpace = CGColorSpaceCreateDeviceRGB()
    let bitmapInfo = CGBitmapInfo(rawValue: CGImageAlphaInfo.last.rawValue)
    let image = CGImage(
        width: tileSize,
        height: tileSize,
        bitsPerComponent: 8,
        bitsPerPixel: 32,
        bytesPerRow: tileSize * 4,
        space: colorSpace,
        bitmapInfo: bitmapInfo,
        provider: provider,
        decode: nil,
        shouldInterpolate: false,
        intent: .defaultIntent
    )!
    let mutable = NSMutableData()
    let destination = CGImageDestinationCreateWithData(mutable, UTType.png.identifier as CFString, 1, nil)!
    let properties: [CFString: Any] = [
        kCGImagePropertyPNGDictionary: [
            kCGImagePropertyPNGCompressionFilter: 5
        ]
    ]
    CGImageDestinationAddImage(destination, image, properties as CFDictionary)
    CGImageDestinationFinalize(destination)
    return mutable as Data
}

func drawTile(z: Int, x: Int, y: Int) -> Data {
    var data = [UInt8](repeating: 0, count: tileSize * tileSize * 4)
    for py in 0..<tileSize {
        for px in 0..<tileSize {
            putPixel(&data, x: px, y: py, rgba: (0, 4, 0, 255))
        }
    }

    let leftPx = Double(x * tileSize)
    let topPx = Double(y * tileSize)
    let rightPx = leftPx + Double(tileSize - 1)
    let bottomPx = topPx + Double(tileSize - 1)

    let lonLeft = leftPx / (Double(1 << z) * Double(tileSize)) * 360.0 - 180.0
    let lonRight = rightPx / (Double(1 << z) * Double(tileSize)) * 360.0 - 180.0
    let eastLeft = (lonLeft - centerLon) * .pi / 180.0 * earthRadius * cos(centerLat * .pi / 180.0)
    let eastRight = (lonRight - centerLon) * .pi / 180.0 * earthRadius * cos(centerLat * .pi / 180.0)

    let world = Double(1 << z) * Double(tileSize)
    func latForGlobalPixel(_ pixelY: Double) -> Double {
        let n = .pi - 2.0 * .pi * pixelY / world
        return atan(sinh(n)) * 180.0 / .pi
    }
    let latTop = latForGlobalPixel(topPx)
    let latBottom = latForGlobalPixel(bottomPx)
    let northTop = (latTop - centerLat) * .pi / 180.0 * earthRadius
    let northBottom = (latBottom - centerLat) * .pi / 180.0 * earthRadius

    let fine = (0, 90, 28, 255) as (UInt8, UInt8, UInt8, UInt8)
    let medium = (0, 170, 60, 255) as (UInt8, UInt8, UInt8, UInt8)
    let major = (80, 255, 130, 255) as (UInt8, UInt8, UInt8, UInt8)
    let center = (160, 255, 190, 255) as (UInt8, UInt8, UInt8, UInt8)

    var e = floor(min(eastLeft, eastRight) / gridMeters) * gridMeters
    while e <= max(eastLeft, eastRight) + gridMeters {
        let lon = longitudeForEastMeters(e)
        let localX = Int(round(lonToGlobalPixel(lon, zoom: z) - leftPx))
        let absIndex = Int(round(e / gridMeters))
        let color: (UInt8, UInt8, UInt8, UInt8)
        let width: Int
        if absIndex == 0 {
            color = center
            width = 3
        } else if absIndex.isMultiple(of: 100) {
            color = major
            width = 3
        } else if absIndex.isMultiple(of: 10) {
            color = medium
            width = 1
        } else {
            color = fine
            width = 1
        }
        drawVerticalLine(&data, x: localX, color: color, width: width)
        e += gridMeters
    }

    var n = floor(min(northBottom, northTop) / gridMeters) * gridMeters
    while n <= max(northBottom, northTop) + gridMeters {
        let lat = latitudeForNorthMeters(n)
        let localY = Int(round(latToGlobalPixel(lat, zoom: z) - topPx))
        let absIndex = Int(round(n / gridMeters))
        let color: (UInt8, UInt8, UInt8, UInt8)
        let width: Int
        if absIndex == 0 {
            color = center
            width = 3
        } else if absIndex.isMultiple(of: 100) {
            color = major
            width = 3
        } else if absIndex.isMultiple(of: 10) {
            color = medium
            width = 1
        } else {
            color = fine
            width = 1
        }
        drawHorizontalLine(&data, y: localY, color: color, width: width)
        n += gridMeters
    }

    return pngData(from: data)
}

let fm = FileManager.default
try? fm.removeItem(at: outRoot)
try fm.createDirectory(at: mapsRoot, withIntermediateDirectories: true)

let bounds = makeBounds()
let minX = xTile(longitude: bounds.west, zoom: zoom)
let maxX = xTile(longitude: bounds.east, zoom: zoom)
let minY = yTile(latitude: bounds.north, zoom: zoom)
let maxY = yTile(latitude: bounds.south, zoom: zoom)
let total = (maxX - minX + 1) * (maxY - minY + 1)

print("Output root: \(outRoot.path)")
print("Bounds N/S/E/W: \(bounds.north), \(bounds.south), \(bounds.east), \(bounds.west)")
print("Tiles z\(zoom): x \(minX)...\(maxX), y \(minY)...\(maxY), total \(total)")

var done = 0
let start = Date()
for x in minX...maxX {
    let xDir = mapsRoot.appendingPathComponent(String(x), isDirectory: true)
    try fm.createDirectory(at: xDir, withIntermediateDirectories: true)
    for y in minY...maxY {
        let file = xDir.appendingPathComponent("\(y).png")
        let data = drawTile(z: zoom, x: x, y: y)
        try data.write(to: file, options: .atomic)
        done += 1
        if done == 1 || done % 500 == 0 || done == total {
            let elapsed = Date().timeIntervalSince(start)
            let rate = Double(done) / max(elapsed, 0.001)
            print(String(format: "Generated %d/%d tiles (%.1f%%), %.0f tiles/s", done, total, Double(done) / Double(total) * 100.0, rate))
            fflush(stdout)
        }
    }
}

