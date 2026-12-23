import XCTest
@testable import AhiCore

// iOS twin of Android `DiagnosticRequestTest.kt` (tests/test_ios_paridad.py checks the names): the server asks, through
// `fuentes.diagnostico.id`, for a diagnostic-only upload now (docs/PLAN_APP_OBEDECE.md).

private let NOW = ISO8601DateFormatter().date(from: "2026-11-25T15:00:00Z")!
private let ZONE = TimeZone(identifier: "America/Mexico_City")!

private final class DiagnosticNet: Uploader {
    var bodies: [[String: Any]] = []
    var diagnosticId: Int?
    var failNext = false
    func upload(_ body: [String: Any]) async -> UploadResult {
        bodies.append((try! JSONSerialization.jsonObject(with: JSONSerialization.data(withJSONObject: body))) as! [String: Any])
        if failNext { return .retry("http_500") }
        var fuentes: [String: Any] = [:]
        if let diagnosticId { fuentes["diagnostico"] = ["id": diagnosticId] }
        return .ok([], rescan: nil, config: SyncConfig.parse(["fuentes": fuentes]))
    }
}

final class DiagnosticRequestTests: XCTestCase {
    private let hk = FakeHk()
    private let store = FakeStore()
    private let net = DiagnosticNet()
    private var fresh = 0

    private func run() async -> RunResult {
        await SourceSync(hk: hk, store: store, uploader: net, notifier: Shown(),
                         device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"), zone: { ZONE }, now: { NOW }).run()
    }

    /// The first run only takes the token; later runs with the same answers upload what is pending.
    private func connect() async {
        _ = await run()
        net.bodies.removeAll()
    }

    /// A run with one new workout: only an upload gets an answer from the server, and the answer carries `fuentes`.
    private func runWithNewWorkout() async {
        fresh += 1
        let s = HkSession(id: "w\(fresh)", start: NOW, end: NOW.addingTimeInterval(1800), startOffset: 0, endOffset: 0,
                          activityType: .running, origin: "com.apple.health.watch")
        hk.pages[store.token!] = ChangesPage(changes: [.sessionUpsert(s)], next: "next\(fresh)", hasMore: false)
        _ = await run()
    }

    private func diagnosticOnly() -> [[String: Any]] {
        net.bodies.filter { $0["diagnostico"] != nil && (($0["actividades"] as? [Any])?.count ?? 0) == 0 }
    }

    func testFirstConnectionOnlyStoresTheId() async {
        net.diagnosticId = 4
        _ = await run()
        XCTAssertEqual(store.diagnosticId, 4)
        XCTAssertEqual(net.bodies.count, 1)   // the connection diagnostic that always goes
        _ = await run()
        XCTAssertEqual(net.bodies.count, 1)
    }

    func testHigherIdSendsOneDiagnosticOnlyUploadNow() async {
        net.diagnosticId = 1
        await connect()
        net.diagnosticId = 2
        await runWithNewWorkout()
        XCTAssertEqual(store.diagnosticId, 2)
        XCTAssertEqual(diagnosticOnly().count, 1)
        let sent = diagnosticOnly()[0]
        XCTAssertEqual(sent["fuente"] as? String, "apple")
        XCTAssertEqual((sent["diagnostico"] as? [String: Any])?["app"] as? String, "0.1.0")
        XCTAssertEqual((sent["actividades"] as? [Any])?.count, 0)
    }

    func testTheIdIsStoredOnlyWhenTheSendSucceeded() async {
        net.diagnosticId = 1
        await connect()
        net.diagnosticId = 2
        store.syncConfig.diagnosticId = 2
        net.failNext = true
        _ = await run()
        XCTAssertEqual(store.diagnosticId, 1)
        net.failNext = false
        _ = await run()
        XCTAssertEqual(store.diagnosticId, 2)
    }

    func testSameIdOrNoIdSendsNothing() async {
        net.diagnosticId = 3
        await connect()
        await runWithNewWorkout()
        XCTAssertTrue(diagnosticOnly().isEmpty)
        net.diagnosticId = nil
        store.syncConfig = SyncConfig()
        await runWithNewWorkout()
        XCTAssertTrue(diagnosticOnly().isEmpty)
        XCTAssertEqual(store.diagnosticId, 3)
    }

    func testObeyingOnceDoesNotLoop() async {
        net.diagnosticId = 1
        await connect()
        net.diagnosticId = 2
        await runWithNewWorkout()
        await runWithNewWorkout()
        await runWithNewWorkout()
        XCTAssertEqual(diagnosticOnly().count, 1)
    }

    func testTheVersionCheckAsksForASyncWhenTheIdIsHigher() async {
        net.diagnosticId = 1
        await connect()
        let body = Data(#"{"accion": "nada", "fuentes": {"diagnostico": {"id": 2}}}"#.utf8)
        XCTAssertTrue(VersionOrders.fromVersionBody(store, body, now: NOW))
        XCTAssertEqual(store.diagnosticId, 1)   // stored only once the diagnostic went out
        net.diagnosticId = 2
        _ = await run()
        XCTAssertEqual(store.diagnosticId, 2)
        XCTAssertEqual(diagnosticOnly().count, 1)
        XCTAssertFalse(VersionOrders.fromVersionBody(store, body, now: NOW))
    }

    func testTheVersionCheckOfAFreshConnectionOnlyStoresTheId() {
        store.connected = true
        let body = Data(#"{"fuentes": {"diagnostico": {"id": 7}}}"#.utf8)
        XCTAssertFalse(VersionOrders.fromVersionBody(store, body, now: NOW))
        XCTAssertNil(store.diagnosticId)
        store.token = "t1"
        store.diagnosticId = 7
        XCTAssertFalse(VersionOrders.fromVersionBody(store, body, now: NOW))
    }

    func testTheKillSwitchHoldsTheDiagnosticBack() async {
        net.diagnosticId = 1
        await connect()
        store.syncConfig = SyncConfig(activa: false, diagnosticId: 2)
        let r = await run()
        XCTAssertEqual(r, .paused)
        XCTAssertTrue(net.bodies.isEmpty)
        XCTAssertEqual(store.diagnosticId, 1)
    }

    func testResetForgetsTheId() {
        store.diagnosticId = 5
        store.reset()
        XCTAssertNil(store.diagnosticId)
    }

    func testResetKeepsTheServersConfig() {
        store.syncConfig = SyncConfig(batch: 9)
        store.reset()
        XCTAssertEqual(store.syncConfig.batch, 9)
    }
}
