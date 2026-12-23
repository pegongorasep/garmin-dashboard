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

    func testDisconnectForgetsTheId() {
        store.rescanId = 4
        ConnectionLifecycle.disconnect(store)
        XCTAssertNil(store.rescanId)
    }
}
