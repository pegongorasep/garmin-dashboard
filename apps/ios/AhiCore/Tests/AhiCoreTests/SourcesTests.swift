import XCTest
import HealthKit
@testable import AhiCore

// Port of Android `SourcesTest.kt` (same cases, same names; tests/test_ios_paridad.py checks it).

private func date(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }

private let T0 = date("2026-11-25T13:00:00Z")   // 07:00 in UTC-6
private let NOW = date("2026-11-25T15:00:00Z")
private let MX = -6 * 3600
private let ZONE = TimeZone(identifier: "America/Mexico_City")!
private let WATCH = "com.apple.health.watch"

private func session(_ id: String = "s1", type: HKWorkoutActivityType = .running, minutes: Int = 30, start: Date = T0, origin: String = WATCH) -> HkSession {
    HkSession(id: id, start: start, end: start.addingTimeInterval(Double(minutes * 60)), startOffset: MX, endOffset: MX, activityType: type, origin: origin)
}

private func hr(_ secs: [(Int, Int64)], start: Date = T0) -> [HrSample] {
    secs.map { HrSample(time: start.addingTimeInterval(Double($0.0)), bpm: $0.1) }
}

final class FakeStore: SyncStore {
    var connected = true
    var token: String?
    var tokenKinds: String?
    var sentIds: [String] = []
    var rescanSince: Date?
    var sleepRescanSince: Date?
    var rescanId: Int?
    var syncConfig = SyncConfig()
    var diagnosticId: Int?
    var lastSuccess: Date?
    var lastError: String?
    var lastReportedError: String?
    var connectedAt: Date?
    var origins: [String] = []
    var connectionKey: String?
    var offered = false
    var sleepSent = false
}

final class FakeHk: HkGateway {
    var isAvailable = true
    var granted: Set<HkKind> = Set(HkKind.allCases)
    var tokens = 0
    var pages: [String: ChangesPage] = [:]
    var distance: Double? = 5000.0
    var samples: [HrSample] = []
    var overlapping: [HkSession] = []
    var modified: [HkSession] = []
    var resting: [HkResting] = []
    var modifiedAsked: Date?
    var changesAsked = 0
    /// The extras names each read was given (one entry per read).
    var extrasAsked: [[String]] = []
    func available() -> Bool { isAvailable }
    func kinds() async -> Set<HkKind> { granted }
    func backgroundDelivery() async -> Bool { true }
    func newToken(kinds: Set<HkKind>) async throws -> String { tokens += 1; return "t\(tokens)" }
    func changes(token: String, extras: [String]) async throws -> ChangesPage {
        changesAsked += 1; extrasAsked.append(extras)
        return pages[token] ?? ChangesPage(changes: [], next: token, hasMore: false)
    }
    func distanceM(_ s: HkSession) async throws -> Double? { distance }
    func heartSamples(_ s: HkSession) async throws -> [HrSample] { samples }
    func sessionsOverlapping(origin: String, from: Date, to: Date, extras: [String]) async throws -> [HkSession] {
        extrasAsked.append(extras); return overlapping
    }
    func sessionsModifiedSince(_ since: Date, now: Date, extras: [String]) async throws -> [HkSession] {
        modifiedAsked = since; extrasAsked.append(extras); return modified
    }
    func restingSince(_ since: Date, now: Date) async throws -> [HkResting] { resting }
}

final class ConverterTests: XCTestCase {
    func testRunWithHeartRateAndOffsets() {
        let a = StandardConverter.activity(session(), distanceM: 5000.4, samples: hr([(0, 100), (60, 140), (1800, 160)]), zone: ZONE, now: NOW)!
        XCTAssertEqual(a.start, "2026-11-25T07:00:00-06:00")
        XCTAssertEqual(a.end, "2026-11-25T07:30:00-06:00")
        XCTAssertEqual(a.zone, "America/Mexico_City")
        XCTAssertEqual(a.type, "correr")
        XCTAssertEqual(a.distanceM, 5000)
        XCTAssertEqual(a.durationS, 1800)
        XCTAssertEqual(a.app, WATCH)
        XCTAssertEqual(a.hr, [HrPoint(0, 100), HrPoint(60, 140), HrPoint(1800, 160)])
        XCTAssertEqual(a.hrAvg, 133)
        XCTAssertEqual(a.hrMax, 160)
        let j = a.json()
        XCTAssertEqual(j["id"] as? String, "s1")
        XCTAssertEqual(((j["fc"] as? [[Int]])?[1])?[0], 60)
    }

