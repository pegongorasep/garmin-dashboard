import Foundation

/// A pause in epoch milliseconds (port of Android `Pausa`).
public struct EpochPause: Equatable {
    public let startMs: Int64
    public let endMs: Int64?
    public init(startMs: Int64, endMs: Int64?) { self.startMs = startMs; self.endMs = endMs }
}

/// One GPS point as the app keeps it on disk. `tMs` is relative to the start of the outing (Android `PuntoGps`).
public struct GpsPoint: Equatable {
    public let tMs: Int64
    public let lat: Double
    public let lon: Double
    public let accuracy: Double
    public let alt: Double?
    public init(tMs: Int64, lat: Double, lon: Double, accuracy: Double, alt: Double?) {
        self.tMs = tMs; self.lat = lat; self.lon = lon; self.accuracy = accuracy; self.alt = alt
    }
    public init(_ f: Fix) { self.init(tMs: f.tMs, lat: f.lat, lon: f.lon, accuracy: f.accuracyM, alt: f.altM) }
    public var fix: Fix { Fix(tMs: tMs, lat: lat, lon: lon, accuracyM: accuracy, altM: alt) }
}

/// The state of one outing (`state.json`; port of Android `EstadoSalida`). Times are epoch milliseconds.
public struct OutingState: Equatable {
    public let id: String
    public let startMs: Int64
    public let zone: String
    public var pauses: [EpochPause] = []
    public var endedMs: Int64?
    /// The person tapped Save: it can (and must) be uploaded.
    public var saved = false
    /// The GPS numbers this outing started with: they do not change halfway, and a recovered outing keeps them.
    public var rules = OutingRules()

    public init(id: String, startMs: Int64, zone: String, rules: OutingRules = OutingRules()) {
        self.id = id; self.startMs = startMs; self.zone = zone; self.rules = rules
    }

    public var isPaused: Bool { endedMs == nil && pauses.last.map { $0.endMs == nil } == true }
    public var isFinished: Bool { endedMs != nil }

    public func pausing(_ now: Int64) -> OutingState {
        if isPaused || isFinished { return self }
        var s = self
        s.pauses.append(EpochPause(startMs: now, endMs: nil))
        return s
    }

    public func resuming(_ now: Int64) -> OutingState {
        guard isPaused, let last = pauses.last else { return self }
        var s = self
        s.pauses[s.pauses.count - 1] = EpochPause(startMs: last.startMs, endMs: max(now, last.startMs))
        return s
    }

    public func finishing(_ now: Int64) -> OutingState {
        if isFinished { return self }
        let end = max(now, startMs)
        var s = self
        s.pauses = pauses.map { $0.endMs == nil ? EpochPause(startMs: $0.startMs, endMs: max(end, $0.startMs)) : $0 }
        s.endedMs = end
        return s
    }

    /// The process died: the time between the last point and now counts as a pause.
    public func recovering(lastMs: Int64, now: Int64) -> OutingState {
        if isPaused || isFinished || now <= lastMs { return self }
        var s = self
        s.pauses.append(EpochPause(startMs: lastMs, endMs: now))
        return s
    }

    /// Time without pauses, up to `now` (or up to the end when it already finished).
    public func activeMs(_ now: Int64) -> Int64 {
        let end = endedMs ?? now
        var total = end - startMs
        for p in pauses {
            let start = max(p.startMs, startMs)
            let stop = min(p.endMs ?? end, end)
            if stop > start { total -= stop - start }
        }
        return max(total, 0)
    }

    /// The pauses in time since the start of the outing, for the engine.
    public var enginePauses: [PauseSpan] {
        pauses.map { PauseSpan(startMs: $0.startMs - startMs, endMs: $0.endMs.map { $0 - startMs }) }
    }

    /// The outing as it was saved: the same result live, after the app comes back and in the summary.
    public func replay(_ points: [GpsPoint]) -> OutingEngine {
        OutingEngine.replay(fixes: points.map(\.fix), pauses: enginePauses, rules: rules)
    }

    // MARK: JSON

    public func toJSON() -> [String: Any] {
        [
            "id": id, "inicio_ms": startMs, "zona": zone,
            "pausas": pauses.map { [$0.startMs, $0.endMs as Any] as [Any] },
            "terminada_ms": endedMs as Any? ?? NSNull(),
            "guardada": saved,
            "rules": GpsRulesJSON.toJSON(rules),
        ]
    }

