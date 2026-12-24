import Foundation
import HealthKit

/// A new visible run or walk the server reported in the upload response (`avisar`).
public struct NewActivity: Equatable {
    public var type: String
    public var km: Double
    public init(_ type: String, _ km: Double) { self.type = type; self.km = km }
}

/// The server asking every app to read the last `days` days again (`releer` in the upload answer; docs/PLAN_PAUSAS.md).
public struct RescanRequest: Equatable {
    public var id: Int
    public var days: Int
    public init(id: Int, days: Int) { self.id = id; self.days = days }
}

public enum UploadResult: Equatable {
    /// `rescan` is nil on old servers that do not send `releer`.
    /// `config` is nil when the answer has no `fuentes` (old servers): the stored one stays.
    case ok([NewActivity], rescan: RescanRequest? = nil, config: SyncConfig? = nil)
    /// Network, server, rate limit or expired session: try again later, keep everything.
    case retry(String)
    /// The server refused this body (4xx other than 401/429).
    case rejected(String)
    /// 409 `otra_cuenta`: the connection key belongs to another account (or was revoked). Nothing was stored.
    case otherAccount
}

public protocol Uploader {
    func upload(_ body: [String: Any]) async -> UploadResult
}

public protocol Notifier {
    func show(_ items: [NewActivity])
}

/// What survives between runs. The real one is `DefaultsSyncStore` (app target).
public protocol SyncStore: AnyObject {
    var connected: Bool { get set }
    /// The anchors token (see `HkGateway`).
    var token: String? { get set }
    /// The kinds the stored token was taken for.
    var tokenKinds: String? { get set }
    var sentIds: [String] { get set }
    /// Re-read workouts modified since this instant (set after a permission change).
    var rescanSince: Date? { get set }
    /// Same order as `rescanSince`, but for the sleep and HRV read, which has its own turn: cleared only when sleep was uploaded.
    var sleepRescanSince: Date? { get set }
    /// The last server rescan id (`releer.id`) this phone obeyed or saw on its first connection; nil = none yet.
    var rescanId: Int? { get set }
    /// The last sync config the server sent (the compiled defaults until it does). Survives a disconnect: it is the server's.
    var syncConfig: SyncConfig { get set }
    /// The last server diagnostic id obeyed (`fuentes.diagnostico.id`) or seen on the first connection; nil = none yet.
    var diagnosticId: Int? { get set }
    var lastSuccess: Date? { get set }
    var lastError: String? { get set }
    var lastReportedError: String? { get set }
    /// When the person connected (shown on the connect screen).
    var connectedAt: Date? { get set }
    /// Bundle identifiers of the sources whose workouts were uploaded, newest last (shown on the connect screen).
    var origins: [String] { get set }
    /// Connection key of this phone's Health connection (sent as `X-Ahi-Conexion`); nil until the server gave one.
    var connectionKey: String? { get set }
    /// The first-start watch offer was shown for this account. Survives a plain disconnect; cleared on logout / other account.
    var offered: Bool { get set }
    /// One sleep upload got through: from then on only the last days are sent.
    var sleepSent: Bool { get set }
}

public extension SyncStore {
    func reset() {
        connectionKey = nil
        token = nil; tokenKinds = nil; sentIds = []; rescanSince = nil; sleepRescanSince = nil; rescanId = nil; diagnosticId = nil; lastSuccess = nil; lastError = nil; lastReportedError = nil
        connectedAt = nil; origins = []; sleepSent = false
    }
}

public enum RunResult: Equatable {
    case notConnected
    case failed(String)
    /// The server said the key is of another account: the connection was dropped.
    case otherAccount
    /// The server's kill switch is on: nothing was read and nothing was uploaded.
    case paused
    case done(sent: Int, deleted: Int, resting: Int)
}

/// One run at a time, however many triggers fire (observer, app open, background refresh).
actor RunLock {
    private var busy = false
    private var waiters: [CheckedContinuation<Void, Never>] = []

    func acquire() async {
        if busy { await withCheckedContinuation { waiters.append($0) } } else { busy = true }
    }

    func release() {
        if waiters.isEmpty { busy = false } else { waiters.removeFirst().resume() }
    }
}

