import XCTest
import HealthKit
@testable import AhiCore

// iOS twin of Android `SyncConfigTest.kt` (tests/test_ios_paridad.py checks the names): what the server decides about the sync
// (`fuentes`, docs/PLAN_APP_OBEDECE.md).

private let NOW = ISO8601DateFormatter().date(from: "2026-11-25T15:00:00Z")!
private let ZONE = TimeZone(identifier: "America/Mexico_City")!

private func parse(_ fuentes: String, _ extra: String = "") -> SyncConfig {
    let data = Data("{\"fuentes\": \(fuentes) \(extra)}".utf8)
    return SyncConfig.parse(try! JSONSerialization.jsonObject(with: data) as! [String: Any])
}

private func parseRoot(_ json: String) -> SyncConfig {
    SyncConfig.parse(try! JSONSerialization.jsonObject(with: Data(json.utf8)) as! [String: Any])
}

private func workout(_ id: String, daysAgo: Double = 0) -> HkSession {
    let start = NOW.addingTimeInterval(-daysAgo * 86400)
    return HkSession(id: id, start: start, end: start.addingTimeInterval(1800), startOffset: 0, endOffset: 0,
                     activityType: .running, origin: "com.apple.health.watch")
}

private final class SleepProbe: SleepGateway {
    var asked = false
    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep] {
        asked = true
        return [RawSleep(value: HKCategoryValueSleepAnalysis.asleepCore.rawValue, start: NOW.addingTimeInterval(-28800), end: NOW, app: "com.x")]
    }
    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample] { asked = true; return [] }
    func shouldAskSleep() async -> Bool { false }
}

final class SyncConfigTests: XCTestCase {
    private let hk = FakeHk()
    private let store = FakeStore()
    private let net = Net()

