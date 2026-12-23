import XCTest
import HealthKit
@testable import AhiCore

// iOS twin of Android `RawFactsTest.kt` (tests/test_ios_paridad.py checks the names): the raw workout type, the pause list and the
// extras the server asks for (docs/PLAN_APP_OBEDECE.md). On iOS the pause list names its kind: manual (pause) or auto (motion).

private let T0 = ISO8601DateFormatter().date(from: "2026-11-25T13:00:00Z")!
private let END = T0.addingTimeInterval(1800)
private let ZONE = TimeZone(identifier: "America/Mexico_City")!

private func at(_ s: Double) -> Date { T0.addingTimeInterval(s) }

private func manual(_ pairs: (Double, Double)...) -> [PauseEvent] {
    pairs.flatMap { [PauseEvent(.manualPause, at($0.0)), PauseEvent(.manualResume, at($0.1))] }
}

private func auto(_ pairs: (Double, Double)...) -> [PauseEvent] {
    pairs.flatMap { [PauseEvent(.autoPause, at($0.0)), PauseEvent(.autoResume, at($0.1))] }
}

private func session(type: HKWorkoutActivityType = .running, events: [PauseEvent] = [], active: Double? = nil,
                     extras: [String: ExtraValue] = [:]) -> HkSession {
    HkSession(id: "s1", start: T0, end: END, startOffset: 0, endOffset: 0, activityType: type, origin: "com.x",
              pauseEvents: events, activeDurationS: active, extras: extras)
}

private func json(_ s: HkSession) -> [String: Any] {
    StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: END)!.json()
}

/// The pause list as «kind-from-to» text, read from the JSON a request would carry.
private func pausas(_ s: HkSession) -> [String] {
    let data = try! JSONSerialization.data(withJSONObject: json(s))
    let back = try! JSONSerialization.jsonObject(with: data) as! [String: Any]
    return (back["pausas"] as! [[Any]]).map { "\($0[0])-\($0[1])-\($0[2])" }
}

private func list(_ events: [PauseEvent]) -> [PauseListEntry] { Pauses.list(events, start: T0, end: END) }

private func spans(_ pairs: [(Double, Double)]) -> [[Int]] {
    Pauses.wholeSecondSpans(pairs.map { (at($0.0), at($0.1)) }, start: T0, end: END).map { [$0.0, $0.1] }
}

final class RawFactsTests: XCTestCase {
    private let hk = FakeHk()
    private let store = FakeStore()
    private let net = Net()

    private func run() async -> RunResult {
        await SourceSync(hk: hk, store: store, uploader: net, notifier: Shown(),
                         device: DeviceInfo(appVersion: "0.1.0", os: "17.4", model: "iPhone"), zone: { ZONE }, now: { END }).run()
    }

    func testRawTypeIsTheHealthConnectCodeAndAlwaysSent() {
        XCTAssertEqual(json(session())["tipo_origen"] as? Int, Int(HKWorkoutActivityType.running.rawValue))
        XCTAssertEqual(json(session())["tipo"] as? String, "correr")
        XCTAssertEqual(json(session(type: .traditionalStrengthTraining))["tipo_origen"] as? Int,
                       Int(HKWorkoutActivityType.traditionalStrengthTraining.rawValue))
    }

    func testRawTypeOfAnUnknownKindIsSentToo() {
        let j = StandardConverter.activity(session(type: .other), distanceM: nil, samples: [], zone: ZONE, now: END)!.json()
        XCTAssertEqual(j["tipo_origen"] as? Int, Int(HKWorkoutActivityType.other.rawValue))
    }

    func testPauseListHasNoKeyWithoutPauses() {
        XCTAssertNil(json(session())["pausas"])
        XCTAssertNil(json(session(active: 1800))["pausas"])
    }

    func testPauseListIsSentAsPausaFromTo() {
        let s = session(events: manual((600, 720)))
        XCTAssertEqual(pausas(s), ["manual-600-720"])
        XCTAssertEqual(json(s)["pausa_manual_s"] as? Int, 120)
        // The motion pauses of the watch are listed as auto, and the sums stay as they were.
        let both = session(events: manual((600, 720)) + auto((900, 960)))
        XCTAssertEqual(pausas(both), ["manual-600-720", "auto-900-960"])
        XCTAssertEqual(json(both)["pausa_auto_s"] as? Int, 60)
    }

