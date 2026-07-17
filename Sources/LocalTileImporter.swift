import Foundation

enum LocalTileImporter {
    static func tileRoot(for selectedFolder: URL) -> URL {
        let fileManager = FileManager.default
        let maps = selectedFolder.appendingPathComponent("maps")
        let fixedCandidates = [
            maps.appendingPathComponent("openstreetmap"),
            selectedFolder.appendingPathComponent("openstreetmap")
        ]
        if let fixed = fixedCandidates.first(where: {
            fileManager.fileExists(atPath: $0.path)
        }) {
            return fixed
        }
        if fileManager.fileExists(atPath: maps.path),
           let styles = try? fileManager.contentsOfDirectory(
            at: maps,
            includingPropertiesForKeys: [.isDirectoryKey],
            options: [.skipsHiddenFiles]
           ),
           let firstStyle = styles.first(where: {
               (try? $0.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) == true
           }) {
            return firstStyle
        }
        return selectedFolder
    }

    static func merge(from selectedFolder: URL, into job: URL) throws {
        let source = tileRoot(for: selectedFolder)
        let destination = job.appendingPathComponent("maps/openstreetmap")
        try FileManager.default.createDirectory(at: destination, withIntermediateDirectories: true)
        _ = try ProcessRunner.run("/usr/bin/ditto", [
            source.path + "/",
            destination.path + "/"
        ])
    }

    static func summary(for selectedFolder: URL) -> (files: Int, bytes: Int64) {
        let root = tileRoot(for: selectedFolder)
        let keys: Set<URLResourceKey> = [.isRegularFileKey, .fileSizeKey]
        guard let enumerator = FileManager.default.enumerator(
            at: root,
            includingPropertiesForKeys: Array(keys),
            options: [.skipsHiddenFiles]
        ) else { return (0, 0) }

        var files = 0
        var bytes: Int64 = 0
        for case let url as URL in enumerator {
            guard ["png", "jpg", "jpeg"].contains(url.pathExtension.lowercased()),
                  let values = try? url.resourceValues(forKeys: keys),
                  values.isRegularFile == true else { continue }
            files += 1
            bytes += Int64(values.fileSize ?? 0)
        }
        return (files, bytes)
    }
}
