import Foundation
import CoreLocation

struct GeoBounds: Equatable, Codable {
    var north: Double
    var south: Double
    var east: Double
    var west: Double

    static let shenzhen = GeoBounds(north: 22.86, south: 22.38, east: 114.63, west: 113.72)

    var center: CLLocationCoordinate2D {
        CLLocationCoordinate2D(
            latitude: (north + south) / 2,
            longitude: (east + west) / 2
        )
    }
}

struct TileCoordinate: Hashable, Sendable {
    let z: Int
    let x: Int
    let y: Int
}

struct TileEstimate {
    let tileCount: Int
    let estimatedBytes: Int64

    var sizeText: String {
        ByteCountFormatter.string(fromByteCount: estimatedBytes, countStyle: .file)
    }
}

enum TileMath {
    static func clampLatitude(_ latitude: Double) -> Double {
        min(85.05112878, max(-85.05112878, latitude))
    }

    static func xTile(longitude: Double, zoom: Int) -> Int {
        let n = Double(1 << zoom)
        let raw = Int(floor((longitude + 180.0) / 360.0 * n))
        return min(Int(n) - 1, max(0, raw))
    }

    static func yTile(latitude: Double, zoom: Int) -> Int {
        let lat = clampLatitude(latitude) * .pi / 180
        let n = Double(1 << zoom)
        let raw = Int(floor((1 - asinh(tan(lat)) / .pi) / 2 * n))
        return min(Int(n) - 1, max(0, raw))
    }

    static func ranges(bounds: GeoBounds, zoom: Int) -> [(ClosedRange<Int>, ClosedRange<Int>)] {
        let minY = yTile(latitude: bounds.north, zoom: zoom)
        let maxY = yTile(latitude: bounds.south, zoom: zoom)
        let yRange = min(minY, maxY)...max(minY, maxY)
        let westX = xTile(longitude: bounds.west, zoom: zoom)
        let eastX = xTile(longitude: bounds.east, zoom: zoom)

        if bounds.west <= bounds.east {
            return [(min(westX, eastX)...max(westX, eastX), yRange)]
        }

        let maxIndex = (1 << zoom) - 1
        return [(westX...maxIndex, yRange), (0...eastX, yRange)]
    }

    static func tileCount(bounds: GeoBounds, minZoom: Int, maxZoom: Int) -> Int {
        guard minZoom <= maxZoom else { return 0 }
        return (minZoom...maxZoom).reduce(0) { total, zoom in
            total + ranges(bounds: bounds, zoom: zoom).reduce(0) {
                $0 + $1.0.count * $1.1.count
            }
        }
    }

    static func coordinates(bounds: GeoBounds, minZoom: Int, maxZoom: Int) -> [TileCoordinate] {
        guard minZoom <= maxZoom else { return [] }
        var result: [TileCoordinate] = []
        result.reserveCapacity(tileCount(bounds: bounds, minZoom: minZoom, maxZoom: maxZoom))
        for zoom in minZoom...maxZoom {
            for (xRange, yRange) in ranges(bounds: bounds, zoom: zoom) {
                for x in xRange {
                    for y in yRange {
                        result.append(TileCoordinate(z: zoom, x: x, y: y))
                    }
                }
            }
        }
        return result
    }

    static func estimate(
        bounds: GeoBounds,
        minZoom: Int,
        maxZoom: Int,
        averageTileKB: Double,
        includeBaseMap: Bool
    ) -> TileEstimate {
        let count = tileCount(bounds: bounds, minZoom: minZoom, maxZoom: maxZoom)
        let detailBytes = Double(count) * averageTileKB * 1024
        let baseBytes = includeBaseMap ? 75.0 * 1024 * 1024 : 0
        let overhead = (detailBytes + baseBytes) * 0.12
        return TileEstimate(
            tileCount: count,
            estimatedBytes: Int64(detailBytes + baseBytes + overhead)
        )
    }
}
