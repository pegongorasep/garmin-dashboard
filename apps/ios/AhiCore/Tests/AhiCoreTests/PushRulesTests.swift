import XCTest
@testable import AhiCore

final class PushRulesTests: XCTestCase {
    let base = "https://ahilallevas.com"

    func testNoUrlDoesNotNavigate() { XCTAssertNil(PushRules.destination(nil, base: base)) }
    func testRelativePath() { XCTAssertEqual(PushRules.destination("/grupo/3", base: base), "\(base)/grupo/3") }
    func testSameSiteUrl() { XCTAssertEqual(PushRules.destination("\(base)/chat?x=1", base: base), "\(base)/chat?x=1") }
    func testOtherSiteGoesToBase() { XCTAssertEqual(PushRules.destination("https://malo.com/x", base: base), base) }
    func testOddSchemeGoesToBase() { XCTAssertEqual(PushRules.destination("intent://x", base: base), base) }
    func testDoubleSlashGoesToBase() { XCTAssertEqual(PushRules.destination("//malo.com/x", base: base), base) }
    func testBaseWithTrailingSlash() { XCTAssertEqual(PushRules.destination("/hoy", base: "\(base)/"), "\(base)/hoy") }

    func testBlankTagIsNil() {
        XCTAssertNil(PushRules.tag(["tag": " "]))
        XCTAssertEqual(PushRules.tag(["tag": "chat-1"]), "chat-1")
        XCTAssertNil(PushRules.tag([:]))
    }
    func testEmptyTextIsNotShown() {
        XCTAssertNil(PushRules.text(title: nil, body: ""))
        let t = PushRules.text(title: "T", body: nil)
        XCTAssertEqual(t?.title, "T")
        XCTAssertEqual(t?.body, "")
    }
}