    func testOffsetFallsBackToTheZone() {
        var s = session()
        s.startOffset = nil; s.endOffset = nil
        XCTAssertEqual(StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: NOW)!.start, "2026-11-25T07:00:00-06:00")
    }

    func testUtcIsWrittenAsZ() {
        XCTAssertEqual(StandardConverter.iso(T0, offset: 0, zone: ZONE), "2026-11-25T13:00:00Z")
        XCTAssertEqual(StandardConverter.iso(T0, offset: 19800, zone: ZONE), "2026-11-25T18:30:00+05:30")
    }

    func testHeartSamplesOutsideOrInvalidAreDropped() {
        let a = StandardConverter.activity(session(), distanceM: 5000, samples: hr([(-5, 100), (10, 10), (20, 300), (30, 120), (30, 125), (1900, 130)]), zone: ZONE, now: NOW)!
        XCTAssertEqual(a.hr, [HrPoint(30, 120)])
    }

    func testSamplesAreThinnedToTheServerLimit() {
        let many = (0..<30_000).map { HrSample(time: T0.addingTimeInterval(Double($0 % 1800)), bpm: 100) }
        XCTAssertLessThanOrEqual(StandardConverter.heartPoints(many, start: T0, end: T0.addingTimeInterval(1800)).count, StandardConverter.maxSamples)
        let dense = (0..<45_000).map { HrSample(time: T0.addingTimeInterval(Double($0) / 25), bpm: 100) }   // 25 per second: still one per second
        XCTAssertEqual(StandardConverter.heartPoints(dense, start: T0, end: T0.addingTimeInterval(1800)).count, 1800)
    }

    func testRunOrWalkWithoutDistanceIsSkippedOthersKeepNull() {
        XCTAssertNil(StandardConverter.activity(session(), distanceM: nil, samples: [], zone: ZONE, now: NOW))
        XCTAssertNil(StandardConverter.activity(session(type: .walking), distanceM: 0, samples: [], zone: ZONE, now: NOW))
        let gym = StandardConverter.activity(session(type: .traditionalStrengthTraining), distanceM: nil, samples: [], zone: ZONE, now: NOW)!
        XCTAssertEqual(gym.type, "gimnasio")
        XCTAssertNil(gym.distanceM)
        XCTAssertTrue(gym.json()["distancia_m"] is NSNull)
    }

    func testAbsurdSessionsAreSkipped() {
        XCTAssertNil(StandardConverter.activity(session(minutes: 25 * 60), distanceM: 5000, samples: [], zone: ZONE, now: NOW))
        XCTAssertNil(StandardConverter.activity(session(minutes: 0), distanceM: 5000, samples: [], zone: ZONE, now: NOW))
        XCTAssertNil(StandardConverter.activity(session(start: NOW.addingTimeInterval(3 * 86400)), distanceM: 5000, samples: [], zone: ZONE, now: NOW))
    }

    func testTypeMapping() {
        func k(_ t: HKWorkoutActivityType) -> String { ExerciseTypes.typeKey(t) }
        XCTAssertEqual(k(.running), "correr")
        XCTAssertEqual(k(.walking), "caminar")
        XCTAssertEqual(k(.hiking), "senderismo")
        XCTAssertEqual(k(.cycling), "bicicleta")
        XCTAssertEqual(k(.swimming), "natacion")
        XCTAssertEqual(k(.elliptical), "eliptica")
        XCTAssertEqual(k(.yoga), "yoga")
        XCTAssertEqual(k(.traditionalStrengthTraining), "gimnasio")
        XCTAssertEqual(k(.functionalStrengthTraining), "gimnasio")
        XCTAssertEqual(k(.highIntensityIntervalTraining), "crossfit")
        XCTAssertEqual(k(.soccer), "deporte")
        XCTAssertEqual(k(.tennis), "deporte")
        XCTAssertEqual(k(.other), "otra")
        XCTAssertEqual(k(.dance), "otra")
        XCTAssertEqual(ExerciseTypes.typeKey(rawValue: 9999), "otra")
        XCTAssertEqual(ExerciseTypes.typeKey(rawValue: HKWorkoutActivityType.running.rawValue), "correr")
    }

    func testRestingIsOneValuePerLocalDay() {
        let recs = [
            HkResting(time: date("2026-11-25T02:00:00Z"), offset: MX, bpm: 55),   // 24th local
            HkResting(time: date("2026-11-25T14:00:00Z"), offset: MX, bpm: 52),
            HkResting(time: date("2026-11-25T18:00:00Z"), offset: MX, bpm: 54),   // last of the 25th
            HkResting(time: date("2026-11-26T14:00:00Z"), offset: MX, bpm: 3),    // invalid
        ]
        let r = StandardConverter.resting(recs, zone: ZONE).map { "\($0.date):\($0.bpm)" }
        XCTAssertEqual(r, ["2026-11-24:55", "2026-11-25:54"])
    }

    // MARK: pauses (docs/PLAN_PAUSAS.md phase 2)

    private func paused(_ events: [PauseEvent], active: Double? = nil, minutes: Int = 30) -> [String: Any] {
        var s = session(minutes: minutes)
        s.pauseEvents = events
        s.activeDurationS = active
        return StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: NOW)!.json()
    }
    private func at(_ sec: Double) -> Date { T0.addingTimeInterval(sec) }

    func testManualPauseOnlyIsSentAsManual() {
        let j = paused([PauseEvent(.manualPause, at(600)), PauseEvent(.manualResume, at(780))], active: 1620)
        XCTAssertEqual(j["duracion_s"] as? Int, 1800)
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 180)
        XCTAssertEqual(j["pausa_auto_s"] as? Int, 0)
        XCTAssertNil(j["pausa_s"])
    }

    func testAutoPauseOnlyIsSentAsAuto() {
        let j = paused([PauseEvent(.autoPause, at(100)), PauseEvent(.autoResume, at(130)),
                        PauseEvent(.autoPause, at(400)), PauseEvent(.autoResume, at(460))])
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 0)
        XCTAssertEqual(j["pausa_auto_s"] as? Int, 90)
    }

    func testOverlappingAutoInsideManualCountsAsManual() {
        let j = paused([PauseEvent(.manualPause, at(100)), PauseEvent(.autoPause, at(150)), PauseEvent(.autoResume, at(250)),
                        PauseEvent(.manualResume, at(300)), PauseEvent(.autoPause, at(500)), PauseEvent(.autoResume, at(560))])
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 200)
        XCTAssertEqual(j["pausa_auto_s"] as? Int, 60)
    }

    func testUnclosedPauseRunsToTheEndAndIsClipped() {
        let j = paused([PauseEvent(.manualPause, at(1500))])
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 300)
        let k = paused([PauseEvent(.manualPause, at(-50)), PauseEvent(.manualResume, at(40)), PauseEvent(.autoPause, at(1790)),
                        PauseEvent(.autoResume, at(1900))])
        XCTAssertEqual(k["pausa_manual_s"] as? Int, 40)
        XCTAssertEqual(k["pausa_auto_s"] as? Int, 10)
    }

    func testNoEventsButShorterActiveDurationSendsUnknownKindGap() {
        let j = paused([], active: 1500)
        XCTAssertEqual(j["pausa_s"] as? Int, 300)
        XCTAssertNil(j["pausa_manual_s"])
        XCTAssertNil(j["pausa_auto_s"])
        XCTAssertEqual(j["duracion_s"] as? Int, 1800)
    }

    func testNothingKnownSendsNoPauseKeys() {
        for j in [paused([]), paused([], active: 1800), paused([], active: 1799.5)] {
            XCTAssertNil(j["pausa_s"]); XCTAssertNil(j["pausa_manual_s"]); XCTAssertNil(j["pausa_auto_s"])
        }
    }

    func testPauseFactsNeverExceedTheTotal() {
        let j = paused([PauseEvent(.manualPause, at(0)), PauseEvent(.autoPause, at(0))])
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 1800)
        XCTAssertEqual(j["pausa_auto_s"] as? Int, 0)
    }

    func testDiagnosticCountsPauseEventsAndTheGapPath() {
        var a = session("a"); a.pauseEvents = [PauseEvent(.manualPause, at(10)), PauseEvent(.manualResume, at(20)), PauseEvent(.autoPause, at(30))]
        var b = session("b"); b.activeDurationS = 1500
        let acts = [a, b].map { StandardConverter.activity($0, distanceM: 5000, samples: [], zone: ZONE, now: NOW)! }
        let d = Diagnostics.build(device: DeviceInfo(appVersion: "1", os: "17", model: "iPhone"), kinds: [.workout], background: true,
                                  activities: acts, lastError: nil)
        XCTAssertEqual(d["pausas_manual_eventos"] as? Int, 1)
        XCTAssertEqual(d["pausas_auto_eventos"] as? Int, 1)
        XCTAssertEqual(d["pausas_sin_tipo"] as? Int, 1)
    }

    func testDiagnosticHasOnlyScalarsAndShortLists() {
        let a = StandardConverter.activity(session(), distanceM: 5000, samples: hr(stride(from: 0, through: 1800, by: 30).map { ($0, 120) }), zone: ZONE, now: NOW)!
        let d = Diagnostics.build(device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone15,2"), kinds: Set(HkKind.allCases), background: true, activities: [a], lastError: "io")
        XCTAssertEqual(d["segundo_plano"] as? String, "si")
        XCTAssertEqual(d["origenes"] as? [String], ["\(WATCH):1"])
        XCTAssertEqual(d["fc_por_min"] as? Double, 2.0)
        XCTAssertEqual(d["error"] as? String, "io")
        XCTAssertTrue(d.values.allSatisfy { $0 is String || $0 is Int || $0 is Double || $0 is [String] })
        XCTAssertTrue((d["permisos"] as? [String] ?? []).contains("WORKOUT"))
        XCTAssertNotNil(try? JSONSerialization.data(withJSONObject: d))
    }
}

