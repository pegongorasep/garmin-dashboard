import XCTest
@testable import AhiCore

final class AppURLsTests: XCTestCase {
    let base = "https://ahilallevas.com"

    func testSameDomainIsInternal() {
        XCTAssertTrue(AppURLs.isInternal("https://ahilallevas.com/plan", base: base))
        XCTAssertTrue(AppURLs.isInternal("https://AhiLaLlevas.com/", base: base))
    }
    func testOtherDomainIsExternal() {
        XCTAssertFalse(AppURLs.isInternal("https://garmin.com/x", base: base))
        XCTAssertFalse(AppURLs.isInternal("https://ahilallevas.com.malo.com/", base: base))
        XCTAssertFalse(AppURLs.isInternal("https://www.ahilallevas.com/", base: base))
    }
    func testOtherSchemeIsExternal() {
        XCTAssertFalse(AppURLs.isInternal("http://ahilallevas.com/", base: base))
        XCTAssertFalse(AppURLs.isInternal("mailto:a@b.com", base: base))
    }
    func testBrokenUrlIsExternal() {
        XCTAssertFalse(AppURLs.isInternal("no es url", base: base))
        XCTAssertFalse(AppURLs.isInternal("", base: base))
    }
    func testDebugBaseWithPort() {
        let local = "http://localhost:8000"
        XCTAssertTrue(AppURLs.isInternal("http://localhost:8000/data.json", base: local))
        XCTAssertFalse(AppURLs.isInternal("http://localhost:9000/", base: local))
    }
    func testBridgeOnlyOnSite() {
        XCTAssertTrue(AppURLs.canUseBridge("https://ahilallevas.com/hoy", base: base))
        XCTAssertFalse(AppURLs.canUseBridge("https://otro.com/", base: base))
        XCTAssertFalse(AppURLs.canUseBridge(nil, base: base))
    }
    func testUserAgentCarriesMark() {
        XCTAssertEqual(AppURLs.userAgent(webView: "Mozilla/5.0 Safari/1", version: "0.1.0"),
                       "Mozilla/5.0 Safari/1 AhiLaLlevasApp/0.1.0 (ios)")
    }
}

extension AppURLsTests {
    func testApplicationNameForWebKit() {
        XCTAssertEqual(AppURLs.applicationName(version: "0.1.0"), "AhiLaLlevasApp/0.1.0 (ios)")
    }
}
