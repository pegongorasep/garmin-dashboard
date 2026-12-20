import Foundation

/// A zone the person can pick for the monito (from the package's `monito_datos.js`).
public struct MonitoZone: Equatable {
    public let id: String
    public let name: String
    public init(id: String, name: String) { self.id = id; self.name = name }
}

/// What the page needs: zones and the initial one.
public struct MonitoData: Equatable {
    public let zones: [MonitoZone]
    public let initialZone: String?
    public init(zones: [MonitoZone], initialZone: String?) { self.zones = zones; self.initialZone = initialZone }
}

/// Pure rules of the local monito (port of Android `ReglasMonito`).
public enum MonitoRules {
    public static let htmlFile = "monito_salida.html"
    public static let dataFile = "monito_datos.js"
    public static let hashFile = ".hash"
    private static let dataPrefix = "window.AHI_MONITO_DATA = "

    /// Download only when the server hash differs from the stored one (or there is none).
    public static func shouldDownload(remote: String, local: String?) -> Bool { !remote.isEmpty && remote != local }

    /// A package file name must be a plain file name: never a path (no traversal out of the package folder).
    public static func validName(_ n: String) -> Bool {
        !n.isEmpty && n != "." && n != ".." && n != hashFile && !n.contains("/") && !n.contains("\\") && !n.contains("\u{0}")
    }

    /// `pose` for `AhiMonito.poner` from what the person is doing.
    public static func pose(_ g: Gait) -> String {
        switch g { case .still: return "quieto"; case .walk: return "camina"; case .run: return "corre" }
    }

    /// `lado` for `AhiMonito.poner` from the side the runner faces (+1 east/right, -1 west/left).
    public static func side(_ facing: Int) -> String { facing < 0 ? "izq" : "der" }

    /// The zone to show: the saved one if the package still has it, else the package's initial zone, else nil (page default).
    public static func chosenZone(saved: String?, _ d: MonitoData) -> String? {
        if let s = saved, d.zones.contains(where: { $0.id == s }) { return s }
        return d.initialZone
    }

    /// The picker is offered only with two or more zones.
    public static func shouldPick(_ d: MonitoData) -> Bool { d.zones.count >= 2 }

    /// Reads `window.AHI_MONITO_DATA = {...};` (what the server writes in `monito_datos.js`).
    public static func parseData(_ js: String) -> MonitoData? {
        let t = js.trimmingCharacters(in: .whitespacesAndNewlines)
        guard t.hasPrefix(dataPrefix) else { return nil }
        var body = String(t.dropFirst(dataPrefix.count)).trimmingCharacters(in: .whitespacesAndNewlines)
        if body.hasSuffix(";") { body.removeLast() }
        guard let data = body.data(using: .utf8), let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return nil }
        let zones = (j["zonas"] as? [[String: Any]] ?? []).compactMap { o -> MonitoZone? in
            guard let id = o["id"] as? String, !id.isEmpty else { return nil }
            return MonitoZone(id: id, name: o["nombre"] as? String ?? id)
        }
        let initial = (j["zona_inicial"] as? String).flatMap { $0.isEmpty ? nil : $0 }
        return MonitoData(zones: zones, initialZone: initial)
    }

    /// +1 faces right, -1 left (east / west); with little progress or no east-west heading, `previous`
    /// (port of Android `Lados.de`; the route is smoothed and turned into local meters first).
    public static func facing(_ points: [GpsPoint], previous: Int) -> Int {
        let m = localMeters(smooth(points))
        guard m.count >= 2, let end = m.last else { return previous }
        guard let ref = m.reversed().first(where: { (end.0 - $0.0) * (end.0 - $0.0) + (end.1 - $0.1) * (end.1 - $0.1) >= 8.0 * 8.0 }) else { return previous }
        let dx = end.0 - ref.0
        return abs(dx) < 1.0 ? previous : (dx > 0 ? 1 : -1)
    }

    /// Moving average of `window` points (odd); at the ends it uses the ones that exist.
    static func smooth(_ p: [GpsPoint], window: Int = 5) -> [GpsPoint] {
        if p.count < 3 { return p }
        let r = window / 2
        return p.indices.map { i in
            let lo = max(0, i - r), hi = min(p.count - 1, i + r)
            let n = Double(hi - lo + 1)
            let la = p[lo...hi].reduce(0.0) { $0 + $1.lat } / n
            let lo2 = p[lo...hi].reduce(0.0) { $0 + $1.lon } / n
            return GpsPoint(tMs: p[i].tMs, lat: la, lon: lo2, accuracy: p[i].accuracy, alt: p[i].alt)
        }
    }

    /// Equirectangular, origin at the first point: (x east, y north).
    static func localMeters(_ p: [GpsPoint]) -> [(Double, Double)] {
        guard let o = p.first else { return [] }
        let k = cos(o.lat * .pi / 180)
        return p.map { (($0.lon - o.lon) * 111_195.0 * k, ($0.lat - o.lat) * 111_195.0) }
    }
}

