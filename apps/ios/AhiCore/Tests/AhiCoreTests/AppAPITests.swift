import XCTest
@testable import AhiCore

final class AppAPITests: XCTestCase {
    final class Fake: HttpTransport {
        var response: HttpResponse?
        var last: HttpRequest?
        init(_ status: Int = 200, _ body: String = "{}") { response = HttpResponse(status: status, body: Data(body.utf8)) }
        func send(_ request: HttpRequest) async throws -> HttpResponse {
            last = request
            guard let r = response else { throw URLError(.notConnectedToInternet) }
            return r
        }
    }
    func api(_ f: Fake) -> AppAPI { AppAPI(base: "https://ahilallevas.com/", transport: f) }
    func json(_ r: HttpRequest?) -> [String: String] {
        (try? JSONSerialization.jsonObject(with: r?.body ?? Data())) as? [String: String] ?? [:]
    }

    func testEnterReadsSessionAndNew() async {
        let f = Fake(200, #"{"sesion":"abc","nuevo":true}"#)
        let r = await api(f).enter(email: "a@b.com", code: "123456")
        XCTAssertEqual(r, .ok(Session(value: "abc", isNew: true)))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/entrar")
        XCTAssertEqual(f.last?.method, "POST")
        XCTAssertEqual(json(f.last), ["correo": "a@b.com", "codigo": "123456"])
    }
    func testMissingNewIsFalse() async {
        let r = await api(Fake(200, #"{"sesion":"abc"}"#)).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(r, .ok(Session(value: "abc", isNew: false)))
    }
    func testBadCodeIs400() async {
        let r = await api(Fake(400, #"{"error":"no"}"#)).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(r, .invalid)
    }
    func testTooManyIs429() async {
        let r = await api(Fake(429)).google(idToken: "t", nonce: "n")
        XCTAssertEqual(r, .limit)
    }
    func testNetworkAndServerErrorsAndUnreadableBodies() async {
        let none = Fake(); none.response = nil
        let r1 = await api(none).nonce()
        let r2 = await api(Fake(503, "")).nonce()
        let r3 = await api(Fake(200, "{}")).enter(email: "a@b.com", code: "1")
        let r4 = await api(Fake(200, "no json")).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(r1, .network); XCTAssertEqual(r2, .network)
        XCTAssertEqual(r3, .network); XCTAssertEqual(r4, .network)
    }
    func testNonceAndGoogle() async {
        let f = Fake(200, #"{"nonce":"n1"}"#)
        let n = await api(f).nonce()
        XCTAssertEqual(n, .ok("n1"))
        XCTAssertEqual(f.last?.method, "GET"); XCTAssertNil(f.last?.body)
        let g = Fake(200, #"{"sesion":"s","nuevo":false}"#)
        _ = await api(g).google(idToken: "tok", nonce: "n1")
        XCTAssertEqual(json(g.last), ["id_token": "tok", "nonce": "n1"])
        XCTAssertEqual(g.last?.url, "https://ahilallevas.com/api/app/google")
    }
    func testCodeRequestSendsEmailAndLanguage() async {
        let f = Fake()
        let r = await api(f).requestCode(email: "a@b.com", language: "es")
        XCTAssertEqual(r, .ok(true))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/codigo")
        XCTAssertEqual(json(f.last), ["correo": "a@b.com", "idioma": "es"])
    }
}

final class EntryFlowTests: XCTestCase {
    func testHappyPathEmailToCode() {
        var s = EntryState()
        s.showEmail(); XCTAssertEqual(s.step, .email)
        s.setEmail(" a@b.com ")
        XCTAssertTrue(s.emailIsAskable()); XCTAssertEqual(s.trimmedEmail, "a@b.com")
        XCTAssertTrue(s.begin()); XCTAssertFalse(s.begin())
        s.codeRequested(.ok(true), fromCodeStep: false)
        XCTAssertEqual(s.step, .code); XCTAssertFalse(s.busy); XCTAssertEqual(s.code, "")
    }
    func testInvalidEmailAndShortCode() {
        var s = EntryState(); s.setEmail("nope")
        XCTAssertFalse(s.emailIsAskable()); XCTAssertEqual(s.failure, .email)
        s.setCode("12a34"); XCTAssertEqual(s.code, "1234"); XCTAssertNil(s.failure)
        XCTAssertFalse(s.codeIsComplete()); XCTAssertEqual(s.failure, .code)
        s.setCode("1234567"); XCTAssertEqual(s.code, "123456"); XCTAssertTrue(s.codeIsComplete())
    }
    func testResendStaysOnCodeStep() {
        var s = EntryState(); s.step = .code; s.code = "12"
        _ = s.begin(); s.codeRequested(.ok(true), fromCodeStep: true)
        XCTAssertEqual(s.step, .code); XCTAssertTrue(s.resent); XCTAssertEqual(s.code, "12")
    }
    func testFailures() {
        var s = EntryState(); _ = s.begin()
        s.codeRequested(.limit, fromCodeStep: false); XCTAssertEqual(s.failure, .limit); XCTAssertFalse(s.busy)
        _ = s.begin(); s.codeRequested(.network, fromCodeStep: false); XCTAssertEqual(s.failure, .network)
        _ = s.begin(); XCTAssertNil(s.signedIn(.invalid, bad: .code)); XCTAssertEqual(s.failure, .code)
        _ = s.begin(); XCTAssertNil(s.signedIn(.invalid, bad: .google)); XCTAssertEqual(s.failure, .google)
        _ = s.begin(); XCTAssertNil(s.signedIn(.limit, bad: .code)); XCTAssertEqual(s.failure, .limit)
        _ = s.begin(); XCTAssertEqual(s.signedIn(.ok(Session(value: "v", isNew: false)), bad: .code)?.value, "v")
    }
    func testGoogleCancelIsSilentAndFailureShowsMessage() {
        var s = EntryState(); _ = s.begin(); s.googleEnded(cancelled: true)
        XCTAssertNil(s.failure); XCTAssertFalse(s.busy)
        _ = s.begin(); s.googleEnded(cancelled: false); XCTAssertEqual(s.failure, .google)
    }
    func testBackAndChangeEmailClearFailure() {
        var s = EntryState(); s.step = .code; s.failure = .code
        s.changeEmail(); XCTAssertEqual(s.step, .email); XCTAssertNil(s.failure)
        s.failure = .email; s.back(); XCTAssertEqual(s.step, .start); XCTAssertNil(s.failure)
    }
}
