import XCTest
@testable import AhiCore

final class PullRefreshTests: XCTestCase {
    func testReloadsCurrentPage() {
        let cur = URL(string: "https://ahilallevas.com/plan")!
        XCTAssertEqual(PullRefresh.reloadTarget(current: cur, last: nil, base: "https://ahilallevas.com"), cur)
    }
    func testFallsBackToLastThenBase() {
        let last = URL(string: "https://ahilallevas.com/hoy")!
        XCTAssertEqual(PullRefresh.reloadTarget(current: nil, last: last, base: "https://ahilallevas.com"), last)
        XCTAssertEqual(PullRefresh.reloadTarget(current: URL(string: "about:blank"), last: last, base: "https://ahilallevas.com"), last)
        XCTAssertEqual(PullRefresh.reloadTarget(current: nil, last: nil, base: "https://ahilallevas.com")?.absoluteString, "https://ahilallevas.com")
    }
}