    private func run() async -> RunResult {
        await SourceSync(hk: hk, store: store, uploader: net, notifier: Shown(),
                         device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"), zone: { ZONE }, now: { NOW }).run()
    }

    private func connect() async {
        _ = await run()
        net.bodies.removeAll()
    }

    private func batchSizes() -> [Int] { net.bodies.map { ($0["actividades"] as? [Any])?.count ?? 0 } }

    func testMissingFuentesGivesTheCompiledDefaults() {
        let c = parseRoot("{}")
        XCTAssertEqual(c, SyncConfig())
        XCTAssertFalse(c.fromServer)
        XCTAssertTrue(c.activa)
        XCTAssertEqual(c.maxRescanDays, 30)
        XCTAssertEqual(c.batch, 20)
        XCTAssertEqual(c.periodicMinutes, 15)
        XCTAssertEqual(c.minBpm, 25)
        XCTAssertEqual(c.maxBpm, 250)
    }

    func testReadsEveryNumberOfTheServer() {
        let c = parse(#"{"activa": false, "max_dias_releer": 45, "lote": 10, "cada_min": 360, "fc_min": 30, "fc_max": 220, "extras": ["a"]}"#)
        XCTAssertTrue(c.fromServer)
        XCTAssertFalse(c.activa)
        XCTAssertEqual(c.maxRescanDays, 45)
        XCTAssertEqual(c.batch, 10)
        XCTAssertEqual(c.periodicMinutes, 360)
        XCTAssertEqual(c.minBpm, 30)
        XCTAssertEqual(c.maxBpm, 220)
        XCTAssertEqual(c.extras, ["a"])
    }

    func testEveryNumberIsClamped() {
        let high = parse(#"{"max_dias_releer": 500, "lote": 500, "cada_min": 99999, "fc_min": 400, "fc_max": 900}"#)
        XCTAssertEqual(high.maxRescanDays, 90)
        XCTAssertEqual(high.batch, 50)
        XCTAssertEqual(high.periodicMinutes, 1440)
        let low = parse(#"{"max_dias_releer": 0, "lote": -3, "cada_min": 1, "fc_min": 1, "fc_max": 21}"#)
        XCTAssertEqual(low.maxRescanDays, 1)
        XCTAssertEqual(low.batch, 1)
        XCTAssertEqual(low.periodicMinutes, 15)
        XCTAssertEqual(low.minBpm, 20)
        XCTAssertEqual(low.maxBpm, 21)
    }

    func testBadValuesFallBackToTheDefault() {
        let c = parse(#"{"activa": "no", "max_dias_releer": "x", "lote": null, "cada_min": [1], "fc_min": {}, "fc_max": true, "extras": 5}"#)
        var expected = SyncConfig()
        expected.fromServer = true
        XCTAssertEqual(c, expected)
        XCTAssertTrue(parse(#"{"activa": 0}"#).activa)   // a number is not a boolean
    }

    func testMinBpmNotBelowMaxBpmBringsBackBothDefaults() {
        let c = parse(#"{"fc_min": 200, "fc_max": 100}"#)
        XCTAssertEqual(c.minBpm, 25)
        XCTAssertEqual(c.maxBpm, 250)
        XCTAssertEqual(parse(#"{"fc_min": 120, "fc_max": 120}"#).minBpm, 25)
    }

    func testUnknownKeysAreIgnored() {
        let c = parse(#"{"lote": 7, "algo_nuevo": {"x": 1}, "otro": [1, 2]}"#, #","raiz": 1"#)
        XCTAssertEqual(c.batch, 7)
        XCTAssertEqual(c.maxRescanDays, 30)
    }

    func testExtrasKeepOnlyShortTextNames() {
        let long = String(repeating: "x", count: 81)
        let c = parse(#"{"extras": ["HKElevationAscended", 5, "", null, "\#(long)", "HKIndoorWorkout"]}"#)
        XCTAssertEqual(c.extras, ["HKElevationAscended", "HKIndoorWorkout"])
        let many = (1...30).map { "\"k\($0)\"" }.joined(separator: ",")
        XCTAssertEqual(parse("{\"extras\": [\(many)]}").extras.count, 20)
    }

    func testReleerInsideFuentesWinsOverTheTopLevelOne() {
        let c = parse(#"{"releer": {"id": 5, "dias": 10}}"#, #","releer": {"id": 3, "dias": 30}"#)
        XCTAssertEqual(c.rescan, RescanRequest(id: 5, days: 10))
    }

    func testTopLevelReleerIsTheFallback() {
        XCTAssertEqual(parse("{}", #","releer": {"id": 3, "dias": 30}"#).rescan, RescanRequest(id: 3, days: 30))
        XCTAssertEqual(parseRoot(#"{"releer": {"id": 3, "dias": 30}}"#).rescan, RescanRequest(id: 3, days: 30))
        XCTAssertNil(parse(#"{"releer": {"id": "x"}}"#).rescan)
    }

    func testTheDiagnosticRequestIsRead() {
        XCTAssertEqual(parse(#"{"diagnostico": {"id": 4}}"#).diagnosticId, 4)
        XCTAssertNil(parse(#"{"diagnostico": {"id": "a"}}"#).diagnosticId)
        XCTAssertNil(parse(#"{"diagnostico": {"id": -1}}"#).diagnosticId)
        XCTAssertNil(parse("{}").diagnosticId)
    }

    func testTheStoredFormReadsBackTheSameNumbers() {
        var c = parse(#"{"activa": false, "max_dias_releer": 45, "lote": 10, "cada_min": 360, "fc_min": 30, "fc_max": 220, "extras": ["a"], "diagnostico": {"id": 3}, "releer": {"id": 2, "dias": 9}}"#)
        c.rescan = nil
        XCTAssertEqual(SyncConfig.parse(["fuentes": c.stored()]), c)
        let text = String(data: try! JSONSerialization.data(withJSONObject: c.stored()), encoding: .utf8)!   // what the defaults hold
        let again = try! JSONSerialization.jsonObject(with: Data(text.utf8)) as! [String: Any]
        XCTAssertEqual(SyncConfig.parse(["fuentes": again]), c)
    }

    func testTheStoreAnswersCompiledDefaultsUntilTheServerSpeaks() {
        XCTAssertEqual(store.syncConfig, SyncConfig())
    }

    func testAnAnswerWithFuentesIsKeptAndOneWithoutLeavesTheStoredOne() async {
        net.results = [.ok([], rescan: nil, config: parse(#"{"lote": 7}"#))]
        await connect()
        XCTAssertEqual(store.syncConfig.batch, 7)
        hk.pages[store.token!] = ChangesPage(changes: [.sessionUpsert(workout("a"))], next: "n1", hasMore: false)
        net.results = [.ok([], rescan: nil, config: nil)]
        _ = await run()
        XCTAssertEqual(store.syncConfig.batch, 7)
    }

    func testTheUploadAnswerCarriesFuentes() async {
        struct Canned: HttpTransport {
            func send(_ request: HttpRequest) async throws -> HttpResponse {
                HttpResponse(status: 200, body: Data(#"{"nuevas":0,"fuentes":{"lote":9,"releer":{"id":4,"dias":8}}}"#.utf8))
            }
        }
        let api = AppAPI(base: "https://x.test/", transport: Canned())
        guard case .ok(_, let rescan, let config) = await api.uploadActivities(["fuente": "apple"]) else { return XCTFail("not ok") }
        XCTAssertEqual(rescan, RescanRequest(id: 4, days: 8))
        XCTAssertEqual(config?.batch, 9)
    }

    func testTheSyncUploadsInBatchesOfTheStoredSize() async {
        store.syncConfig = SyncConfig(batch: 2)
        await connect()
        let sessions = (1...5).map { workout("s\($0)", daysAgo: Double($0) / 100) }
        hk.pages[store.token!] = ChangesPage(changes: sessions.map { .sessionUpsert($0) }, next: "n1", hasMore: false)
        _ = await run()
        XCTAssertEqual(batchSizes(), [2, 2, 1])
    }

    func testTheRescanWindowIsCappedByTheStoredDays() async {
        store.syncConfig = SyncConfig(maxRescanDays: 7)
        await connect()
        store.rescanSince = NOW.addingTimeInterval(-20 * 86400)
        _ = await run()
        XCTAssertEqual(hk.modifiedAsked, NOW.addingTimeInterval(-7 * 86400))
    }

    func testHeartRateIsKeptInsideTheStoredRange() async {
        store.syncConfig = SyncConfig(minBpm: 40, maxBpm: 200)
        await connect()
        let s = workout("a")
        hk.pages[store.token!] = ChangesPage(changes: [.sessionUpsert(s)], next: "n1", hasMore: false)
        hk.samples = [30, 40, 120, 200, 210].enumerated().map { HrSample(time: s.start.addingTimeInterval(Double($0.offset) * 10), bpm: Int64($0.element)) }
        _ = await run()
        let points = ((net.bodies[0]["actividades"] as! [[String: Any]])[0]["fc"] as! [[Int]]).map { $0[1] }
        XCTAssertEqual(points, [40, 120, 200])
    }

    func testKillSwitchReadsNothingAndUploadsNothing() async {
        await connect()
        let token = store.token
        store.syncConfig = SyncConfig(activa: false)
        hk.pages[token!] = ChangesPage(changes: [.sessionUpsert(workout("a"))], next: "n1", hasMore: false)
        let probe = SleepProbe()
        let sleepNet = Net()
        let result = await run()
        let slept = await SleepSync(hk: probe, store: store, uploader: sleepNet, zone: { ZONE }, now: { NOW }).run()
        XCTAssertEqual(result, .paused)
        XCTAssertEqual(slept, .paused)
        XCTAssertTrue(net.bodies.isEmpty)
        XCTAssertTrue(sleepNet.bodies.isEmpty)
        XCTAssertFalse(probe.asked)
        XCTAssertEqual(hk.changesAsked, 0)
        XCTAssertNil(hk.modifiedAsked)
        XCTAssertEqual(store.token, token)
        XCTAssertEqual(store.sentIds, [])
        XCTAssertTrue(store.connected)
    }

    func testKillSwitchTurnedOffAgainReadsTheChangesThatWaited() async {
        await connect()
        let token = store.token!
        store.syncConfig = SyncConfig(activa: false)
        hk.pages[token] = ChangesPage(changes: [.sessionUpsert(workout("a"))], next: "n1", hasMore: false)
        _ = await run()
        store.syncConfig = SyncConfig(activa: true)
        _ = await run()
        let ids = net.bodies.flatMap { ($0["actividades"] as? [[String: Any]] ?? []).compactMap { $0["id"] as? String } }
        XCTAssertEqual(ids, ["a"])
    }

    func testTheVersionCheckKeepsTheConfigAndAsksForASyncOnlyWhenActive() async {
        await connect()
        let off = Data(#"{"accion": "nada", "fuentes": {"activa": false, "lote": 9, "releer": {"id": 5, "dias": 10}}}"#.utf8)
        XCTAssertFalse(VersionOrders.fromVersionBody(store, off, now: NOW))   // paused: nothing to start
        XCTAssertFalse(store.syncConfig.activa)
        XCTAssertEqual(store.syncConfig.batch, 9)
        XCTAssertEqual(store.rescanId, 5)   // the order is still remembered for when it is on again
        let on = Data(#"{"accion": "nada", "fuentes": {"activa": true, "lote": 9, "releer": {"id": 6, "dias": 10}}}"#.utf8)
        XCTAssertTrue(VersionOrders.fromVersionBody(store, on, now: NOW))
        XCTAssertTrue(store.syncConfig.activa)
    }

    func testTheVersionCheckWithoutFuentesKeepsTheStoredConfig() {
        store.syncConfig = SyncConfig(batch: 9)
        XCTAssertFalse(VersionOrders.fromVersionBody(store, Data(#"{"accion": "nada"}"#.utf8), now: NOW))
        XCTAssertEqual(store.syncConfig.batch, 9)
        XCTAssertFalse(VersionOrders.fromVersionBody(store, Data("not json".utf8), now: NOW))
        XCTAssertEqual(store.syncConfig.batch, 9)
    }
}
