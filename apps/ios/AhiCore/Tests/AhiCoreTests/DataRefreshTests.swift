import XCTest
@testable import AhiCore

// Port of Android `DataRefreshTest.kt` (same cases, same names; tests/test_ios_paridad.py checks it).

final class DataRefreshTests: XCTestCase {
    func testOnlyRunsThatChangedSomethingRefresh() {
        XCTAssertTrue(DataRefresh.changedData(.done(sent: 1, deleted: 0, resting: 0)))
        XCTAssertTrue(DataRefresh.changedData(.done(sent: 0, deleted: 1, resting: 0)))
        XCTAssertTrue(DataRefresh.changedData(.done(sent: 0, deleted: 0, resting: 2)))
        XCTAssertFalse(DataRefresh.changedData(.done(sent: 0, deleted: 0, resting: 0)))
        XCTAssertFalse(DataRefresh.changedData(.failed("net")))
        XCTAssertFalse(DataRefresh.changedData(.notConnected))
    }

    func testAfterRunCallsTheListenerOnlyWhenChanged() {
        var calls = 0
        let refresh = DataRefresh()
        refresh.listener = { calls += 1 }
        refresh.afterRun(.done(sent: 0, deleted: 0, resting: 0))
        XCTAssertEqual(calls, 0)
        refresh.afterRun(.done(sent: 2, deleted: 0, resting: 0))
        XCTAssertEqual(calls, 1)
        refresh.listener = nil
        refresh.afterRun(.done(sent: 2, deleted: 0, resting: 0))   // no page open: nothing happens
        XCTAssertEqual(calls, 1)
    }
}
