import XCTest
@testable import AhiCore

final class AppLinksTests: XCTestCase {
    private func dest(_ s: String, base: String = "https://ahilallevas.com") -> String? {
        AppLinks.destination(URL(string: s)!, base: base)
    }

    func testGroupInviteOpens() {
        XCTAssertEqual(dest("https://ahilallevas.com/grupos/unirse/abc-123_X"), "https://ahilallevas.com/grupos/unirse/abc-123_X")
    }

    func testQueryKeptAndOriginSwappedForDebugBase() {
        XCTAssertEqual(dest("https://ahilallevas.com/grupos/unirse/abc?x=1", base: "http://localhost:8000/"), "http://localhost:8000/grupos/unirse/abc?x=1")
    }

    func testOtherPathsAreNotOurs() {
        for p in ["/entrar", "/entrar/liga/abc", "/oauth/authorize", "/mcp", "/admin", "/api/app/x", "/invitacion/abc", "/", "/grupos/unirse/", "/grupos/unirse", "/grupos/unirse/../../admin"] {
            XCTAssertNil(dest("https://ahilallevas.com" + p), p)
        }
    }

    func testOtherHostsAndSchemesAreNotOurs() {
        XCTAssertNil(dest("https://evil.com/grupos/unirse/abc"))
        XCTAssertNil(dest("https://ahilallevas.com.evil.com/grupos/unirse/abc"))
        XCTAssertNil(dest("http://ahilallevas.com/grupos/unirse/abc"))
        XCTAssertNil(dest("https://user@ahilallevas.com/grupos/unirse/abc"))
        XCTAssertNil(dest("https://ahilallevas.com:8443/grupos/unirse/abc"))
    }
}
