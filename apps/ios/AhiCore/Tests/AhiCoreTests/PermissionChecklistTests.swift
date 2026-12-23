import HealthKit
import XCTest
@testable import AhiCore

// Twin of Android `PermissionChecklistTest.kt` (same names; tests/test_ios_paridad.py checks it). iOS only knows whether a
// row was asked, never what was granted, and has no «background» row.

private final class ChecklistSleep: SleepGateway {
    var hrv: [HrvSample] = []
    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep] { [] }
    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample] { hrv }
    func shouldAskSleep() async -> Bool { false }
}

final class PermissionChecklistTests: XCTestCase {
    private let zone = TimeZone(identifier: "America/Merida")!
    private let now = ISO8601DateFormatter().date(from: "2026-12-22T18:00:00Z")!

    private func at(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }

    private func state(_ row: PermissionRow, _ read: TestRead) -> RowState { PermissionChecklist.rowState(row, asked: true, read: read) }

    func testARowNotAskedShowsTheButtonWhateverWasRead() {
        XCTAssertEqual(PermissionChecklist.rowState(.sleep, asked: false, read: TestRead(nights: 3)), .notAsked)
        XCTAssertEqual(PermissionChecklist.rowState(.sleep, asked: true, read: nil), .reading)
    }

    func testDataFoundShowsTheCount() {
        let read = TestRead(workouts: 9, workoutsWithHeart: 8, nights: 7, hrvNights: 6)
        XCTAssertEqual(state(.workouts, read), .found(9))
        XCTAssertEqual(state(.heart, read), .found(8, of: 9))
        XCTAssertEqual(state(.sleep, read), .found(7))
        XCTAssertEqual(state(.hrv, read), .found(6))
    }

    func testNothingFoundAndNoWorkoutsIsNoDataYet() {
        for row in PermissionRow.allCases { XCTAssertEqual(state(row, TestRead()), .noData) }
    }

    func testWorkoutsButNothingOfAKindMeansTheWatchDoesNotShareIt() {
        let read = TestRead(workouts: 4)
        for row in [PermissionRow.heart, .sleep, .hrv] { XCTAssertEqual(state(row, read), .notShared) }
    }

    func testRestingHeartRateCountsWhenThereAreNoWorkouts() {
        XCTAssertEqual(state(.heart, TestRead(restingDays: 12)), .foundResting(12))
        XCTAssertTrue(state(.heart, TestRead(restingDays: 12)).isFound)
    }

    func testTheBigButtonAsksForWhatIsMissingThenOnlyConnects() {
        XCTAssertEqual(PermissionChecklist.missing(asked: [.workouts, .sleep]), [.heart, .hrv])
        XCTAssertEqual(PermissionChecklist.primaryAction(asked: [.workouts], connected: true), .grantAll)
        XCTAssertEqual(PermissionChecklist.primaryAction(asked: Set(PermissionRow.allCases), connected: false), .connect)
        XCTAssertEqual(PermissionChecklist.primaryAction(asked: Set(PermissionRow.allCases), connected: true), .allGiven)
    }

    /// iOS only: the sync must not query a type the system was never asked about.
    func testTheSyncOnlyQueriesTheKindsAskedFor() {
        XCTAssertEqual(PermissionChecklist.kinds(asked: Set(PermissionRow.allCases)), Set(HkKind.allCases))
        XCTAssertEqual(PermissionChecklist.kinds(asked: [.heart, .sleep]), [.heartRate, .resting])
        XCTAssertEqual(PermissionChecklist.kinds(asked: [.sleep, .hrv]), [])
    }

    func testNightsFollowTheServerRuleAndSkipNapsAndTimeInBed() {
        let asleep = HKCategoryValueSleepAnalysis.asleepCore.rawValue
        func sleep(_ from: String, _ to: String, _ value: Int) -> RawSleep { RawSleep(value: value, start: at(from), end: at(to), app: "a") }
        let samples = [
            sleep("2026-12-20T05:00:00Z", "2026-12-20T06:00:00Z", asleep),   // 23:00 local of the 19th
            sleep("2026-12-20T08:00:00Z", "2026-12-20T09:00:00Z", asleep),   // same night
            sleep("2026-12-20T21:00:00Z", "2026-12-20T22:00:00Z", asleep),   // a 15:00 nap
            sleep("2026-12-21T05:00:00Z", "2026-12-21T06:00:00Z", HKCategoryValueSleepAnalysis.inBed.rawValue),
            sleep("2026-12-22T05:00:00Z", "2026-12-22T06:00:00Z", asleep),
        ]
        XCTAssertEqual(TestRead.nights(samples, zone: zone), 2)
    }

    func testHrvNightsOnlyCountNightSamples() {
        let samples = [
            HrvSample(time: at("2026-12-20T05:00:00Z"), ms: 40), HrvSample(time: at("2026-12-20T09:00:00Z"), ms: 41),
            HrvSample(time: at("2026-12-20T20:00:00Z"), ms: 50),   // 14:00 local
            HrvSample(time: at("2026-12-22T05:00:00Z"), ms: 42),
        ]
        XCTAssertEqual(TestRead.hrvNights(samples, zone: zone), 2)
    }

    func testTheTestReadOnlyReadsTheAskedRows() async {
        let hk = FakeHk()
        hk.modified = [session("a", at("2026-12-20T13:00:00Z")), session("b", at("2026-12-21T13:00:00Z"))]
        hk.samples = [HrSample(time: at("2026-12-20T13:01:00Z"), bpm: 120)]
        let sleep = ChecklistSleep()
        sleep.hrv = [HrvSample(time: at("2026-12-22T08:00:00Z"), ms: 40)]

        let all = await TestRead.run(rows: Set(PermissionRow.allCases), hk: hk, sleep: sleep, now: now, zone: zone)
        XCTAssertEqual(all, TestRead(workouts: 2, workoutsWithHeart: 2, hrvNights: 1))

        let onlyHrv = await TestRead.run(rows: [.hrv], hk: hk, sleep: sleep, now: now, zone: zone)
        XCTAssertEqual(onlyHrv, TestRead(hrvNights: 1))
    }

    private func session(_ id: String, _ start: Date) -> HkSession {
        HkSession(id: id, start: start, end: start.addingTimeInterval(1800), startOffset: nil, endOffset: nil,
                  activityType: .running, origin: "com.garmin.connect")
    }
}
