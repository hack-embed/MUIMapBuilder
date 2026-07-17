import Foundation

enum DownloadError: LocalizedError {
    case invalidTemplate
    case invalidResponse(URL)
    case baseMapMissing

    var errorDescription: String? {
        switch self {
        case .invalidTemplate:
            return "XYZ 地址必须包含 {z}、{x}、{y}。"
        case let .invalidResponse(url):
            return "下载失败：\(url.absoluteString)"
        case .baseMapMissing:
            return "全球 1–6 基础地图下载或解压失败。"
        }
    }
}

actor TileDownloader {
    static let starterKitURL = URL(string: "https://raw.githubusercontent.com/meshtastic/device-ui/master/maps/osm.zip")!

    private let session: URLSession
    private var cancelled = false

    init() {
        let configuration = URLSessionConfiguration.default
        configuration.timeoutIntervalForRequest = 30
        configuration.httpAdditionalHeaders = [
            "User-Agent": "MUIMapBuilder/1.0 (macOS; offline map builder)"
        ]
        session = URLSession(configuration: configuration)
    }

    func cancel() {
        cancelled = true
    }

    func reset() {
        cancelled = false
    }

    func prepareBaseMap(cacheDirectory: URL, destination: URL) async throws {
        let fileManager = FileManager.default
        try fileManager.createDirectory(at: cacheDirectory, withIntermediateDirectories: true)
        let archive = cacheDirectory.appendingPathComponent("mui-osm-base-1-6.zip")
        if !fileManager.fileExists(atPath: archive.path) {
            let (temporaryURL, response) = try await session.download(from: Self.starterKitURL)
            guard (response as? HTTPURLResponse)?.statusCode == 200 else {
                throw DownloadError.invalidResponse(Self.starterKitURL)
            }
            try fileManager.moveItem(at: temporaryURL, to: archive)
        }

        try fileManager.createDirectory(at: destination, withIntermediateDirectories: true)
        _ = try ProcessRunner.run("/usr/bin/ditto", ["-x", "-k", archive.path, destination.path])
        let expected = destination.appendingPathComponent("maps/openstreetmap")
        guard fileManager.fileExists(atPath: expected.path) else {
            throw DownloadError.baseMapMissing
        }
    }

    func download(
        coordinates: [TileCoordinate],
        template: String,
        destination: URL,
        concurrency: Int = 8,
        progress: @escaping @Sendable (Int, Int, Int64) async -> Void
    ) async throws {
        guard template.contains("{z}"), template.contains("{x}"), template.contains("{y}") else {
            throw DownloadError.invalidTemplate
        }
        let session = self.session
        var completed = 0
        var downloadedBytes: Int64 = 0
        var iterator = coordinates.makeIterator()
        let workerCount = min(max(1, concurrency), coordinates.count)

        try await withThrowingTaskGroup(of: Int64.self) { group in
            for _ in 0..<workerCount {
                if let coordinate = iterator.next() {
                    group.addTask {
                        try await Self.downloadOne(
                            coordinate: coordinate,
                            template: template,
                            destination: destination,
                            session: session
                        )
                    }
                }
            }

            while let bytes = try await group.next() {
                if cancelled {
                    group.cancelAll()
                    throw CancellationError()
                }
                completed += 1
                downloadedBytes += bytes
                await progress(completed, coordinates.count, downloadedBytes)

                if let coordinate = iterator.next() {
                    group.addTask {
                        try await Self.downloadOne(
                            coordinate: coordinate,
                            template: template,
                            destination: destination,
                            session: session
                        )
                    }
                }
            }
        }
    }

    private nonisolated static func downloadOne(
        coordinate: TileCoordinate,
        template: String,
        destination: URL,
        session: URLSession
    ) async throws -> Int64 {
        let fileManager = FileManager.default
        let target = destination
            .appendingPathComponent("maps/openstreetmap")
            .appendingPathComponent(String(coordinate.z))
            .appendingPathComponent(String(coordinate.x))
            .appendingPathComponent("\(coordinate.y).png")

        if fileManager.fileExists(atPath: target.path) {
            return 0
        }

        let address = template
            .replacingOccurrences(of: "{z}", with: String(coordinate.z))
            .replacingOccurrences(of: "{x}", with: String(coordinate.x))
            .replacingOccurrences(of: "{y}", with: String(coordinate.y))
            .replacingOccurrences(of: "{s}", with: "a")
        guard let url = URL(string: address) else { throw DownloadError.invalidTemplate }

        var lastError: Error = DownloadError.invalidResponse(url)
        for attempt in 0..<3 {
            do {
                var request = URLRequest(url: url)
                request.setValue("image/png,image/*;q=0.9,*/*;q=0.1", forHTTPHeaderField: "Accept")
                let (data, response) = try await session.data(for: request)
                guard let http = response as? HTTPURLResponse,
                      (200...299).contains(http.statusCode),
                      !data.isEmpty else {
                    throw DownloadError.invalidResponse(url)
                }
                try fileManager.createDirectory(
                    at: target.deletingLastPathComponent(),
                    withIntermediateDirectories: true
                )
                try data.write(to: target, options: .atomic)
                return Int64(data.count)
            } catch {
                lastError = error
                if attempt < 2 {
                    try await Task.sleep(for: .milliseconds(400 * (attempt + 1)))
                }
            }
        }
        throw lastError
    }
}