final class Net: Uploader {
    var results: [UploadResult] = []
    var bodies: [[String: Any]] = []
    func upload(_ body: [String: Any]) async -> UploadResult {
        bodies.append((try! JSONSerialization.jsonObject(with: JSONSerialization.data(withJSONObject: body))) as! [String: Any])
        return results.isEmpty ? .ok([]) : results.removeFirst()
    }
}

final class Shown: Notifier {
    var items: [NewActivity] = []
    func show(_ items: [NewActivity]) { self.items += items }
}

final class SyncTests: XCTestCase {
    private let hk = FakeHk()
    private let store = FakeStore()
    private let net = Net()
    private let shown = Shown()

    private func sync() -> SourceSync {
        SourceSync(hk: hk, store: store, uploader: net, notifier: shown, device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"),
                   zone: { ZONE }, now: { NOW })
    }
    private func run() async -> RunResult { await sync().run() }
    private func acts(_ i: Int = 0) -> [[String: Any]] { net.bodies[i]["actividades"] as! [[String: Any]] }

    /// First run takes the token; changes are then fed through `pages["t1"]`.
    private func connected() async { _ = await run(); net.bodies.removeAll() }
    private func feed(_ c: [HkChange], next: String = "t1b") { hk.pages["t1"] = ChangesPage(changes: c, next: next, hasMore: false) }