    func testPauseListIsSortedAndMergedWhenOverlapping() {
        XCTAssertEqual(spans([(650, 900), (100, 200), (600, 700)]), [[100, 200], [600, 900]])
        XCTAssertEqual(spans([(900, 900), (620, 700), (600, 900)]), [[600, 900]])
        // Sorted by start across kinds, and the time inside a manual pause is not also listed as auto.
        XCTAssertEqual(list(auto((100, 200)) + manual((600, 720))).map(\.kind), ["auto", "manual"])
        XCTAssertEqual(list(manual((100, 300)) + auto((200, 400))), [PauseListEntry("manual", 100, 300), PauseListEntry("auto", 300, 400)])
    }

    func testTouchingPausesAreMerged() {
        XCTAssertEqual(spans([(100, 200), (200, 300)]), [[100, 300]])
        XCTAssertEqual(list(manual((100, 200), (200, 300))), [PauseListEntry("manual", 100, 300)])
    }

    func testPauseListIsClippedToTheWorkout() {
        XCTAssertEqual(spans([(-100, 50), (1700, 2500)]), [[0, 50], [1700, 1800]])
        XCTAssertEqual(list(manual((1700, 2500))), [PauseListEntry("manual", 1700, 1800)])
        XCTAssertEqual(list([PauseEvent(.manualPause, at(1700))]), [PauseListEntry("manual", 1700, 1800)])   // never resumed: runs to the end
    }

    func testPausesOutsideOrEmptyAreDropped() {
        XCTAssertEqual(spans([(-100, -10), (1900, 2000), (300, 300), (500, 400)]), [])
        XCTAssertEqual(list(manual((1900, 2000))), [])
    }

    func testPauseSecondsAreIntegersFromTheStartAndFromIsBeforeTo() {
        let p = spans([(10.9, 10.95), (20.9, 31.7)])
        XCTAssertEqual(p, [[20, 31]])
        XCTAssertTrue(p.allSatisfy { $0[0] < $0[1] })
    }

    func testPauseListHasAtMostTwoHundredEntries() {
        let many = (0..<300).flatMap { [PauseEvent(.manualPause, at(Double($0) * 5)), PauseEvent(.manualResume, at(Double($0) * 5 + 2))] }
        XCTAssertEqual(list(many).count, 200)
        XCTAssertEqual(pausas(session(events: many)).count, 200)
    }

    func testNoExtrasKeyIsEverSent() async {
        XCTAssertNil(json(session(events: manual((600, 720))))["extras"])
        _ = await run()   // connects: nothing is asked for by default
        hk.pages[store.token!] = ChangesPage(changes: [.sessionUpsert(session(extras: ["HKIndoorWorkout": .bool(true)]))], next: "n1", hasMore: false)
        net.bodies.removeAll()
        hk.extrasAsked.removeAll()
        _ = await run()
        XCTAssertTrue(hk.extrasAsked.allSatisfy { $0.isEmpty })
        XCTAssertEqual(net.bodies.count, 1)
        // Whatever a gateway returned, a workout with no names asked is sent without `extras` when the list is empty.
        XCTAssertNil((net.bodies[0]["actividades"] as! [[String: Any]])[0]["extras"])
    }

    // MARK: extras (iOS only: metadata of the workout)

    func testTheSyncAsksTheGatewayForTheStoredExtraNamesAndSendsWhatCameBack() async {
        store.syncConfig = SyncConfig(extras: ["HKIndoorWorkout", "HKElevationAscended"])
        _ = await run()
        hk.pages[store.token!] = ChangesPage(changes: [.sessionUpsert(session(extras: [
            "HKIndoorWorkout": .bool(true), "HKElevationAscended": .quantity(32.5, "m"),
        ]))], next: "n1", hasMore: false)
        hk.extrasAsked.removeAll()
        net.bodies.removeAll()
        _ = await run()
        XCTAssertEqual(hk.extrasAsked.first, ["HKIndoorWorkout", "HKElevationAscended"])
        let extras = (net.bodies[0]["actividades"] as! [[String: Any]])[0]["extras"] as! [String: Any]
        XCTAssertEqual(extras["HKIndoorWorkout"] as? Bool, true)
        XCTAssertEqual((extras["HKElevationAscended"] as? [Any])?[0] as? Double, 32.5)
        XCTAssertEqual((extras["HKElevationAscended"] as? [Any])?[1] as? String, "m")
    }