/// The package folder on disk: `monito/` with every file plus a `.hash` file. Swapped whole, never half-written (port of `CarpetaMonito`).
public struct MonitoFolder {
    public let base: URL
    public init(base: URL) { self.base = base }

    public var dir: URL { base.appendingPathComponent("monito", isDirectory: true) }
    private var newDir: URL { base.appendingPathComponent("monito.nuevo", isDirectory: true) }
    private var oldDir: URL { base.appendingPathComponent("monito.viejo", isDirectory: true) }

    public func hash() -> String? {
        let h = (try? String(contentsOf: dir.appendingPathComponent(MonitoRules.hashFile), encoding: .utf8))?
            .trimmingCharacters(in: .whitespacesAndNewlines)
        return h.flatMap { $0.isEmpty ? nil : $0 }
    }

    /// Usable package: the page and its data are there and a hash was stored.
    public func isReady() -> Bool {
        let fm = FileManager.default
        return hash() != nil && fm.fileExists(atPath: dir.appendingPathComponent(MonitoRules.htmlFile).path)
            && fm.fileExists(atPath: dir.appendingPathComponent(MonitoRules.dataFile).path)
    }

    public func data() -> MonitoData? {
        (try? String(contentsOf: dir.appendingPathComponent(MonitoRules.dataFile), encoding: .utf8)).flatMap(MonitoRules.parseData)
    }

    /// Writes the package to a temp folder and renames it over `monito/`. On any failure the old folder stays. Returns success.
    @discardableResult
    public func install(_ p: MonitoPackage) -> Bool {
        guard !p.files.isEmpty, p.files.keys.allSatisfy(MonitoRules.validName), p.files[MonitoRules.htmlFile] != nil else { return false }
        let fm = FileManager.default
        do {
            try? fm.removeItem(at: newDir)
            try? fm.removeItem(at: oldDir)
            try fm.createDirectory(at: newDir, withIntermediateDirectories: true)
            for (name, text) in p.files { try text.write(to: newDir.appendingPathComponent(name), atomically: true, encoding: .utf8) }
            try p.hash.write(to: newDir.appendingPathComponent(MonitoRules.hashFile), atomically: true, encoding: .utf8)
            let had = fm.fileExists(atPath: dir.path)
            if had { try fm.moveItem(at: dir, to: oldDir) }
            do { try fm.moveItem(at: newDir, to: dir) } catch {
                if had { try? fm.moveItem(at: oldDir, to: dir) }   // put the old one back
                try? fm.removeItem(at: newDir)
                return false
            }
            try? fm.removeItem(at: oldDir)
            return true
        } catch {
            try? fm.removeItem(at: newDir)
            if !fm.fileExists(atPath: dir.path), fm.fileExists(atPath: oldDir.path) { try? fm.moveItem(at: oldDir, to: dir) }
            return false
        }
    }
}