    public static func fromJSON(_ j: [String: Any]) -> OutingState? {
        guard let id = j["id"] as? String, !id.isEmpty, let start = (j["inicio_ms"] as? NSNumber)?.int64Value else { return nil }
        let zone = (j["zona"] as? String).flatMap { $0.isEmpty ? nil : $0 } ?? "UTC"
        var s = OutingState(id: id, startMs: start, zone: zone)
        for item in j["pausas"] as? [[Any]] ?? [] {
            guard item.count == 2, let a = (item[0] as? NSNumber)?.int64Value else { continue }
            s.pauses.append(EpochPause(startMs: a, endMs: (item[1] as? NSNumber)?.int64Value))
        }
        s.endedMs = (j["terminada_ms"] as? NSNumber)?.int64Value
        s.saved = j["guardada"] as? Bool ?? false
        if let r = j["rules"] as? [String: Any], let rules = GpsRulesJSON.parse(r) { s.rules = rules }
        return s
    }
}

/// The JSON of the GPS numbers: `{version, rules: {key: number}}`. The same shape is served at `GET /api/app/gps`,
/// kept in the preferences and saved with each outing (port of Android `GpsRulesJson`).
public enum GpsRulesJSON {
    /// The rules in `j`; a value outside its range keeps the compiled default. Nil when `j` is not rules at all.
    public static func parse(_ j: [String: Any]) -> OutingRules? {
        let version = (j["version"] as? NSNumber)?.intValue ?? 0
        guard version >= 1, let numbers = j["rules"] as? [String: Any] else { return nil }
        var values: [String: Double] = [:]
        for (k, v) in numbers { if let n = (v as? NSNumber)?.doubleValue { values[k] = n } }
        return OutingRules.fromValues(version: version, values: values)
    }

    public static func toJSON(_ rules: OutingRules) -> [String: Any] {
        var numbers: [String: Any] = [:]
        for (k, v) in rules.toValues() { numbers[k] = v }
        return ["version": rules.version, "rules": numbers]
    }
}

/// The outing folder `outings/<uuid>/` with `state.json` and `points.csv` (one line per point, append only).
/// Port of Android `CarpetaSalida`.
public struct OutingFolder {
    public let dir: URL
    public init(dir: URL) { self.dir = dir }

    private var stateFile: URL { dir.appendingPathComponent("state.json") }
    private var pointsFile: URL { dir.appendingPathComponent("points.csv") }

    public func saveState(_ s: OutingState) {
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        guard let data = try? JSONSerialization.data(withJSONObject: s.toJSON(), options: [.sortedKeys]) else { return }
        try? data.write(to: stateFile, options: .atomic)
    }

    public func readState() -> OutingState? {
        guard let data = try? Data(contentsOf: stateFile),
              let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return nil }
        return OutingState.fromJSON(j)
    }

    public func append(_ p: GpsPoint) {
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let line = Data((Self.line(p) + "\n").utf8)
        if let h = try? FileHandle(forWritingTo: pointsFile) {
            defer { try? h.close() }
            _ = try? h.seekToEnd()
            try? h.write(contentsOf: line)
        } else {
            try? line.write(to: pointsFile)
        }
    }

    /// Reads the points; a broken line (a cut halfway through writing) is ignored.
    public func readPoints() -> [GpsPoint] {
        guard let text = try? String(contentsOf: pointsFile, encoding: .utf8) else { return [] }
        return text.split(separator: "\n").compactMap { Self.parse(String($0)) }
    }

    public func delete() { try? FileManager.default.removeItem(at: dir) }

    public static func root(_ base: URL) -> URL { base.appendingPathComponent("outings", isDirectory: true) }

    public static func all(_ base: URL) -> [OutingFolder] {
        let items = (try? FileManager.default.contentsOfDirectory(at: root(base), includingPropertiesForKeys: [.isDirectoryKey])) ?? []
        return items.filter { (try? $0.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) == true }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }.map(OutingFolder.init)
    }

    /// The first outing on disk that was never finished (running or recoverable), with its folder.
    public static func firstUnfinished(_ base: URL) -> (OutingFolder, OutingState)? {
        for f in all(base) { if let s = f.readState(), !s.isFinished { return (f, s) } }
        return nil
    }

    public static func line(_ p: GpsPoint) -> String {
        "\(p.tMs),\(p.lat),\(p.lon),\(p.accuracy),\(p.alt.map { "\($0)" } ?? "")"
    }

    public static func parse(_ line: String) -> GpsPoint? {
        let c = line.split(separator: ",", omittingEmptySubsequences: false).map(String.init)
        guard c.count == 5, let t = Int64(c[0]), let la = Double(c[1]), let lo = Double(c[2]), let ac = Double(c[3]) else { return nil }
        if c[4].isEmpty { return GpsPoint(tMs: t, lat: la, lon: lo, accuracy: ac, alt: nil) }
        guard let alt = Double(c[4]) else { return nil }
        return GpsPoint(tMs: t, lat: la, lon: lo, accuracy: ac, alt: alt)
    }
}
