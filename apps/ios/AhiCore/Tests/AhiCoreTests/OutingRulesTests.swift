import XCTest
@testable import AhiCore

/// Twin of Android `outing/OutingRulesTest`.
final class OutingRulesTests: XCTestCase {
    private func fix(_ tMs: Int64, _ lat: Double, _ accuracy: Double) -> Fix {
        Fix(tMs: tMs, lat: lat, lon: -99.0, accuracyM: accuracy, altM: nil)
    }

    func testServedValuesInsideTheRangeAreUsed() {
        let r = OutingRules.fromValues(version: 7, values: ["max_accuracy_m": 15.0, "stale_ms": 8_000.0])
        XCTAssertEqual(r.version, 7)
        XCTAssertEqual(r.maxAccuracyM, 15.0)
        XCTAssertEqual(r.staleMs, 8_000)
        XCTAssertEqual(r.maxSpeedMps, OutingRules().maxSpeedMps)
    }

    func testValuesOutsideTheRangeFallBackToTheDefault() {
        let range = OutingRules.ranges["max_accuracy_m"]!
        let tooHigh = OutingRules.fromValues(version: 2, values: ["max_accuracy_m": range.upperBound + 1])
        let tooLow = OutingRules.fromValues(version: 2, values: ["max_accuracy_m": range.lowerBound - 1])
        let notANumber = OutingRules.fromValues(version: 2, values: ["max_accuracy_m": .nan])
        for r in [tooHigh, tooLow, notANumber] { XCTAssertEqual(r.maxAccuracyM, OutingRules().maxAccuracyM) }
        XCTAssertEqual(OutingRules.fromValues(version: 2, values: ["max_accuracy_m": range.upperBound]).maxAccuracyM, range.upperBound)
    }

    func testUnknownKeysAreIgnored() {
        var expected = OutingRules()
        expected.version = 3
        XCTAssertEqual(OutingRules.fromValues(version: 3, values: ["nope": 1.0]), expected)
    }

    func testEveryDefaultIsInsideItsRange() {
        for (key, value) in OutingRules().toValues() { XCTAssertTrue(OutingRules.ranges[key]!.contains(value), key) }
        XCTAssertEqual(Set(OutingRules().toValues().map(\.0)), Set(OutingRules.ranges.keys))
    }

    func testValuesRoundTrip() {
        let r = OutingRules.fromValues(version: 4, values: ["min_step_m": 3.0, "stale_ms": 7_000.0])
        XCTAssertEqual(r, OutingRules.fromValues(version: 4, values: Dictionary(uniqueKeysWithValues: r.toValues())))
    }

    func testTheEngineFollowsItsRules() {
        let strict = OutingRules.fromValues(version: 2, values: ["max_accuracy_m": 8.0])
        XCTAssertTrue(OutingEngine().add(fix(0, 19.0, 12.0), receivedMs: 0))
        XCTAssertFalse(OutingEngine(rules: strict).add(fix(0, 19.0, 12.0), receivedMs: 0))
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 12.0, ageMs: 1_000), .weak)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 12.0, ageMs: 1_000, rules: strict), .none)
    }
}
