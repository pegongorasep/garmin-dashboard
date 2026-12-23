import Foundation
import HealthKit

/// One sleep sample as HealthKit stores it: the raw `HKCategoryValueSleepAnalysis` value and who wrote it.
public struct RawSleep: Equatable {
    public var value: Int
    public var start: Date
    public var end: Date
    public var app: String
    public init(value: Int, start: Date, end: Date, app: String) { self.value = value; self.start = start; self.end = end; self.app = app }
}

/// One HRV (SDNN) sample in milliseconds.
public struct HrvSample: Equatable {
    public var time: Date
    public var ms: Double
    public init(time: Date, ms: Double) { self.time = time; self.ms = ms }
}

/// What HealthKit gives the sleep sync; the real one is `HealthKitSource` (app target), tests use a fake.
public protocol SleepGateway: AnyObject {
    /// Every sample that touches the window, any order.
    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep]
    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample]
    /// True while the system has not asked about sleep and HRV yet (it never says what was answered).
    func shouldAskSleep() async -> Bool
}

/// What was read for one window.
public struct SleepSnapshot: Equatable {
    public var from: Date
    public var sleep: [RawSleep]
    public var hrv: [HrvSample]
}

/// The pure parts of the `/api/app/sueno` upload (docs/PLAN_SUENO.md).
public enum SleepUpload {
    public static let firstDays = 30
    public static let laterDays = 3
    public static let maxItems = 6000
    public static let maxApp = 80

    /// 30 days until one upload got through, then 3.
    public static func windowStart(now: Date, sent: Bool) -> Date {
        now.addingTimeInterval(-Double(sent ? laterDays : firstDays) * 86400)
    }

    /// HealthKit sleep value to the server's name; nil = unknown value, not sent.
    public static func kind(_ value: Int) -> String? {
        switch HKCategoryValueSleepAnalysis(rawValue: value) {
        case .inBed: return "cama"
        case .awake: return "despierto"
        case .asleepCore: return "ligero"
        case .asleepDeep: return "profundo"
        case .asleepREM: return "rem"
        case .asleepUnspecified: return "dormido"
        default: return nil
        }
    }

    /// The request body; nil when there is nothing to send. Over the server's limit the newest items are kept and `desde`
    /// moves up to the oldest one kept, so the server does not rebuild a night from half of its samples.
    public static func body(_ snapshot: SleepSnapshot, zone: String) -> [String: Any]? {
        var from = snapshot.from
        var sleep = snapshot.sleep.filter { kind($0.value) != nil && $0.end > $0.start }.sorted { $0.start < $1.start }
        var hrv = snapshot.hrv.filter { $0.ms.isFinite && $0.ms > 0 }.sorted { $0.time < $1.time }
        if sleep.count > maxItems { sleep = Array(sleep.suffix(maxItems)); from = max(from, sleep[0].start) }
        if hrv.count > maxItems { hrv = Array(hrv.suffix(maxItems)); from = max(from, hrv[0].time) }
        if sleep.isEmpty && hrv.isEmpty { return nil }
        let intervals: [[Any]] = sleep.map { s in
            [kind(s.value) ?? "", Int(s.start.timeIntervalSince1970), Int(s.end.timeIntervalSince1970), String(s.app.prefix(maxApp))]
        }
        let samples: [[Any]] = hrv.map { [Int($0.time.timeIntervalSince1970), ($0.ms * 10).rounded() / 10] }
        return ["fuente": "apple", "zona": zone, "desde": ISO8601DateFormatter().string(from: from),
                "sueno": intervals, "vfc": samples, "vfc_tipo": "sdnn"]
    }

    /// The sleep keys of the diagnostic (scalars and short lists only).
    public static func diagnostics(_ snapshot: SleepSnapshot, shouldAsk: Bool) -> [String: Any] {
        var counts: [String: Int] = [:]
        for s in snapshot.sleep { counts[s.app, default: 0] += 1 }
        let origins = counts.sorted { $0.value == $1.value ? $0.key < $1.key : $0.value > $1.value }
        var d: [String: Any] = [
            "sueno_intervalos": snapshot.sleep.count,
            "sueno_tipos": Set(snapshot.sleep.compactMap { kind($0.value) }).sorted(),
            "sueno_origenes": origins.prefix(5).map { "\(String($0.key.suffix(70))):\($0.value)" },
            "vfc_muestras": snapshot.hrv.count,
        ]
        if shouldAsk { d["sueno_pedir"] = "si" }
        return d
    }
}

public enum SleepResult: Equatable {
    case notConnected
    case nothing
    case sent
    case failed(String)
    case otherAccount
    /// The server's kill switch is on: nothing was read and nothing was uploaded.
    case paused
}

/// The sleep and HRV sync, apart from the workouts one: whatever happens here never touches the workout token or errors.
/// It reads the whole window every time (the server is idempotent). Make one per run: it reads HealthKit once.
public final class SleepSync {
    private static let lock = RunLock()

    private let hk: SleepGateway
    private let store: SyncStore
    private let uploader: Uploader
    private let zone: () -> TimeZone
    private let now: () -> Date
    private var cached: SleepSnapshot?

    public init(hk: SleepGateway, store: SyncStore, uploader: Uploader,
                zone: @escaping () -> TimeZone = { TimeZone.current }, now: @escaping () -> Date = { Date() }) {
        self.hk = hk; self.store = store; self.uploader = uploader; self.zone = zone; self.now = now
    }

    /// For the diagnostic that goes with the activities upload; empty when HealthKit cannot be read now.
    public func diagnostics() async -> [String: Any] {
        guard let snapshot = try? await snapshot() else { return [:] }
        return SleepUpload.diagnostics(snapshot, shouldAsk: await hk.shouldAskSleep())
    }

    public func run() async -> SleepResult {
        await Self.lock.acquire()
        let r = await runLocked()
        await Self.lock.release()
        return r
    }

    private func runLocked() async -> SleepResult {
        if !store.connected { return .notConnected }
        if !store.syncConfig.activa { return .paused }
        let snapshot: SleepSnapshot
        do { snapshot = try await self.snapshot() } catch { return .failed(SourceSync.errorCode(error)) }
        guard let body = SleepUpload.body(snapshot, zone: zone().identifier) else { return .nothing }
        switch await uploader.upload(body) {
        case .ok:
            if store.connected { store.sleepSent = true }
            return .sent
        case .retry(let code), .rejected(let code): return .failed(code)
        case .otherAccount:
            ConnectionLifecycle.signOut(store)
            return .otherAccount
        }
    }

    /// A type that was never asked about counts as empty; any other read error (e.g. the phone is locked) stops the run,
    /// so half a night is never sent.
    private func snapshot() async throws -> SleepSnapshot {
        if let cached { return cached }
        let t = now()
        let from = SleepUpload.windowStart(now: t, sent: store.sleepSent)
        let sleep = try await Self.emptyIfNotAsked { try await self.hk.sleepSamples(from: from, to: t) }
        let hrv = try await Self.emptyIfNotAsked { try await self.hk.hrvSamples(from: from, to: t) }
        let snapshot = SleepSnapshot(from: from, sleep: sleep, hrv: hrv)
        cached = snapshot
        return snapshot
    }

    private static func emptyIfNotAsked<T>(_ read: () async throws -> [T]) async throws -> [T] {
        do { return try await read() } catch {
            let ns = error as NSError
            if ns.domain == HKError.errorDomain && ns.code == HKError.errorAuthorizationNotDetermined.rawValue { return [] }
            throw error
        }
    }
}
