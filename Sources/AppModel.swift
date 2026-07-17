import Foundation
import SwiftUI
import AppKit

enum TileProviderChoice: String, CaseIterable, Identifiable {
    case geoapify
    case custom
    case localOnly

    var id: String { rawValue }
}

@MainActor
final class AppModel: ObservableObject {
    @Published var language: AppLanguage {
        didSet {
            UserDefaults.standard.set(language.rawValue, forKey: "appLanguage")
            if !isWorking {
                status = t("initialStatus")
            }
        }
    }
    @Published var bounds = GeoBounds.shenzhen
    @Published var minZoom = 7
    @Published var maxZoom = 16
    @Published var averageTileKB = 12.0
    @Published var includeBaseMap = true
    @Published var providerChoice = TileProviderChoice.geoapify
    @Published var geoapifyAPIKey = ""
    @Published var sourceTemplate = "https://example.com/tiles/{z}/{x}/{y}.png"
    @Published var localTileFolder: URL?
    @Published var localTileFiles = 0
    @Published var localTileBytes: Int64 = 0
    @Published var status = ""
    @Published var progress = 0.0
    @Published var isWorking = false
    @Published var downloadedBytes: Int64 = 0
    @Published var outputURL: URL?

    private let downloader = TileDownloader()

    init() {
        language = AppLanguage(
            rawValue: UserDefaults.standard.string(forKey: "appLanguage") ?? ""
        ) ?? .chinese
        status = L10n.text("initialStatus", language: language)
    }

    func t(_ key: String) -> String {
        L10n.text(key, language: language)
    }

    func providerName(_ provider: TileProviderChoice) -> String {
        switch provider {
        case .geoapify: return t("geoapifyProvider")
        case .custom: return t("customProvider")
        case .localOnly: return t("localProvider")
        }
    }

    var estimate: TileEstimate {
        TileMath.estimate(
            bounds: bounds,
            minZoom: minZoom,
            maxZoom: maxZoom,
            averageTileKB: averageTileKB,
            includeBaseMap: includeBaseMap
        )
    }

    var coordinateSummary: String {
        String(
            format: "\(t("north")) %.5f  \(t("south")) %.5f  \(t("east")) %.5f  \(t("west")) %.5f",
            bounds.north, bounds.south, bounds.east, bounds.west
        )
    }

    var sourcePolicyWarning: String? {
        switch providerChoice {
        case .geoapify:
            if geoapifyAPIKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                return t("needAPIKey")
            }
        case .custom:
            if !sourceTemplate.contains("{z}") ||
                !sourceTemplate.contains("{x}") ||
                !sourceTemplate.contains("{y}") {
                return t("badXYZ")
            }
        case .localOnly:
            if localTileFolder == nil { return t("needLocal") }
        }
        return nil
    }

    var resolvedSourceTemplate: String {
        switch providerChoice {
        case .geoapify:
            let key = geoapifyAPIKey.trimmingCharacters(in: .whitespacesAndNewlines)
            return "https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}.png?apiKey=\(key)"
        case .custom:
            return sourceTemplate
        case .localOnly:
            return ""
        }
    }

    var providerHelp: String {
        switch providerChoice {
        case .geoapify:
            return t("geoapifyHelp")
        case .custom:
            return t("customHelp")
        case .localOnly:
            return t("localOnlyHelp")
        }
    }

    private func writeAttribution(to job: URL) throws {
        let text: String
        switch providerChoice {
        case .geoapify:
            text = """
            Map tiles: © Geoapify, © OpenMapTiles
            Map data: © OpenStreetMap contributors
            https://www.geoapify.com/
            https://www.openstreetmap.org/copyright
            """
        case .custom:
            text = """
            Custom XYZ map source selected by the user.
            The user is responsible for the source license and required attribution.
            Base map data: © OpenStreetMap contributors
            https://www.openstreetmap.org/copyright
            """
        case .localOnly:
            text = """
            Local map tiles selected by the user.
            The user is responsible for the source license and required attribution.
            Base map data: © OpenStreetMap contributors
            https://www.openstreetmap.org/copyright
            """
        }
        try text.write(
            to: job.appendingPathComponent("ATTRIBUTION.txt"),
            atomically: true,
            encoding: .utf8
        )
    }

    func cancel() {
        Task { await downloader.cancel() }
    }

    func chooseLocalTileFolder() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.prompt = language == .chinese ? "选择" : "Choose"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        localTileFolder = url
        let summary = LocalTileImporter.summary(for: url)
        localTileFiles = summary.files
        localTileBytes = summary.bytes
    }

    func removeLocalTileFolder() {
        localTileFolder = nil
        localTileFiles = 0
        localTileBytes = 0
    }

    func buildImage() {
        guard !isWorking else { return }
        if let warning = sourcePolicyWarning {
            status = warning
            return
        }
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.init(filenameExtension: "img")!]
        panel.nameFieldStringValue = "MUI_MAP_\(minZoom)-\(maxZoom).img"
        panel.canCreateDirectories = true
        guard panel.runModal() == .OK, let destination = panel.url else { return }

        isWorking = true
        progress = 0
        downloadedBytes = 0
        outputURL = nil
        status = t("preparing")

        Task {
            do {
                await downloader.reset()
                let job = FileManager.default.temporaryDirectory
                    .appendingPathComponent("MUIMapJob-\(UUID().uuidString)", isDirectory: true)
                try FileManager.default.createDirectory(at: job, withIntermediateDirectories: true)
                defer { try? FileManager.default.removeItem(at: job) }

                if includeBaseMap {
                    status = t("baseMap")
                    let cache = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
                        .appendingPathComponent("MUIMapBuilder", isDirectory: true)
                    try await downloader.prepareBaseMap(cacheDirectory: cache, destination: job)
                }

                if let localTileFolder {
                    status = t("mergeLocal")
                    try LocalTileImporter.merge(from: localTileFolder, into: job)
                }

                let coordinates = TileMath.coordinates(
                    bounds: bounds,
                    minZoom: minZoom,
                    maxZoom: maxZoom
                )
                try writeAttribution(to: job)
                if providerChoice != .localOnly {
                    status = "\(t("startDownload")) \(coordinates.count.formatted())"
                    try await downloader.download(
                        coordinates: coordinates,
                        template: resolvedSourceTemplate,
                        destination: job
                    ) { completed, total, bytes in
                        await MainActor.run {
                            self.progress = total == 0 ? 0 : Double(completed) / Double(total) * 0.85
                            self.downloadedBytes = bytes
                            self.status = "\(self.t("downloadTiles")) \(completed.formatted()) / \(total.formatted())"
                        }
                    }
                }

                status = t("buildImage")
                let contentBytes = ImageBuilder.directorySize(job)
                let sizeMB = ImageBuilder.suggestedMegabytes(contentBytes: contentBytes)
                progress = 0.9
                try await Task.detached {
                    try ImageBuilder.build(from: job, outputURL: destination, sizeMB: sizeMB)
                }.value

                progress = 1
                outputURL = destination
                status = "\(t("complete"))：\(destination.lastPathComponent)"
                NSWorkspace.shared.activateFileViewerSelecting([destination])
            } catch is CancellationError {
                status = t("cancelled")
            } catch {
                status = "\(t("failed"))：\(error.localizedDescription)"
            }
            isWorking = false
        }
    }
}
