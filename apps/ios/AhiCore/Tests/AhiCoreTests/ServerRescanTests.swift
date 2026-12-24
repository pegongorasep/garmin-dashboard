import XCTest
import HealthKit
@testable import AhiCore

// iOS twins of Android `ServerRescanTest.kt` (tests/test_ios_paridad.py checks the names): the server asks, through
// `releer` in the upload answer, to read the last days again (docs/PLAN_PAUSAS.md phase 4).

private let T0 = ISO8601DateFormatter().date(from: "2026-11-25T13:00:00Z")!
private let NOW = ISO8601DateFormatter().date(from: "2026-11-25T15:00:00Z")!
private let ZONE = TimeZone(identifier: "America/Mexico_City")!

private func session(_ id: String, start: Date = T0) -> HkSession {
    HkSession(id: id, start: start, end: start.addingTimeInterval(1800), startOffset: -21600, endOffset: -21600,
              activityType: .running, origin: "com.apple.health.watch")
}

final class ServerRescanTests: XCTestCase {
    private let hk = FakeHk()
    private let store = FakeStore()
    private let net = Net()
    private let shown = Shown()

    private func run() async -> RunResult {
        await SourceSync(hk: hk, store: store, uploader: net, notifier: shown,
                         device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"), zone: { ZONE }, now: { NOW }).run()
    }
    private func ask(_ id: Int, days: Int = 30) -> UploadResult { .ok([], rescan: RescanRequest(id: id, days: days)) }
    private func acts(_ i: Int) -> [[String: Any]] { net.bodies[i]["actividades"] as! [[String: Any]] }
    private func feed(_ c: [HkChange], from token: String = "t1", next: String = "t1b") {
        hk.pages[token] = ChangesPage(changes: c, next: next, hasMore: false)
    }
    /// First run (takes the token and, with `id`, the server's rescan id); bodies are cleared after.
    private func connected(id: Int? = 1) async {
        net.results = id.map { [ask($0)] } ?? []
        _ = await run()
        net.bodies.removeAll()
    }

    func testFirstConnectionStoresTheIdAndDoesNotRescan() async {
        await connected()
        XCTAssertEqual(store.rescanId, 1)
        XCTAssertNil(store.rescanSince)
        XCTAssertNil(hk.modifiedAsked)
    }

    func testHigherIdReReadsPastSessionsAtOnce() async {
        await connected()
        hk.modified = [session("old")]
        feed([.sessionUpsert(session("new"))])
        net.results = [ask(2, days: 10), ask(2, days: 10)]
        let r = await run()
        XCTAssertEqual(hk.modifiedAsked, NOW.addingTimeInterval(-10 * 86400))
        XCTAssertEqual(store.rescanId, 2)
        XCTAssertNil(store.rescanSince)
        XCTAssertEqual(r, .done(sent: 2, deleted: 0, resting: 0))   // «new» first, then «old» again by the re-read
        XCTAssertEqual(acts(1).first?["id"] as? String, "old")
    }

    func testAppWithoutAStoredIdObeysTheFirstRequest() async {
        await connected(id: nil)
        XCTAssertNil(store.rescanId)
        feed([.sessionUpsert(session("new"))])
        net.results = [ask(1, days: 5), ask(1, days: 5)]
        _ = await run()
        XCTAssertEqual(hk.modifiedAsked, NOW.addingTimeInterval(-5 * 86400))
        XCTAssertEqual(store.rescanId, 1)
    }

    func testSameIdDoesNothing() async {
        await connected()
        feed([.sessionUpsert(session("new"))])
        net.results = [ask(1)]
        _ = await run()
        XCTAssertNil(hk.modifiedAsked)
        XCTAssertEqual(net.bodies.count, 1)
    }

    func testAnswerWithoutReleerDoesNothing() async {
        await connected()
        feed([.sessionUpsert(session("new"))])
        _ = await run()   // default answer: .ok([]) without releer
        XCTAssertNil(hk.modifiedAsked)
        XCTAssertEqual(store.rescanId, 1)
    }

    func testObeyingOnceDoesNotLoop() async {
        await connected()
        hk.modified = [session("old")]
        feed([.sessionUpsert(session("new"))])
        net.results = [ask(2), ask(2)]
        _ = await run()
        XCTAssertEqual(net.bodies.count, 2)
        hk.modifiedAsked = nil
        hk.pages["t1b"] = ChangesPage(changes: [.sessionUpsert(session("newer"))], next: "t1c", hasMore: false)
        net.results = [ask(2)]
        _ = await run()
        XCTAssertNil(hk.modifiedAsked)
        XCTAssertEqual(net.bodies.count, 3)
    }

    func testAFailedRunDoesNotConsumeTheId() async {
        await connected()
        feed([.sessionUpsert(session("new"))])
        net.results = [.retry("http_503")]
        _ = await run()
        XCTAssertEqual(store.rescanId, 1)
        net.results = [ask(2), ask(2)]
        _ = await run()
        XCTAssertEqual(store.rescanId, 2)
        XCTAssertNotNil(hk.modifiedAsked)
    }

    func testNeverReadsFromBeforeTheConnection() async {
        await connected()
        store.connectedAt = NOW
        hk.modified = [session("old", start: NOW.addingTimeInterval(-20 * 86400))]
        feed([.sessionUpsert(session("new", start: NOW.addingTimeInterval(-60)))])
        net.results = [ask(2), ask(2)]
        _ = await run()
        XCTAssertEqual(net.bodies.count, 1)   // the re-read finds only workouts from before connecting: nothing to send
    }

    /// The version check obeys a new order while this run is uploading: the run must not clear it when it finishes.
    func testAnOrderThatArrivesFromTheVersionCheckDuringARunIsNotLost() async {
        await connected()
        final class Racing: Uploader {
            let store: SyncStore
            init(_ store: SyncStore) { self.store = store }
            func upload(_ body: [String: Any]) async -> UploadResult {
                RescanRule.apply(store, RescanRequest(id: 2, days: 30), now: NOW)
                return .ok([])
            }
        }
        feed([.sessionUpsert(session("new"))])
        _ = await SourceSync(hk: hk, store: store, uploader: Racing(store), notifier: shown,
                             device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"), zone: { ZONE }, now: { NOW }).run()
        XCTAssertEqual(store.rescanSince, NOW.addingTimeInterval(-30 * 86400))
        XCTAssertEqual(store.rescanId, 2)
    }

    func testDisconnectForgetsTheId() {
        store.rescanId = 4
        ConnectionLifecycle.disconnect(store)
        XCTAssertNil(store.rescanId)
    }
}

// Twins of Android `VersionRescanTest`: the same order arrives in `GET /api/app/version`, so a phone with nothing to upload
// re-reads on launch too.
final class VersionRescanTests: XCTestCase {
    private let store: FakeStore = { let s = FakeStore(); s.token = "t1"; s.connected = true; return s }()
    private func body(_ id: Int) -> Data { Data(#"{"accion":"nada","build":9,"releer":{"id":\#(id),"dias":14}}"#.utf8) }

    func testHigherIdSetsTheRescanAndAsksForARun() {
        store.rescanId = 1
        XCTAssertTrue(RescanRule.fromVersionBody(store, body(2), now: NOW))
        XCTAssertEqual(store.rescanId, 2)
        XCTAssertEqual(store.rescanSince, NOW.addingTimeInterval(-14 * 86400))
    }

    func testNoStoredIdCountsAsHigher() {
        XCTAssertTrue(RescanRule.fromVersionBody(store, body(1), now: NOW))
        XCTAssertEqual(store.rescanId, 1)
    }

    func testSameIdDoesNothing() {
        store.rescanId = 2
        XCTAssertFalse(RescanRule.fromVersionBody(store, body(2), now: NOW))
        XCTAssertNil(store.rescanSince)
    }

    func testNotConnectedDoesNothingAndDoesNotStoreTheId() {
        store.token = nil
        XCTAssertFalse(RescanRule.fromVersionBody(store, body(5), now: NOW))
        XCTAssertNil(store.rescanId)
        store.token = "t1"
        store.connected = false
        XCTAssertFalse(RescanRule.fromVersionBody(store, body(5), now: NOW))
        XCTAssertNil(store.rescanId)
    }

    func testMissingOrBrokenAnswerDoesNothing() {
        XCTAssertFalse(RescanRule.fromVersionBody(store, Data(#"{"accion":"nada"}"#.utf8), now: NOW))
        XCTAssertFalse(RescanRule.fromVersionBody(store, Data("nope".utf8), now: NOW))
        XCTAssertNil(store.rescanId)
    }

    func testKeepsAnEarlierPendingRescan() {
        let earlier = NOW.addingTimeInterval(-20 * 86400)
        store.rescanSince = earlier
        XCTAssertTrue(RescanRule.fromVersionBody(store, body(1), now: NOW))
        XCTAssertEqual(store.rescanSince, earlier)
    }

    /// Nothing was modified in HealthKit, so the re-read must ask by the workouts' own dates (the gateway query does).
    func testTheUploadPathUsesTheSameRule() {
        XCTAssertTrue(RescanRule.apply(store, RescanRequest(id: 3, days: 7), now: NOW))
        XCTAssertFalse(RescanRule.apply(store, RescanRequest(id: 3, days: 7), now: NOW))
        XCTAssertEqual(store.rescanSince, NOW.addingTimeInterval(-7 * 86400))
    }

    func testARescanOrderAlsoWidensTheNextSleepRead() {
        XCTAssertTrue(RescanRule.apply(store, RescanRequest(id: 3, days: 7), now: NOW))
        XCTAssertEqual(store.sleepRescanSince, NOW.addingTimeInterval(-7 * 86400))
        store.rescanSince = nil   // the workouts consumed their part: the sleep one stays until sleep is read
        XCTAssertEqual(store.sleepRescanSince, NOW.addingTimeInterval(-7 * 86400))
    }
}
