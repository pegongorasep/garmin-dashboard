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

    func testOnlyOkSkipsTheReload() {
        XCTAssertFalse(PullRefresh.needsReload(after: "ok"))
        XCTAssertTrue(PullRefresh.needsReload(after: "falso"))
        XCTAssertTrue(PullRefresh.needsReload(after: "falta"))
        XCTAssertTrue(PullRefresh.needsReload(after: nil))
        XCTAssertTrue(PullRefresh.needsReload(after: 1))
    }

    func testHapticKindsMapAndUnknownIsIgnored() {
        XCTAssertEqual(HapticKind(name: "toque"), .tap)
        XCTAssertEqual(HapticKind(name: "listo"), .ready)
        XCTAssertEqual(HapticKind(name: "festejo"), .celebration)
        XCTAssertNil(HapticKind(name: "otro"))
        XCTAssertNil(HapticKind(name: "TOQUE"))
        XCTAssertNil(HapticKind(name: nil))
        XCTAssertEqual(HapticKind.tap.pulses.map(\.pulse), [.lightImpact])
        XCTAssertEqual(HapticKind.ready.pulses.map(\.pulse), [.success])
        let party = HapticKind.celebration.pulses
        XCTAssertEqual(party.count, 3)
        XCTAssertGreaterThan(party.last!.delay, HapticKind.ready.pulses.last!.delay)
        XCTAssertEqual(party.map(\.delay), party.map(\.delay).sorted())
    }

    func testBridgeParsesVibra() {
        XCTAssertEqual(BridgeCall.parse(["fn": "vibra", "args": ["festejo"]]), .haptic(.celebration))
        XCTAssertNil(BridgeCall.parse(["fn": "vibra", "args": ["nada"]]))
        XCTAssertNil(BridgeCall.parse(["fn": "vibra", "args": []]))
        XCTAssertTrue(BridgeCall.userScript(base: "https://ahilallevas.com").contains("vibra:"))
    }
}