    func testNotConnectedDoesNothing() async {
        store.connected = false
        let r = await run()
        XCTAssertEqual(r, .notConnected)
        XCTAssertEqual(hk.tokens, 0)
    }

    func testFirstRunOnlyTakesATokenAndSendsADiagnostic() async {
        let r = await run()
        XCTAssertEqual(r, .done(sent: 0, deleted: 0, resting: 0))
        XCTAssertEqual(store.token, "t1")
        XCTAssertEqual(net.bodies.count, 1)
        XCTAssertEqual(net.bodies[0]["fuente"] as? String, "apple")
        XCTAssertNil(net.bodies[0]["actividades"])
        XCTAssertNotNil(net.bodies[0]["diagnostico"] as? [String: Any])
    }

    func testMissingPermissionOrHealthConnectIsAnError() async {
        hk.granted = []
        var r = await run()
        XCTAssertEqual(r, .failed("no_permission"))
        hk.isAvailable = false
        r = await run()
        XCTAssertEqual(r, .failed("hk_unavailable"))
        XCTAssertEqual(store.lastError, "hk_unavailable")
        XCTAssertNil(store.token)
    }

    func testUpsertedSessionIsUploadedAndTokenAdvances() async {
        await connected()
        hk.samples = hr([(0, 100), (60, 140)])
        feed([.sessionUpsert(session())])
        net.results = [.ok([NewActivity("correr", 5.0)])]
        let r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertEqual(acts()[0]["id"] as? String, "s1")
        XCTAssertEqual((acts()[0]["fc"] as? [Any])?.count, 2)
        XCTAssertEqual(store.token, "t1b")
        XCTAssertEqual(store.sentIds, ["s1"])
        XCTAssertEqual(store.origins, [WATCH])   // the connect screen lists the sources that sent data
        XCTAssertEqual(shown.items, [NewActivity("correr", 5.0)])
    }

