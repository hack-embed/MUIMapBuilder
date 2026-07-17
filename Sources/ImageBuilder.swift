import Foundation

enum ImageBuilderError: LocalizedError {
    case mountPointNotFound
    case diskIdentifierNotFound
    case outputMissing

    var errorDescription: String? {
        switch self {
        case .mountPointNotFound: return "无法找到临时镜像的挂载点。"
        case .diskIdentifierNotFound: return "无法找到临时镜像的磁盘编号。"
        case .outputMissing: return "IMG 文件生成失败。"
        }
    }
}

enum ImageBuilder {
    static func suggestedMegabytes(contentBytes: Int64) -> Int {
        let required = Double(contentBytes) * 1.25 + 96 * 1024 * 1024
        let megabytes = Int(ceil(required / 1024 / 1024))
        let choices = [512, 768, 950, 1536, 2048, 4096, 8192, 16384, 32768]
        return choices.first(where: { $0 >= megabytes }) ?? megabytes
    }

    static func directorySize(_ url: URL) -> Int64 {
        let keys: Set<URLResourceKey> = [.isRegularFileKey, .fileSizeKey]
        guard let enumerator = FileManager.default.enumerator(
            at: url,
            includingPropertiesForKeys: Array(keys),
            options: [.skipsHiddenFiles]
        ) else { return 0 }
        var total: Int64 = 0
        for case let fileURL as URL in enumerator {
            if let values = try? fileURL.resourceValues(forKeys: keys),
               values.isRegularFile == true {
                total += Int64(values.fileSize ?? 0)
            }
        }
        return total
    }

    static func build(from contentDirectory: URL, outputURL: URL, sizeMB: Int) throws {
        let fileManager = FileManager.default
        let tempRoot = fileManager.temporaryDirectory
            .appendingPathComponent("MUIMapBuilder-\(UUID().uuidString)", isDirectory: true)
        try fileManager.createDirectory(at: tempRoot, withIntermediateDirectories: true)
        defer { try? fileManager.removeItem(at: tempRoot) }

        let dmg = tempRoot.appendingPathComponent("MUI_MAP.dmg")
        _ = try ProcessRunner.run("/usr/bin/hdiutil", [
            "create", "-size", "\(sizeMB)m", "-fs", "MS-DOS",
            "-layout", "MBRSPUD", "-volname", "MUI_MAP", dmg.path
        ])

        let attachOutput = try ProcessRunner.run("/usr/bin/hdiutil", ["attach", dmg.path, "-nobrowse"])
        let lines = attachOutput.split(separator: "\n").map(String.init)
        guard let volumeLine = lines.first(where: { $0.contains("/Volumes/") }),
              let volumeRange = volumeLine.range(of: "/Volumes/") else {
            throw ImageBuilderError.mountPointNotFound
        }
        let mountPoint = String(volumeLine[volumeRange.lowerBound...])
        guard let diskToken = lines.first?.split(whereSeparator: \.isWhitespace).first else {
            throw ImageBuilderError.diskIdentifierNotFound
        }
        let diskIdentifier = String(diskToken)
        defer { _ = try? ProcessRunner.run("/usr/bin/hdiutil", ["detach", diskIdentifier]) }

        _ = try ProcessRunner.run("/usr/bin/ditto", [
            contentDirectory.path + "/",
            mountPoint + "/"
        ])
        _ = try ProcessRunner.run("/bin/sync", [])
        _ = try ProcessRunner.run("/usr/bin/hdiutil", ["detach", diskIdentifier])

        let convertedBase = tempRoot.appendingPathComponent("MUI_MAP_RAW")
        _ = try ProcessRunner.run("/usr/bin/hdiutil", [
            "convert", dmg.path, "-format", "UDRW", "-o", convertedBase.path
        ])
        let candidates = [
            convertedBase,
            URL(fileURLWithPath: convertedBase.path + ".dmg")
        ]
        guard let generated = candidates.first(where: { fileManager.fileExists(atPath: $0.path) }) else {
            throw ImageBuilderError.outputMissing
        }
        if fileManager.fileExists(atPath: outputURL.path) {
            try fileManager.removeItem(at: outputURL)
        }
        try fileManager.moveItem(at: generated, to: outputURL)
    }
}
