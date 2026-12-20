import XCTest
@testable import AhiCore

final class UpdatePromptTests: XCTestCase {
    private func resp(_ s: String, status: Int = 200) -> HttpResponse { HttpResponse(status: status, body: Data(s.utf8)) }

    func testRequest() {
        let r = UpdatePrompt.request(base: "https://ahilallevas.com/", build: 7)
        XCTAssertEqual(r.url, "https://ahilallevas.com/api/app/version?plataforma=ios&build=7"); XCTAssertEqual(r.method, "GET")
    }
    func testParse() {
        XCTAssertEqual(UpdatePrompt.parse(resp(#"{"accion":"obligatorio","build":9,"url":"u"}"#)), UpdateInfo(action: .forced, build: 9, url: "u"))
        XCTAssertEqual(UpdatePrompt.parse(resp(#"{"accion":"opcional","build":9}"#))?.action, .optional)
        XCTAssertEqual(UpdatePrompt.parse(resp(#"{"accion":"nada","build":9,"url":""}"#))?.action, UpdateAction.none)
    }
    func testParseUnusableIsNil() {
        XCTAssertNil(UpdatePrompt.parse(resp("{}", status: 500)))
        XCTAssertNil(UpdatePrompt.parse(resp("nope")))
        XCTAssertNil(UpdatePrompt.parse(resp(#"{"accion":"raro"}"#)))
    }
    func testThrottle() {
        let t = Date()
        XCTAssertTrue(UpdatePrompt.shouldCheck(now: t, last: nil))
        XCTAssertFalse(UpdatePrompt.shouldCheck(now: t.addingTimeInterval(599), last: t))
        XCTAssertTrue(UpdatePrompt.shouldCheck(now: t.addingTimeInterval(600), last: t))
        XCTAssertTrue(UpdatePrompt.shouldCheck(now: t, last: t.addingTimeInterval(100)), "clock went back")
    }
    func testVisible() {
        let opt = UpdateInfo(action: .optional, build: 8, url: "")
        XCTAssertEqual(UpdatePrompt.visible(opt, dismissedBuild: 0), .optional)
        XCTAssertEqual(UpdatePrompt.visible(opt, dismissedBuild: 8), UpdateAction.none)
        XCTAssertEqual(UpdatePrompt.visible(UpdateInfo(action: .optional, build: 9, url: ""), dismissedBuild: 8), .optional)
        XCTAssertEqual(UpdatePrompt.visible(UpdateInfo(action: .forced, build: 8, url: ""), dismissedBuild: 99), .forced)
        XCTAssertEqual(UpdatePrompt.visible(nil, dismissedBuild: 0), UpdateAction.none)
    }
    func testDestination() {
        let i = UpdateInfo(action: .forced, build: 8, url: "https://apps.apple.com/app/id1")
        XCTAssertEqual(UpdatePrompt.destination(i, isTestFlight: true), "itms-beta://")
        XCTAssertEqual(UpdatePrompt.destination(i, isTestFlight: false), "https://apps.apple.com/app/id1")
        XCTAssertEqual(UpdatePrompt.destination(UpdateInfo(action: .forced, build: 8, url: ""), isTestFlight: false), "itms-beta://")
    }
}