    func testBoolNumberAndShortTextAreKept() {
        XCTAssertEqual(ExtraValue.make(true), .bool(true))
        XCTAssertEqual(ExtraValue.make(NSNumber(value: false)), .bool(false))
        XCTAssertEqual(ExtraValue.make(NSNumber(value: 3)), .number(3))
        XCTAssertEqual(ExtraValue.make(2.5), .number(2.5))
        XCTAssertEqual(ExtraValue.make("Gym"), .text("Gym"))
        XCTAssertEqual(ExtraValue.make(String(repeating: "x", count: 40)), .text(String(repeating: "x", count: 40)))
        XCTAssertNil(ExtraValue.make(String(repeating: "x", count: 41)))
    }

    func testNonFiniteNumbersAndOtherTypesAreSkipped() {
        XCTAssertNil(ExtraValue.make(Double.nan))
        XCTAssertNil(ExtraValue.make(Double.infinity))
        XCTAssertNil(ExtraValue.make(Date()))
        XCTAssertNil(ExtraValue.make(Data([1, 2])))
        XCTAssertNil(ExtraValue.make(["a": 1]))
        XCTAssertNil(ExtraValue.make(HKQuantity(unit: .meter(), doubleValue: .infinity)))
    }

    private func assertQuantity(_ quantity: HKQuantity, _ value: Double, _ unit: String, line: UInt = #line) {
        guard case .quantity(let got, let gotUnit)? = ExtraValue.make(quantity) else { return XCTFail("no quantity", line: line) }
        XCTAssertEqual(got, value, accuracy: 1e-6, line: line)
        XCTAssertEqual(gotUnit, unit, line: line)
    }

    func testQuantitiesTryTheUnitsInOrder() {
        assertQuantity(HKQuantity(unit: .meterUnit(with: .centi), doubleValue: 1500), 15, "m")
        assertQuantity(HKQuantity(unit: .kilocalorie(), doubleValue: 300), 300, "kcal")
        assertQuantity(HKQuantity(unit: .degreeFahrenheit(), doubleValue: 212), 100, "degC")
        assertQuantity(HKQuantity(unit: .count(), doubleValue: 7), 7, "count")
        // HealthKit treats a percent as a count too (a fraction: 0.5 = 50 %), so it also comes out as count with the same number.
        assertQuantity(HKQuantity(unit: .percent(), doubleValue: 0.5), 0.5, "count")
        assertQuantity(HKQuantity(unit: .meter().unitDivided(by: .second()), doubleValue: 3), 3, "m/s")
        assertQuantity(HKQuantity(unit: .minute(), doubleValue: 2), 120, "s")
        let mets = HKUnit.kilocalorie().unitDivided(by: HKUnit.gramUnit(with: .kilo).unitMultiplied(by: .hour()))
        guard case .quantity(let value, let unit)? = ExtraValue.make(HKQuantity(unit: mets, doubleValue: 8)) else { return XCTFail("no quantity") }
        XCTAssertEqual(value, 8, accuracy: 1e-9)
        XCTAssertLessThanOrEqual(unit.count, 12)
        XCTAssertNil(ExtraValue.make(HKQuantity(unit: .gram(), doubleValue: 5)))   // a unit none of the list covers
    }

    func testExtrasJsonKeepsAtMostTwentyKeysAndIsNilWhenEmpty() {
        XCTAssertNil(Extras.json([:]))
        let many = Dictionary(uniqueKeysWithValues: (1...30).map { (String(format: "k%02d", $0), ExtraValue.number(Double($0))) })
        let out = Extras.json(many)!
        XCTAssertEqual(out.count, 20)
        XCTAssertNotNil(out["k01"])
        XCTAssertNil(out["k21"])
    }

    func testExtrasJsonDropsWhatTheServerWouldRefuse() {
        let out = Extras.json([
            "a": .number(.nan), "b": .text(String(repeating: "x", count: 41)), "c": .quantity(1, "kcal/(kg·hr)·x·y"),
            "d": .quantity(.infinity, "m"), "e": .bool(false), "": .bool(true), String(repeating: "k", count: 61): .bool(true),
        ])!
        XCTAssertEqual(Array(out.keys), ["e"])
        XCTAssertNil(Extras.json(["a": .number(.nan)]))
    }
}
