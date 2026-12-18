import XCTest
@testable import AhiCore

final class StartupTests: XCTestCase {
    let base = "https://ahilallevas.com"

    func testInitialScreenBySession() {
        XCTAssertEqual(Startup.initialScreen(savedSession: nil), .entry)
        XCTAssertEqual(Startup.initialScreen(savedSession: ""), .entry)
        XCTAssertEqual(Startup.initialScreen(savedSession: "abc"), .web)
    }
    func testAppCookieMarksIosAndVersion() {
        let c = Startup.appCookie(version: "1.2", base: base)
        XCTAssertTrue(c.hasPrefix("ahi_app=ios/1.2;") && c.contains("HttpOnly") && c.contains("Secure"))
        XCTAssertFalse(Startup.appCookie(version: "1.2", base: "http://localhost:8000").contains("Secure"))
    }
    func testSessionCookieSecureOnlyOnHttps() {
        XCTAssertEqual(Startup.sessionCookie("v", base: base),
                       "sesion=v; Path=/; Max-Age=5184000; HttpOnly; SameSite=Lax; Secure")
        XCTAssertFalse(Startup.sessionCookie("v", base: "http://localhost:8000").contains("Secure"))
    }
    func testEmailAndCode() {
        XCTAssertTrue(Startup.isValidEmail(" a@b.com "))
        XCTAssertFalse(Startup.isValidEmail("a@b"))
        XCTAssertFalse(Startup.isValidEmail("hola"))
        XCTAssertEqual(Startup.codeOnly("12 3a456789"), "123456")
    }
    func testDetectsEntry() {
        XCTAssertTrue(Startup.isEntry("https://ahilallevas.com/entrar", base: base))
        XCTAssertTrue(Startup.isEntry("https://ahilallevas.com/entrar?x=1", base: base))
        XCTAssertFalse(Startup.isEntry("https://ahilallevas.com/entrar-no", base: base))
        XCTAssertFalse(Startup.isEntry("https://ahilallevas.com/", base: base))
        XCTAssertFalse(Startup.isEntry("https://otro.com/entrar", base: base))
        XCTAssertFalse(Startup.isEntry(nil, base: base))
    }
}
