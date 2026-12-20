import XCTest
@testable import AhiCore

final class AppAPITests: XCTestCase {
    final class Fake: HttpTransport {
        var response: HttpResponse?
        var error: Error = URLError(.notConnectedToInternet)
        var last: HttpRequest?
        init(_ status: Int = 200, _ body: String = "{}") { response = HttpResponse(status: status, body: Data(body.utf8)) }
        func send(_ request: HttpRequest) async throws -> HttpResponse {
            last = request
            guard let r = response else { throw error }
            return r
        }
    }
    func api(_ f: Fake) -> AppAPI { AppAPI(base: "https://ahilallevas.com/", transport: f) }
    func json(_ r: HttpRequest?) -> [String: String] {
        ((try? JSONSerialization.jsonObject(with: r?.body ?? Data())) as? [String: Any] ?? [:]).mapValues { "\($0)" }   // true -> "1"
    }

    func testEnterReadsSessionAndNew() async {
        let f = Fake(200, #"{"sesion":"abc","nuevo":true}"#)
        let r = await api(f).enter(email: "a@b.com", code: "123456")
        XCTAssertEqual(r, .ok(.session(Session(value: "abc", isNew: true))))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/entrar")
        XCTAssertEqual(f.last?.method, "POST")
        XCTAssertEqual(json(f.last), ["correo": "a@b.com", "codigo": "123456", "nuevo_ok": "1"])
    }
    func testMissingNewIsFalse() async {
        let r = await api(Fake(200, #"{"sesion":"abc"}"#)).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(r, .ok(.session(Session(value: "abc", isNew: false))))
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
        XCTAssertEqual(r1, .offline); XCTAssertEqual(r2, .server)
        XCTAssertEqual(r3, .server); XCTAssertEqual(r4, .server)
    }
    func testTransportErrorsAreClassified() async {
        func result(_ code: URLError.Code) async -> ApiResult<Bool> {
            let f = Fake(); f.response = nil; f.error = URLError(code)
            return await api(f).requestCode(email: "a@b.com", language: "es")
        }
        for c in [URLError.Code.notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff, .cannotConnectToHost, .dnsLookupFailed] {
            let r = await result(c); XCTAssertEqual(r, .offline, "\(c)")
        }
        let t = await result(.timedOut); XCTAssertEqual(t, .timeout)
        let o = await result(.secureConnectionFailed); XCTAssertEqual(o, .network)
        let f = Fake(); f.response = nil; f.error = CancellationError()
        let x = await api(f).requestCode(email: "a@b.com", language: "es"); XCTAssertEqual(x, .network)
    }
    func testCodeRequestIsOkOnlyForConfirmedOkTrue() async {
        for (status, body, want) in [(200, #"{"ok": true}"#, ApiResult<Bool>.ok(true)), (200, #"{"ok": false}"#, .server),
                                     (200, "{}", .server), (200, "<html>captive</html>", .server), (204, "", .server),
                                     (302, "", .server), (0, "", .server), (500, "{}", .server), (503, "", .server),
                                     (400, "{}", .invalid), (429, "{}", .limit)] {
            let r = await api(Fake(status, body)).requestCode(email: "a@b.com", language: "es")
            XCTAssertEqual(r, want, "\(status) \(body)")
        }
    }
    func testNonceAndGoogle() async {
        let f = Fake(200, #"{"nonce":"n1"}"#)
        let n = await api(f).nonce()
        XCTAssertEqual(n, .ok("n1"))
        XCTAssertEqual(f.last?.method, "GET"); XCTAssertNil(f.last?.body)
        let g = Fake(200, #"{"sesion":"s","nuevo":false}"#)
        _ = await api(g).google(idToken: "tok", nonce: "n1")
        XCTAssertEqual(json(g.last), ["id_token": "tok", "nonce": "n1", "nuevo_ok": "1"])
        XCTAssertEqual(g.last?.url, "https://ahilallevas.com/api/app/google")
    }
    func testAppleSendsRawNonceAndTokenAndHashIsHex() async {
        let f = Fake(200, #"{"sesion":"s","nuevo":true}"#)
        let r = await api(f).apple(identityToken: "tok", nonce: "n1")
        XCTAssertEqual(r, .ok(.session(Session(value: "s", isNew: true))))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/apple")
        XCTAssertEqual(json(f.last), ["identity_token": "tok", "nonce": "n1", "nuevo_ok": "1"])
        XCTAssertEqual(AppAPI.sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    }
    func testCodeRequestSendsEmailAndLanguage() async {
        let f = Fake(200, #"{"ok": true}"#)
        let r = await api(f).requestCode(email: "a@b.com", language: "es")
        XCTAssertEqual(r, .ok(true))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/codigo")
        XCTAssertEqual(json(f.last), ["correo": "a@b.com", "idioma": "es", "nuevo_ok": "1"])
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
        _ = s.begin(); s.codeRequested(.network, fromCodeStep: false); XCTAssertEqual(s.failure, .server)
        _ = s.begin(); XCTAssertNil(s.signedIn(.invalid, bad: .code)); XCTAssertEqual(s.failure, .code)
        _ = s.begin(); XCTAssertNil(s.signedIn(.invalid, bad: .google)); XCTAssertEqual(s.failure, .google)
        _ = s.begin(); XCTAssertNil(s.signedIn(.limit, bad: .code)); XCTAssertEqual(s.failure, .limit)
        _ = s.begin(); XCTAssertEqual(s.signedIn(.ok(.session(Session(value: "v", isNew: false))), bad: .code), .session(Session(value: "v", isNew: false)))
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

final class EntryFailureMappingTests: XCTestCase {
    func testEveryFailedRequestStaysOnEmailStepWithItsMessage() {
        let cases: [(ApiResult<Bool>, EntryFailure)] = [
            (.offline, .offline), (.timeout, .timeout), (.server, .server), (.network, .server),
            (.invalid, .server), (.limit, .limit), (.ok(false), .server)]
        for (result, want) in cases {
            var s = EntryState(); s.showEmail(); s.setEmail("a@b.com")
            XCTAssertTrue(s.begin()); XCTAssertTrue(s.busy)
            s.codeRequested(result, fromCodeStep: false)
            XCTAssertEqual(s.step, .email, "\(result)"); XCTAssertEqual(s.failure, want); XCTAssertFalse(s.busy)
            XCTAssertTrue(s.begin(), "retry possible")
        }
    }
    func testResendFailureKeepsCodeStepButDoesNotSayResent() {
        var s = EntryState(); s.step = .code
        _ = s.begin(); s.codeRequested(.offline, fromCodeStep: true)
        XCTAssertEqual(s.step, .code); XCTAssertFalse(s.resent); XCTAssertEqual(s.failure, .offline)
    }
    func testSignInFailuresMapAndNeverSignIn() {
        let cases: [(ApiResult<EntryOutcome>, EntryFailure)] = [
            (.offline, .offline), (.timeout, .timeout), (.server, .server), (.network, .server), (.invalid, .code), (.limit, .limit)]
        for (result, want) in cases {
            var s = EntryState(); _ = s.begin()
            XCTAssertNil(s.signedIn(result, bad: .code)); XCTAssertEqual(s.failure, want); XCTAssertFalse(s.busy)
        }
    }
    func testAppleCancelIsSilentAndFailureShowsMessage() {
        var s = EntryState(); _ = s.begin(); s.appleEnded(cancelled: true)
        XCTAssertNil(s.failure); XCTAssertFalse(s.busy)
        _ = s.begin(); s.appleEnded(cancelled: false); XCTAssertEqual(s.failure, .apple)
        _ = s.begin(); XCTAssertNil(s.signedIn(.invalid, bad: .apple)); XCTAssertEqual(s.failure, .apple)
    }
    func testNonceFailureStopsBusy() {
        var s = EntryState(); _ = s.begin()
        s.failed(ApiResult<String>.offline, bad: .google)
        XCTAssertEqual(s.failure, .offline); XCTAssertFalse(s.busy)
    }
}

final class NewAccountTests: XCTestCase {
    private let base = "https://ahilallevas.com"
    func api(_ f: AppAPITests.Fake) -> AppAPI { AppAPI(base: "https://ahilallevas.com/", transport: f) }
    typealias Fake = AppAPITests.Fake

    func testStateNuevoGivesTheQuestionPath() async {
        let f = Fake(200, #"{"estado":"nuevo","url":"/cuenta/nueva/abc","cookie":{"name":"registro_nuevo","value":"abc","path":"/","max_age":1800,"secure":true}}"#)
        let r149 = await api(f).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(r149, .ok(.newAccount(path: "/cuenta/nueva/abc", cookie: RegistrationCookie(name: "registro_nuevo", value: "abc", maxAge: 1800, secure: true))))
        let r842 = await api(f).google(idToken: "t", nonce: "n")
        XCTAssertEqual(r842, .ok(.newAccount(path: "/cuenta/nueva/abc", cookie: RegistrationCookie(name: "registro_nuevo", value: "abc", maxAge: 1800, secure: true))))
        let r445 = await api(f).apple(identityToken: "t", nonce: "n")
        XCTAssertEqual(r445, .ok(.newAccount(path: "/cuenta/nueva/abc", cookie: RegistrationCookie(name: "registro_nuevo", value: "abc", maxAge: 1800, secure: true))))
    }
    func testOnlyAPathUnderCuentaNuevaIsAccepted() async {
        let a: ApiResult<EntryOutcome> = await api(Fake(200, #"{"estado":"nuevo","url":"https://evil.example/x"}"#)).enter(email: "a@b.com", code: "1")
        let b: ApiResult<EntryOutcome> = await api(Fake(200, #"{"estado":"nuevo"}"#)).enter(email: "a@b.com", code: "1")
        let c: ApiResult<EntryOutcome> = await api(Fake(200, #"{"estado":"nuevo","url":"/cuenta/nueva/abc"}"#)).enter(email: "a@b.com", code: "1")
        let d: ApiResult<EntryOutcome> = await api(Fake(200, #"{"estado":"nuevo","url":"/cuenta/nueva/abc","cookie":{"name":"sesion","value":"x"}}"#)).enter(email: "a@b.com", code: "1")
        XCTAssertEqual(a, .server); XCTAssertEqual(b, .server)
        XCTAssertEqual(c, .server); XCTAssertEqual(d, .server)   // no cookie / not the registration cookie: refused
    }
    func testHandoffTradesTheLigaForTheSession() async {
        let f = Fake(200, #"{"sesion":"s2","nuevo":true}"#)
        let h = await api(f).handoff(liga: "L1")
        XCTAssertEqual(h, .ok(Session(value: "s2", isNew: true)))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/liga")
        XCTAssertEqual(try? JSONSerialization.jsonObject(with: f.last?.body ?? Data()) as? [String: String], ["liga": "L1"])
        let bad: ApiResult<Session> = await api(Fake(400, "{}")).handoff(liga: "L1")
        XCTAssertEqual(bad, .invalid)
    }
    func testHandoffPageParsing() {
        XCTAssertEqual(NewAccountHandoff.parse("\(base)/app/listo?c=abc-_1", base: base), NewAccountHandoff(liga: "abc-_1", next: nil))
        XCTAssertEqual(NewAccountHandoff.parse("\(base)/app/listo?c=abc&next=%2Fcuenta%2Fformas", base: base)?.next, "/cuenta/formas")
        XCTAssertNil(NewAccountHandoff.parse("\(base)/app/listo?c=abc&next=/admin", base: base)?.next)
    }
    func testHandoffRejectsAnythingElse() {
        XCTAssertNil(NewAccountHandoff.parse("https://evil.example/app/listo?c=abc", base: base))
        XCTAssertNil(NewAccountHandoff.parse("\(base)/app/listo", base: base))
        XCTAssertNil(NewAccountHandoff.parse("\(base)/app/listo?c=", base: base))
        XCTAssertNil(NewAccountHandoff.parse("\(base)/otra?c=abc", base: base))
        XCTAssertNil(NewAccountHandoff.parse("\(base)/app/listo?c=a%20b", base: base))
        XCTAssertNil(NewAccountHandoff.parse(nil, base: base))
    }
    func testQuestionURL() {
        XCTAssertEqual(NewAccountHandoff.questionURL(path: "/cuenta/nueva/abc", base: "https://ahilallevas.com/")?.absoluteString,
                       "https://ahilallevas.com/cuenta/nueva/abc")
        XCTAssertNil(NewAccountHandoff.questionURL(path: "/admin", base: base))
    }
}