    func testFailedUploadKeepsTheTokenAndRetriesTheSameChanges() async {
        await connected()
        feed([.sessionUpsert(session())])
        net.results = [.retry("red")]
        var r = await run()
        XCTAssertEqual(r, .failed("red"))
        XCTAssertEqual(store.token, "t1")
        XCTAssertEqual(store.lastError, "red")
        XCTAssertTrue(store.sentIds.isEmpty)
        net.bodies.removeAll()
        r = await run()   // same page again
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertEqual(store.token, "t1b")
        XCTAssertEqual(acts().count, 1)
    }

    func testHeartRateOnlyChangeSendsTheSessionAgain() async {
        await connected()
        hk.overlapping = [session()]
        hk.samples = hr([(0, 100), (30, 150)])
        feed([.seriesUpsert(origin: WATCH, from: T0.addingTimeInterval(10), to: T0.addingTimeInterval(600))])
        let r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertEqual(acts()[0]["id"] as? String, "s1")
        XCTAssertEqual(acts()[0]["fc_max"] as? Int, 150)
    }

    func testDeletionOfASentSessionBecomesBorradas() async {
        await connected()
        store.sentIds = ["s1"]
        feed([.deleted("s1"), .deleted("never-sent")])
        let r = await run()
        XCTAssertEqual(r, .done(sent: 0, deleted: 1, resting: 0))
        XCTAssertEqual(net.bodies[0]["borradas"] as? [String], ["s1"])
        XCTAssertTrue(store.sentIds.isEmpty)
    }

    func testNoChangesSendsNothingAndStillAdvances() async {
        await connected()
        feed([], next: "t1c")
        let r = await run()
        XCTAssertEqual(r, .done(sent: 0, deleted: 0, resting: 0))
        XCTAssertTrue(net.bodies.isEmpty)
        XCTAssertEqual(store.token, "t1c")
    }