/// One sync run (docs/PLAN_FUENTES.md, F6a; port of Android `SourceSync`): read what changed in HealthKit since the stored
/// anchors, convert it and upload. The token only moves forward after every batch got a 2xx, so a failed run reads the same
/// changes again (the server is idempotent).
public final class SourceSync {
    public static let maxPages = 50
    public static let maxResting = 400
    public static let maxSent = 1000
    public static let maxOrigins = 10
    /// Workouts that ended earlier than this before connecting are never sent (a safety net: «no history»).
    public static let historyGraceDays = 2
    private static let lock = RunLock()

    private let hk: HkGateway
    private let store: SyncStore
    private let uploader: Uploader
    private let notifier: Notifier
    private let device: DeviceInfo
    private let zone: () -> TimeZone
    private let now: () -> Date
    private let extraDiagnostics: () async -> [String: Any]

    private struct Pending {
        var sessions: [String: HkSession] = [:]
        var order: [String] = []
        var series: [(origin: String, from: Date, to: Date)] = []
        var resting: [HkResting] = []
        var deleted: [String] = []

        mutating func put(_ s: HkSession) { if sessions[s.id] == nil { order.append(s.id) }; sessions[s.id] = s }
    }

    public init(hk: HkGateway, store: SyncStore, uploader: Uploader, notifier: Notifier, device: DeviceInfo,
                zone: @escaping () -> TimeZone = { TimeZone.current }, now: @escaping () -> Date = { Date() },
                extraDiagnostics: @escaping () async -> [String: Any] = { [:] }) {
        self.hk = hk; self.store = store; self.uploader = uploader; self.notifier = notifier; self.device = device
        self.zone = zone; self.now = now; self.extraDiagnostics = extraDiagnostics
    }

    public func run() async -> RunResult {
        await Self.lock.acquire()
        let r = await runLocked()
        await Self.lock.release()
        return r
    }

    private func runLocked() async -> RunResult {
        if !store.connected { return .notConnected }
        if !store.syncConfig.activa { return .paused }
        diagnosticWanted = nil
        if let id = store.syncConfig.diagnosticId { observeDiagnostic(id, connecting: store.token == nil) }
        var result = await attemptOnce(store.lastError)
        // The server asked for a re-read: do it right away, once (the obeyed id is stored, so it cannot loop).
        if case .done(let sent, let deleted, let resting) = result, let request = serverRescan, obey(request) {
            let again = await attemptOnce(store.lastError)
            if case .done(let s2, let d2, let r2) = again { result = .done(sent: sent + s2, deleted: deleted + d2, resting: resting + r2) }
            else { result = again }
        }
        serverRescan = nil
        if result != .otherAccount {
            do { try await sendWantedDiagnostic() } catch {   // only a key of another account throws
                ConnectionLifecycle.signOut(store)
                result = .otherAccount
            }
        }
        return result
    }

    /// The diagnostic id the server asked for during this run (or before it, learned by the version check); sent once the run is over.
    private var diagnosticWanted: Int?
    private var sendingDiagnostic = false

    private func observeDiagnostic(_ id: Int, connecting: Bool) {
        if !sendingDiagnostic && DiagnosticRule.observe(store, id, connecting: connecting) { diagnosticWanted = id }
    }

    /// The server asked for a diagnostic: one upload with no activities, reusing the usual builder. The id is kept only if it got
    /// through. Held back while the kill switch is on.
    private func sendWantedDiagnostic() async throws {
        guard let id = diagnosticWanted else { return }
        diagnosticWanted = nil
        guard store.syncConfig.activa, hk.available() else { return }
        let diag = Diagnostics.build(device: device, kinds: await hk.kinds(), background: await hk.backgroundDelivery(), activities: [],
                                     lastError: store.lastError, extra: await extraDiagnostics())
        sendingDiagnostic = true
        defer { sendingDiagnostic = false }
        if case .ok = try await send(["fuente": "apple", "actividades": [], "diagnostico": diag]) {
            store.diagnosticId = max(store.diagnosticId ?? id, id)
        }
    }

    /// The newest `releer` seen in this run's answers; it is obeyed only after the run succeeded.
    private var serverRescan: RescanRequest?

    private func attemptOnce(_ previousError: String?) async -> RunResult {
        serverRescan = nil
        let result: RunResult
        do { result = try await attempt(previousError) } catch is OtherAccountError { result = .otherAccount } catch { result = .failed(Self.errorCode(error)) }
        if case .failed(let code) = result { store.lastError = code }
        if case .otherAccount = result { ConnectionLifecycle.signOut(store) }   // after this, no run uploads anything
        return result
    }

