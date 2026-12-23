import XCTest
import HealthKit
@testable import AhiCore

// iOS twins of Android `PausesTest.kt` (tests/test_ios_paridad.py checks the names). The iOS-specific cases (manual vs
// automatic, unknown-kind gap) are in SourcesTests.

private let T0 = ISO8601DateFormatter().date(from: "2026-11-25T13:00:00Z")!
private let END = T0.addingTimeInterval(1800)
private let ZONE = TimeZone(identifier: "America/Mexico_City")!

final class PausesTests: XCTestCase {
    private func at(_ s: Double) -> Date { T0.addingTimeInterval(s) }

    /// Manual pauses as (from, to) pairs, in seconds from the start.
    private func events(_ pairs: [(Double, Double)]) -> [PauseEvent] {
        pairs.flatMap { [PauseEvent(.manualPause, at($0.0)), PauseEvent(.manualResume, at($0.1))] }
    }
    private func paused(_ pairs: [(Double, Double)]) -> Int { Pauses.facts(events(pairs), start: T0, end: END).manualS }

    private func json(_ events: [PauseEvent], active: Double? = nil) -> [String: Any] {
        let s = HkSession(id: "s1", start: T0, end: END, startOffset: 0, endOffset: 0, activityType: .running, origin: "com.x",
                          pauseEvents: events, activeDurationS: active)
        return StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: END)!.json()
    }

    func testNoSegmentsNoPause() { XCTAssertEqual(paused([]), 0) }
    func testOnePause() { XCTAssertEqual(paused([(600, 720)]), 120) }
    /// Manual and automatic pauses overlapping: the shared time counts once, as manual (200 s together).
    func testOverlappingPausesCountOnce() {
        let f = Pauses.facts(events([(600, 700)]) + [PauseEvent(.autoPause, at(650)), PauseEvent(.autoResume, at(800))], start: T0, end: END)
        XCTAssertEqual(f.manualS + f.autoS, 200)
        XCTAssertEqual(f.manualS, 100)
    }
    /// Events given out of order, an auto pause nested inside a manual one: 600...950 once.
    func testNestedAndUnsortedPausesCountOnce() {
        let list = events([(900, 950), (600, 900)]) + [PauseEvent(.autoResume, at(700)), PauseEvent(.autoPause, at(620))]
        let f = Pauses.facts(list, start: T0, end: END)
        XCTAssertEqual(f.manualS + f.autoS, 350)
    }
    func testPauseStickingOutPastTheEndIsClipped() { XCTAssertEqual(paused([(1700, 2500)]), 100) }
    func testPauseBeforeTheStartIsClipped() { XCTAssertEqual(paused([(-100, 50)]), 50) }
    func testPauseOutsideTheSessionIsIgnored() { XCTAssertEqual(paused([(-100, -10), (1900, 2000)]), 0) }

    func testJsonHasNoKeyWithoutPauses() {
        let j = json([], active: 1800)
        XCTAssertNil(j["pausa_s"]); XCTAssertNil(j["pausa_manual_s"]); XCTAssertNil(j["pausa_auto_s"])
    }

    func testJsonCarriesPausesAndKeepsTheTotalDuration() {
        let j = json(events([(600, 720)]), active: 1680)
        XCTAssertEqual(j["pausa_manual_s"] as? Int, 120)
        XCTAssertEqual(j["duracion_s"] as? Int, 1800)
        XCTAssertNil(j["pausa_s"])
    }

    func testPauseNeverExceedsTheTotal() {
        let j = json(events([(-5000, 99_999)]))
        XCTAssertLessThanOrEqual(j["pausa_manual_s"] as! Int + (j["pausa_auto_s"] as! Int), j["duracion_s"] as! Int)
    }

    func testDiagnosticCountsSegments() {
        let s = HkSession(id: "s1", start: T0, end: END, startOffset: 0, endOffset: 0, activityType: .running, origin: "com.x",
                          pauseEvents: events([(10, 20), (30, 40)]))
        let a = StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: END)!
        let d = Diagnostics.build(device: DeviceInfo(appVersion: "1", os: "17", model: "iPhone"), kinds: [], background: false,
                                  activities: [a, a], lastError: nil)
        XCTAssertEqual(d["pausas_manual_eventos"] as? Int, 4)
    }

    func testDiagnosticOmitsSegmentCountsWhenNoneWereWritten() {
        let s = HkSession(id: "s1", start: T0, end: END, startOffset: 0, endOffset: 0, activityType: .running, origin: "com.x")
        let a = StandardConverter.activity(s, distanceM: 5000, samples: [], zone: ZONE, now: END)!
        let d = Diagnostics.build(device: DeviceInfo(appVersion: "1", os: "17", model: "iPhone"), kinds: [], background: false,
                                  activities: [a], lastError: nil)
        XCTAssertEqual(d["pausas_manual_eventos"] as? Int, 0)
        XCTAssertEqual(d["pausas_auto_eventos"] as? Int, 0)
    }
}
