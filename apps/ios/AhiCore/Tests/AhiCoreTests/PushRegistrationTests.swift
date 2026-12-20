import XCTest
@testable import AhiCore

final class PushRegistrationTests: XCTestCase {
    func testHexIsLowercaseAndZeroPadded() {
        XCTAssertEqual(PushRegistration.hex(Data([0x00, 0x0a, 0xff, 0x10])), "000aff10")
        XCTAssertEqual(PushRegistration.hex(Data()), "")
    }

    func testEnvironment() {
        XCTAssertEqual(PushRegistration.environment(isDebug: true), "sandbox")
        XCTAssertEqual(PushRegistration.environment(isDebug: false), "production")
    }

    func testUrlFromUserInfo() {
        XCTAssertEqual(PushRegistration.url(from: ["aps": ["alert": "x"], "url": "/grupo/3"]), "/grupo/3")
        XCTAssertNil(PushRegistration.url(from: ["aps": [:]]))
        XCTAssertNil(PushRegistration.url(from: ["url": "  "]))
        XCTAssertNil(PushRegistration.url(from: ["url": 5]))
    }

    func testNeedsSendingOnlyWhenTokenOrEnvironmentChanged() {
        let m = PushRegistration.marker(token: "abc", environment: "sandbox")
        XCTAssertFalse(PushRegistration.needsSending(token: "abc", environment: "sandbox", lastSent: m))
        XCTAssertTrue(PushRegistration.needsSending(token: "abd", environment: "sandbox", lastSent: m))
        XCTAssertTrue(PushRegistration.needsSending(token: "abc", environment: "production", lastSent: m))
        XCTAssertTrue(PushRegistration.needsSending(token: "abc", environment: "sandbox", lastSent: nil))
    }

    func testDeviceRequestBody() throws {
        let api = AppAPI(base: "https://ahilallevas.com/", transport: NoTransport())
        let r = api.deviceRequest(token: "ab12", environment: "sandbox")
        XCTAssertEqual(r.method, "POST")
        XCTAssertEqual(r.url, "https://ahilallevas.com/api/app/dispositivo")
        let d = try JSONSerialization.jsonObject(with: r.body!) as! [String: String]
        XCTAssertEqual(d, ["token_apns": "ab12", "plataforma": "ios", "entorno": "sandbox"])
    }

    func testDeleteRequestBody() throws {
        let api = AppAPI(base: "https://ahilallevas.com", transport: NoTransport())
        let r = api.deleteDeviceRequest(token: "ab12")
        XCTAssertEqual(r.method, "DELETE")
        let d = try JSONSerialization.jsonObject(with: r.body!) as! [String: String]
        XCTAssertEqual(d, ["token_apns": "ab12"])
    }
}

private struct NoTransport: HttpTransport {
    func send(_ request: HttpRequest) async throws -> HttpResponse { HttpResponse(status: 200, body: Data()) }
}