    private func obey(_ request: RescanRequest) -> Bool { RescanRule.apply(store, request, now: now()) }

    private func attempt(_ previousError: String?) async throws -> RunResult {
        if !store.syncConfig.activa { return .paused }   // the server turned it off during this run
        let config = store.syncConfig   // frozen for this run
        if !hk.available() { return .failed("hk_unavailable") }
        let kinds = await hk.kinds()
        if !kinds.contains(.workout) { return .failed("no_permission") }
        let background = await hk.backgroundDelivery()
        let t = now()
        let kindsKey = kinds.map(\.rawValue).sorted().joined(separator: ",")
        guard let stored = store.token else {   // first run after connecting: from now on only, no history
            store.token = try await hk.newToken(kinds: kinds)
            store.tokenKinds = kindsKey
            store.lastSuccess = t
            store.rescanSince = nil
            let diag = Diagnostics.build(device: device, kinds: kinds, background: background, activities: [], lastError: previousError,
                                         extra: await extraDiagnostics())
            _ = try await send(["fuente": "apple", "diagnostico": diag], connecting: true)
            if let first = serverRescan { store.rescanId = first.id }   // a fresh connection has nothing to re-read: just remember
            serverRescan = nil
            return .done(sent: 0, deleted: 0, resting: 0)
        }
        var token = stored
        var rescan = store.rescanSince
        let since = store.lastSuccess ?? t
        if store.tokenKinds != kindsKey {   // permissions changed: the old token does not cover the new kinds
            rescan = rescan ?? since
            token = try await hk.newToken(kinds: kinds)
            store.token = token; store.tokenKinds = kindsKey; store.rescanSince = rescan
        }
        var pending = Pending()
        var pages = 0
        while pages < Self.maxPages {
            pages += 1
            let page = try await hk.changes(token: token, extras: config.extras)
            if page.expired {   // the gap is lost: new token now, and workouts modified since the last good run are re-read
                rescan = rescan ?? since
                token = try await hk.newToken(kinds: kinds)
                store.token = token; store.tokenKinds = kindsKey; store.rescanSince = rescan
                break
            }
            collect(page.changes, &pending)
            token = page.next
            if !page.hasMore { break }
        }
        if let rescan {
            let from = max(rescan, t.addingTimeInterval(-Double(config.maxRescanDays) * 86400))
            for s in try await hk.sessionsModifiedSince(from, now: t, extras: config.extras) { pending.put(s) }
            if kinds.contains(.resting) { pending.resting += try await hk.restingSince(from, now: t) }
        }
        for w in pending.series { for s in try await hk.sessionsOverlapping(origin: w.origin, from: w.from, to: w.to, extras: config.extras) { pending.put(s) } }
        pending.deleted.removeAll { pending.sessions[$0] != nil }

        let z = zone()
        let cutoff = store.connectedAt.map { $0.addingTimeInterval(-Double(Self.historyGraceDays) * 86400) }
        var activities: [StdActivity] = []
        for var s in pending.order.compactMap({ pending.sessions[$0] }).sorted(by: { $0.start < $1.start }) {
            s.extras = s.extras.filter { config.extras.contains($0.key) }   // only what the server asked for, whatever the gateway gave
            if let cutoff, s.end < cutoff { continue }
            let distance = kinds.contains(.distance) ? try await hk.distanceM(s) : nil
            let samples = kinds.contains(.heartRate) ? try await hk.heartSamples(s) : []
            if let a = StandardConverter.activity(s, distanceM: distance, samples: samples, zone: z, now: t,
                                                    minBpm: Int64(config.minBpm), maxBpm: Int64(config.maxBpm)) { activities.append(a) }
        }
        let sent = Set(store.sentIds)
        var seenDeleted = Set<String>()
        let deleted = pending.deleted.filter { sent.contains($0) && seenDeleted.insert($0).inserted }
        let resting = Array(StandardConverter.resting(pending.resting, zone: z, minBpm: Int64(config.minBpm), maxBpm: Int64(config.maxBpm)).suffix(Self.maxResting))

        let errorChanged = previousError != nil && previousError != store.lastReportedError
        if activities.isEmpty && deleted.isEmpty && resting.isEmpty && !errorChanged {
            finish(token, uploaded: [], deleted: [], consumed: rescan)   // an order that lands during the run (version check) must survive its end
            return .done(sent: 0, deleted: 0, resting: 0)
        }
        let diag = Diagnostics.build(device: device, kinds: kinds, background: background, activities: activities, lastError: previousError,
                                     extra: await extraDiagnostics())
        var uploaded: [StdActivity] = []
        var first = true
        let chunks: [[StdActivity]] = activities.isEmpty ? [[]] : stride(from: 0, to: activities.count, by: config.batch).map {
            Array(activities[$0..<min($0 + config.batch, activities.count)])
        }
        for chunk in chunks {
            var body: [String: Any] = ["fuente": "apple", "actividades": chunk.map { $0.json() }]
            if first {
                body["borradas"] = deleted
                body["reposo"] = resting.map { $0.json() }
                body["diagnostico"] = diag
                first = false
            }
            switch try await send(body) {
            case .ok: uploaded += chunk
            case .retry(let code): return .failed(code)
            case .otherAccount: throw OtherAccountError()
            case .rejected(let code):
                // One bad item must not block the rest forever: send them one by one and drop the refused ones.
                store.lastError = code
                if chunk.count > 1 {
                    for one in chunk {
                        switch try await send(["fuente": "apple", "actividades": [one.json()]]) {
                        case .ok: uploaded.append(one)
                        case .retry(let c): return .failed(c)
                        case .otherAccount: throw OtherAccountError()
                        case .rejected(let c): store.lastError = c
                        }
                    }
                }
            }
        }
        store.lastReportedError = store.lastError ?? previousError
        finish(token, uploaded: uploaded, deleted: deleted, consumed: rescan)   // an order that lands during the run (version check) must survive its end
        return .done(sent: uploaded.count, deleted: deleted.count, resting: resting.count)
    }

