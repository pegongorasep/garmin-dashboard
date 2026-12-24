import XCTest
import HealthKit
@testable import AhiCore

private let NOW = Date(timeIntervalSince1970: 1_766_500_000)
private let APP = "com.apple.health.ABC"

private func raw(_ value: HKCategoryValueSleepAnalysis, _ ago: Double, _ app: String = APP) -> RawSleep {
    RawSleep(value: value.rawValue, start: NOW.addingTimeInterval(-ago), end: NOW.addingTimeInterval(-ago + 600), app: app)
}

private final class FakeSleepHk: SleepGateway {
    var sleep: [RawSleep] = []
    var hrv: [HrvSample] = []
    var sleepError: Error?
    var ask = false
    var reads: [Date] = []
    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep] {
        reads.append(from)
        if let sleepError { throw sleepError }
        return sleep
    }
    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample] { hrv }
    func shouldAskSleep() async -> Bool { ask }
}

private final class SleepNet: Uploader {
    var result: UploadResult = .ok([])
    var bodies: [[String: Any]] = []
    func upload(_ body: [String: Any]) async -> UploadResult { bodies.append(body); return result }
}

private final class SpySleepTransport: HttpTransport {
    var last: HttpRequest?
    func send(_ request: HttpRequest) async throws -> HttpResponse { last = request; return HttpResponse(status: 200, body: Data(#"{"noches":1}"#.utf8)) }
}

final class SleepSyncTests: XCTestCase {
    private let hk = FakeSleepHk()
    private let net = SleepNet()
    private let store = FakeStore()

    private func sync() -> SleepSync {
        SleepSync(hk: hk, store: store, uploader: net, zone: { TimeZone(identifier: "America/Merida")! }, now: { NOW })
    }

    func testHealthKitValuesMapToServerNames() {
        let values: [HKCategoryValueSleepAnalysis] = [.inBed, .awake, .asleepCore, .asleepDeep, .asleepREM, .asleepUnspecified]
        XCTAssertEqual(values.map { SleepUpload.kind($0.rawValue) }, ["cama", "despierto", "ligero", "profundo", "rem", "dormido"])
        XCTAssertNil(SleepUpload.kind(99))
    }

    func testBodyFollowsTheContract() {
        let snapshot = SleepSnapshot(from: NOW.addingTimeInterval(-3 * 86400), sleep: [raw(.asleepDeep, 1000, String(repeating: "a", count: 90))],
                                     hrv: [HrvSample(time: NOW, ms: 48.24)])
        let body = SleepUpload.body(snapshot, zone: "America/Merida")!
        XCTAssertEqual(body["fuente"] as? String, "apple")
        XCTAssertEqual(body["vfc_tipo"] as? String, "sdnn")
        XCTAssertEqual(body["zona"] as? String, "America/Merida")
        XCTAssertEqual(body["desde"] as? String, ISO8601DateFormatter().string(from: snapshot.from))
        let interval = (body["sueno"] as! [[Any]])[0]
        XCTAssertEqual(interval[0] as? String, "profundo")
        XCTAssertEqual(interval[1] as? Int, 1_766_499_000)
        XCTAssertEqual(interval[2] as? Int, 1_766_499_600)
        XCTAssertEqual((interval[3] as? String)?.count, 80)
        XCTAssertEqual((body["vfc"] as! [[Any]])[0][1] as? Double, 48.2)
    }

    func testOverTheLimitKeepsTheNewestAndMovesTheWindow() {
        let from = NOW.addingTimeInterval(-30 * 86400)
        let sleep = (0...SleepUpload.maxItems).map { raw(.asleepCore, Double(100_000 - $0)) }
        let body = SleepUpload.body(SleepSnapshot(from: from, sleep: sleep, hrv: []), zone: "UTC")!
        XCTAssertEqual((body["sueno"] as! [[Any]]).count, SleepUpload.maxItems)
        XCTAssertEqual(body["desde"] as? String, ISO8601DateFormatter().string(from: sleep[1].start))
    }

    func testThirtyDaysUntilOneUploadGotThroughThenThree() async {
        hk.sleep = [raw(.asleepCore, 1000)]
        net.result = .retry("red")
        var r = await sync().run()
        XCTAssertEqual(r, .failed("red"))
        XCTAssertFalse(store.sleepSent)
        net.result = .ok([])
        r = await sync().run()
        XCTAssertEqual(r, .sent)
        _ = await sync().run()
        XCTAssertEqual(hk.reads, [30, 30, 3].map { NOW.addingTimeInterval(-Double($0) * 86400) })
    }

    func testARescanOrderWidensTheSleepReadOnceThenClears() async {
        hk.sleep = [raw(.asleepCore, 1000)]
        store.sleepSent = true
        store.sleepRescanSince = NOW.addingTimeInterval(-7 * 86400)
        var r = await sync().run()
        XCTAssertEqual(r, .sent)
        XCTAssertNil(store.sleepRescanSince)
        r = await sync().run()
        XCTAssertEqual(hk.reads, [7, 3].map { NOW.addingTimeInterval(-Double($0) * 86400) })
    }

    func testAFailedSleepUploadKeepsTheRescanOrder() async {
        hk.sleep = [raw(.asleepCore, 1000)]
        net.result = .retry("red")
        store.sleepSent = true
        store.sleepRescanSince = NOW.addingTimeInterval(-7 * 86400)
        _ = await sync().run()
        XCTAssertNotNil(store.sleepRescanSince)
    }

    func testTheSleepRescanIsLimitedByTheServerMaximum() async {
        store.sleepSent = true
        store.syncConfig.maxRescanDays = 10
        store.sleepRescanSince = NOW.addingTimeInterval(-60 * 86400)
        hk.sleep = [raw(.asleepCore, 1000)]
        _ = await sync().run()
        XCTAssertEqual(hk.reads, [NOW.addingTimeInterval(-10 * 86400)])
    }

    func testDiagnosticListsHrvPerNightWithoutValues() {
        let zone = TimeZone(identifier: "UTC")!
        func at(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }
        let hrv = [HrvSample(time: at("2026-12-21T02:10:00Z"), ms: 41), HrvSample(time: at("2026-12-21T02:50:00Z"), ms: 44),
                   HrvSample(time: at("2026-12-21T04:00:00Z"), ms: 50), HrvSample(time: at("2026-12-20T05:00:00Z"), ms: 39)]
        let sleep = [RawSleep(value: HKCategoryValueSleepAnalysis.asleepCore.rawValue, start: at("2026-12-20T23:40:00Z"),
                              end: at("2026-12-21T03:00:00Z"), app: APP),
                     RawSleep(value: HKCategoryValueSleepAnalysis.asleepREM.rawValue, start: at("2026-12-21T03:00:00Z"),
                              end: at("2026-12-21T06:10:00Z"), app: APP),
                     RawSleep(value: HKCategoryValueSleepAnalysis.inBed.rawValue, start: at("2026-12-20T23:00:00Z"),
                              end: at("2026-12-21T06:30:00Z"), app: APP)]
        let d = SleepUpload.diagnostics(SleepSnapshot(from: NOW, sleep: sleep, hrv: hrv), shouldAsk: false, zone: zone)
        let nights = d["vfc_noches"] as! [String]
        XCTAssertEqual(nights, ["12-21 n=3 h=02,04 d=23:40-06:10", "12-20 n=1 h=05"])
        XCTAssertFalse(nights.joined().contains("41"))
    }

    func testDiagnosticKeepsOnlyTheLastFourteenNightsAndFitsTheServerCaps() {
        let zone = TimeZone(identifier: "UTC")!
        let base = ISO8601DateFormatter().date(from: "2026-12-01T00:30:00Z")!
        var hrv: [HrvSample] = []
        for day in 0..<20 { for hour in 0..<24 { hrv.append(HrvSample(time: base.addingTimeInterval(Double(day * 86400 + hour * 3600)), ms: 40)) } }
        let nights = SleepUpload.diagnostics(SleepSnapshot(from: NOW, sleep: [], hrv: hrv), shouldAsk: false, zone: zone)["vfc_noches"] as! [String]
        XCTAssertEqual(nights.count, 14)
        XCTAssertTrue(nights.allSatisfy { $0.count <= 100 })
        XCTAssertTrue(nights[0].hasPrefix("12-20"))
    }

    func testNothingToSendMakesNoRequest() async {
        let r = await sync().run()
        XCTAssertEqual(r, .nothing)
        XCTAssertTrue(net.bodies.isEmpty)
        XCTAssertFalse(store.sleepSent)
    }

    func testATypeNeverAskedAboutIsEmptyButALockedPhoneSendsNothing() async {
        hk.hrv = [HrvSample(time: NOW, ms: 40)]
        hk.sleepError = NSError(domain: HKError.errorDomain, code: HKError.errorAuthorizationNotDetermined.rawValue)
        var r = await sync().run()
        XCTAssertEqual(r, .sent)
        XCTAssertEqual((net.bodies[0]["sueno"] as! [[Any]]).count, 0)
        hk.sleepError = NSError(domain: HKError.errorDomain, code: HKError.errorDatabaseInaccessible.rawValue)
        r = await sync().run()
        XCTAssertEqual(r, .failed("hk_\(HKError.errorDatabaseInaccessible.rawValue)"))
        XCTAssertEqual(net.bodies.count, 1)
        XCTAssertNil(store.lastError)   // the workouts status is not touched
    }

    func testAKeyOfAnotherAccountDisconnects() async {
        hk.sleep = [raw(.asleepCore, 1000)]
        net.result = .otherAccount
        let r = await sync().run()
        XCTAssertEqual(r, .otherAccount)
        XCTAssertFalse(store.connected)
    }

    func testDiagnosticIsShortAndReadsHealthOnce() async {
        hk.sleep = [raw(.asleepCore, 3000), raw(.asleepREM, 2000), raw(.inBed, 1000, "com.other")]
        hk.hrv = [HrvSample(time: NOW, ms: 40)]
        hk.ask = true
        let s = sync()
        let d = await s.diagnostics()
        _ = await s.run()
        XCTAssertEqual(hk.reads.count, 1)
        XCTAssertEqual(d["sueno_intervalos"] as? Int, 3)
        XCTAssertEqual(d["sueno_tipos"] as? [String], ["cama", "ligero", "rem"])
        XCTAssertEqual(d["sueno_origenes"] as? [String], ["\(APP):2", "com.other:1"])
        XCTAssertEqual(d["vfc_muestras"] as? Int, 1)
        XCTAssertEqual(d["sueno_pedir"] as? String, "si")
        let all = Diagnostics.build(device: DeviceInfo(appVersion: "1.0", os: "18", model: "iPhone"), kinds: Set(HkKind.allCases),
                                    background: true, activities: [], lastError: nil, extra: d)
        XCTAssertEqual(all["vfc_muestras"] as? Int, 1)
        XCTAssertLessThan(try! JSONSerialization.data(withJSONObject: all).count, 4096)
    }

    func testUploadGoesToTheSleepEndpointWithTheKey() async {
        let t = SpySleepTransport()
        let r = await AppAPI(base: "https://x.test", transport: t).uploadSleep(["fuente": "apple"], connection: "K")
        XCTAssertEqual(r, .ok([]))
        XCTAssertEqual(t.last?.url, "https://x.test/api/app/sueno")
        XCTAssertEqual(t.last?.headers, ["X-Ahi-Conexion": "K"])
    }
}