    func testExpiredTokenTakesANewOneAndRereadsRecentSessions() async {
        await connected()
        let last = date("2026-11-20T10:00:00Z")
        store.lastSuccess = last
        hk.pages["t1"] = ChangesPage(changes: [], next: "t1", hasMore: false, expired: true)
        hk.modified = [session("old")]
        hk.resting = [HkResting(time: date("2026-11-24T14:00:00Z"), offset: MX, bpm: 53)]
        let r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 1))
        XCTAssertEqual(hk.modifiedAsked, last)
        XCTAssertEqual(store.token, "t2")
        XCTAssertNil(store.rescanSince)
        XCTAssertEqual((net.bodies[0]["reposo"] as? [[String: Any]])?[0]["bpm"] as? Int, 53)
    }

    func testExpiredTokenWithFailedUploadKeepsTheRescanForTheNextRun() async {
        await connected()
        store.lastSuccess = date("2026-11-20T10:00:00Z")
        hk.pages["t1"] = ChangesPage(changes: [], next: "t1", hasMore: false, expired: true)
        hk.modified = [session("old")]
        net.results = [.retry("http_503")]
        var r = await run()
        XCTAssertEqual(r, .failed("http_503"))
        XCTAssertEqual(store.token, "t2")
        XCTAssertEqual(store.rescanSince, date("2026-11-20T10:00:00Z"))
        r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertNil(store.rescanSince)
    }

    func testRescanIsCappedAtThirtyDays() async {
        await connected()
        store.lastSuccess = date("2026-08-01T00:00:00Z")
        hk.pages["t1"] = ChangesPage(changes: [], next: "t1", hasMore: false, expired: true)
        _ = await run()
        XCTAssertEqual(hk.modifiedAsked, NOW.addingTimeInterval(-30 * 86400))
    }

    func testRefusedBatchIsSplitSoOneBadActivityDoesNotBlockTheRest() async {
        await connected()
        feed([.sessionUpsert(session("a")), .sessionUpsert(session("b", start: T0.addingTimeInterval(7200)))])
        net.results = [.rejected("http_422_fecha"), .ok([]), .rejected("http_422_tipo")]
        let r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertEqual(store.sentIds, ["a"])   // "b" was refused
        XCTAssertEqual(store.token, "t1b")
    }

    func testNewTypesAndDistanceNeedTheirPermission() async {
        hk.granted = [.workout]
        await connected()
        feed([.sessionUpsert(session())])
        let r = await run()
        XCTAssertEqual(r, .done(sent: 0, deleted: 0, resting: 0))   // a run without distance permission cannot be sent
        XCTAssertTrue(net.bodies.isEmpty)
    }

    func testPermissionChangeRescansSinceTheLastSuccess() async {
        hk.granted = [.workout]
        await connected()
        hk.granted = Set(HkKind.allCases)
        _ = await run()
        XCTAssertEqual(hk.modifiedAsked, NOW)
        XCTAssertEqual(store.token, "t2")
    }

    func testOtherAccountDisconnectsClearsTheKeyAndOffersAgain() async {
        await connected()
        store.connectionKey = "k1"; store.offered = true
        feed([.sessionUpsert(session())])
        net.results = [.otherAccount]
        var r = await run()
        XCTAssertEqual(r, .otherAccount)
        XCTAssertFalse(store.connected)
        XCTAssertNil(store.connectionKey)
        XCTAssertNil(store.token)
        XCTAssertTrue(store.sentIds.isEmpty)
        XCTAssertFalse(store.offered)   // the current account is offered the connection next time
        XCTAssertTrue(shown.items.isEmpty)
        r = await run()
        XCTAssertEqual(r, .notConnected)   // nothing more is uploaded
    }

    func testUnauthorizedDoesNotAdvanceTheToken() async {
        await connected()
        store.connectionKey = "k1"
        feed([.sessionUpsert(session())])
        net.results = [.retry("sesion")]
        let r = await run()
        XCTAssertEqual(r, .failed("sesion"))
        XCTAssertEqual(store.token, "t1")
        XCTAssertTrue(store.sentIds.isEmpty)
        XCTAssertEqual(store.connectionKey, "k1")
        XCTAssertTrue(store.connected)
    }

    func testServerErrorDoesNotAdvanceTheToken() async {
        await connected()
        feed([.sessionUpsert(session())])
        net.results = [.retry("http_500")]
        let r = await run()
        XCTAssertEqual(r, .failed("http_500"))
        XCTAssertEqual(store.token, "t1")
        XCTAssertTrue(store.connected)
    }

    func testLogoutDisconnectsAndOffersTheNextAccount() {
        store.connected = true; store.connectionKey = "k"; store.offered = true; store.token = "t"
        ConnectionLifecycle.signOut(store)
        XCTAssertFalse(store.connected)
        XCTAssertNil(store.connectionKey)
        XCTAssertNil(store.token)
        XCTAssertFalse(store.offered)
    }

    func testPlainDisconnectKeepsTheOfferedFlag() {
        store.connected = true; store.connectionKey = "k"; store.offered = true
        ConnectionLifecycle.disconnect(store)
        XCTAssertFalse(store.connected)
        XCTAssertNil(store.connectionKey)
        XCTAssertTrue(store.offered)
    }

    func testConnectedWithoutKeyGetsOneBeforeUploading() async {
        store.connected = true
        let fresh = await ConnectionLifecycle.ensureKey(store) { "new" }
        XCTAssertEqual(fresh, "new")
        XCTAssertEqual(store.connectionKey, "new")
        store.connectionKey = "have"
        let kept = await ConnectionLifecycle.ensureKey(store) { XCTFail("must not ask"); return nil }
        XCTAssertEqual(kept, "have")
    }

    func testNoKeyWhenOfflineMeansNoUpload() async {
        store.connected = true
        let key = await ConnectionLifecycle.ensureKey(store) { nil }
        XCTAssertNil(key)
        XCTAssertNil(store.connectionKey)
    }

    // Extra (iOS only): the «no history» safety net.
    func testWorkoutsFromBeforeConnectingAreIgnored() async {
        store.connectedAt = NOW.addingTimeInterval(-3600)
        await connected()
        feed([.sessionUpsert(session("old", start: T0.addingTimeInterval(-10 * 86400))), .sessionUpsert(session("new"))])
        let r = await run()
        XCTAssertEqual(r, .done(sent: 1, deleted: 0, resting: 0))
        XCTAssertEqual(acts()[0]["id"] as? String, "new")
    }

    func testSecondRunsDoNotOverlap() async {
        await connected()
        feed([.sessionUpsert(session())])
        async let a = run()
        async let b = run()
        let (x, y) = await (a, b)
        XCTAssertEqual([x, y].filter { $0 == .done(sent: 1, deleted: 0, resting: 0) }.count, 1)   // the other one finds nothing new
    }
}
