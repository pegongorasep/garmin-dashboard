// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "AhiCore",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "AhiCore", targets: ["AhiCore"])],
    targets: [
        .target(name: "AhiCore"),
        .testTarget(name: "AhiCoreTests", dependencies: ["AhiCore"]),
    ]
)
