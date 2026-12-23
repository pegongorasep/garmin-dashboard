import Foundation

/// What the server decides about the sync (`fuentes` in the version check and in every upload answer, docs/PLAN_APP_OBEDECE.md).
/// Every number is clamped to a safe range; a missing or malformed one is the compiled default, unknown keys are ignored.
/// Port of Android `SyncConfig`.
public struct SyncConfig: Equatable {
    public static let defaultRescanDays = 30
    public static let defaultBatch = 20
    public static let defaultPeriodicMinutes = 15
    public static let defaultMinBpm = 25
    public static let defaultMaxBpm = 250
    private static let maxExtras = 20
    private static let maxExtraName = 80

    /// false = the kill switch: read nothing from HealthKit and upload nothing.
    public var activa: Bool
    public var maxRescanDays: Int
    public var batch: Int
    public var periodicMinutes: Int
    public var minBpm: Int
    public var maxBpm: Int
    /// Keys of `HKWorkout.metadata` the server wants (at most 20 short names).
    public var extras: [String]
    /// The «read the last days again» order: `fuentes.releer`, else the top-level `releer`. Not stored with the numbers.
    public var rescan: RescanRequest?
    /// The «send a diagnostic now» order id.
    public var diagnosticId: Int?
    /// The answer carried a `fuentes` object (false = old server or an answer without it: keep what was stored).
    public var fromServer: Bool

    public init(activa: Bool = true, maxRescanDays: Int = defaultRescanDays, batch: Int = defaultBatch,
                periodicMinutes: Int = defaultPeriodicMinutes, minBpm: Int = defaultMinBpm, maxBpm: Int = defaultMaxBpm,
                extras: [String] = [], rescan: RescanRequest? = nil, diagnosticId: Int? = nil, fromServer: Bool = false) {
        self.activa = activa; self.maxRescanDays = maxRescanDays; self.batch = batch; self.periodicMinutes = periodicMinutes
        self.minBpm = minBpm; self.maxBpm = maxBpm; self.extras = extras; self.rescan = rescan
        self.diagnosticId = diagnosticId; self.fromServer = fromServer
    }

    /// The part that is kept between runs, in the same shape the server sends it (the diagnostic id too: a version check may learn
    /// it, a run obeys it).
    public func stored() -> [String: Any] {
        var out: [String: Any] = [
            "activa": activa, "max_dias_releer": maxRescanDays, "lote": batch, "cada_min": periodicMinutes,
            "fc_min": minBpm, "fc_max": maxBpm, "extras": extras,
        ]
        if let diagnosticId { out["diagnostico"] = ["id": diagnosticId] }
        return out
    }

    /// `root` is a whole answer body: `fuentes` inside it, `releer` at the top as the fallback.
    public static func parse(_ root: [String: Any]) -> SyncConfig {
        let f = root["fuentes"] as? [String: Any]
        let rescan = (f.flatMap { AppAPI.rescanRequest($0) }) ?? AppAPI.rescanRequest(root)
        guard let f else { return SyncConfig(rescan: rescan) }
        var minBpm = number(f, "fc_min", defaultMinBpm, 20, 260)
        var maxBpm = number(f, "fc_max", defaultMaxBpm, 20, 260)
        if minBpm >= maxBpm { minBpm = defaultMinBpm; maxBpm = defaultMaxBpm }
        let diagnostic = ((f["diagnostico"] as? [String: Any])?["id"]).flatMap(integer).flatMap { $0 >= 0 ? $0 : nil }
        return SyncConfig(
            activa: (f["activa"] as? NSNumber).flatMap { isBool($0) ? $0.boolValue : nil } ?? true,
            maxRescanDays: number(f, "max_dias_releer", defaultRescanDays, 1, 90),
            batch: number(f, "lote", defaultBatch, 1, 50),
            periodicMinutes: number(f, "cada_min", defaultPeriodicMinutes, 15, 1440),
            minBpm: minBpm, maxBpm: maxBpm, extras: names(f["extras"]), rescan: rescan, diagnosticId: diagnostic, fromServer: true)
    }

    /// A JSON number (a boolean is not one), cut to a whole number toward zero.
    private static func integer(_ value: Any?) -> Int? {
        guard let n = value as? NSNumber, !isBool(n), n.doubleValue.isFinite else { return nil }
        return Int(max(-1e9, min(1e9, n.doubleValue.rounded(.towardZero))))
    }

    private static func number(_ o: [String: Any], _ key: String, _ fallback: Int, _ low: Int, _ high: Int) -> Int {
        max(low, min(high, integer(o[key]) ?? fallback))
    }

    private static func isBool(_ n: NSNumber) -> Bool { CFGetTypeID(n) == CFBooleanGetTypeID() }

    private static func names(_ value: Any?) -> [String] {
        let all = (value as? [Any] ?? []).compactMap { $0 as? String }
        return Array(all.filter { !$0.isEmpty && $0.count <= maxExtraName }.prefix(maxExtras))
    }
}

/// What the version check does with the `fuentes` of its answer: keep the numbers, remember or obey the orders (port of Android
/// `VersionOrders`).
public enum VersionOrders {
    /// True = a sync should start now (a re-read or a diagnostic is pending and the kill switch is off). Not connected = only the numbers are kept.
    public static func fromVersionBody(_ store: SyncStore, _ body: Data, now: Date) -> Bool {
        guard let json = (try? JSONSerialization.jsonObject(with: body)) as? [String: Any] else { return false }
        let config = SyncConfig.parse(json)
        if config.fromServer { store.syncConfig = config }
        guard store.connected, store.token != nil else { return false }
        var start = false
        if let request = config.rescan, RescanRule.apply(store, request, now: now) { start = true }
        if let id = config.diagnosticId, DiagnosticRule.observe(store, id, connecting: false) { start = true }
        return start && store.syncConfig.activa
    }
}