    private func collect(_ changes: [HkChange], _ p: inout Pending) {
        for c in changes {
            switch c {
            case .sessionUpsert(let s): p.put(s)
            case .seriesUpsert(let origin, let from, let to): p.series.append((origin, from, to))
            case .restingUpsert(let r): p.resting.append(r)
            case .deleted(let id): p.deleted.append(id)
            }
        }
    }

    private struct OtherAccountError: Error {}

    /// `connecting`: the first run after connecting, which only remembers the server's diagnostic id (nothing to report on yet).
    private func send(_ body: [String: Any], connecting: Bool = false) async throws -> UploadResult {
        let r = await uploader.upload(body)
        if case .otherAccount = r { throw OtherAccountError() }
        if case .ok(let notices, let rescan, let config) = r {
            if let config, config.fromServer {
                store.syncConfig = config
                if let id = config.diagnosticId { observeDiagnostic(id, connecting: connecting) }
            }
            if let rescan, rescan.id > (serverRescan?.id ?? Int.min) { serverRescan = rescan }
            if !notices.isEmpty { notifier.show(notices) }
        }   // right away: a retry will not report them again
        return r
    }

    /// Everything went through: move the token forward (it is already in `store` when it was just taken).
    private func finish(_ token: String, uploaded: [StdActivity], deleted: [String], consumed: Date?) {
        store.token = token
        var ids = store.sentIds.filter { !deleted.contains($0) } + uploaded.map(\.id)
        var seen = Set<String>()
        ids = ids.filter { seen.insert($0).inserted }
        store.sentIds = Array(ids.suffix(Self.maxSent))
        if store.rescanSince == consumed { store.rescanSince = nil }
        store.lastSuccess = now()
        var origins = store.origins + uploaded.map(\.app)
        var seenO = Set<String>()
        origins = origins.filter { seenO.insert($0).inserted }
        store.origins = Array(origins.suffix(Self.maxOrigins))
        if store.lastError != nil && store.lastError == store.lastReportedError { store.lastError = nil }
    }

    static func errorCode(_ e: Error) -> String {
        let ns = e as NSError
        if ns.domain == HKError.errorDomain { return ns.code == HKError.errorAuthorizationDenied.rawValue ? "security" : "hk_\(ns.code)" }
        if ns.domain == NSURLErrorDomain || e is URLError { return "io" }
        let name = String(String(describing: type(of: e)).prefix(40))
        return name.isEmpty ? "error" : name
    }
}
