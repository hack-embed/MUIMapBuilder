// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MUIMapBuilder",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(
            name: "MUIMapBuilder",
            path: "Sources"
        )
    ]
)
