import XCTest
@testable import AhiCore

// Port of Android `SubirActividadesTest.kt`.

private final class SpyTransport: HttpTransport {
    var last: HttpRequest?
    let response: HttpResponse
    init(_ response: HttpResponse) { self.response = response }
    func send(_ request: HttpRequest) async throws -> HttpResponse { last = request; return response }
}

private struct FakeTransport: HttpTransport {
    let response: HttpResponse?
    func send(_ request: HttpRequest) async throws -> HttpResponse {
        guard let r = response else { throw URLError(.notConnectedToInternet) }
        return r
    }
}

final class SubirActividadesTests: XCTestCase {
    private func api(_ status: Int?, _ body: String = "") -> AppAPI {
        AppAPI(base: "https://x.test/", transport: FakeTransport(response: status.map { HttpResponse(status: $0, body: Data(body.utf8)) }))
    }
    private let body: [String: Any] = ["fuente": "apple"]

    func testOkReadsTheNotices() async {
        let r = await api(200, #"{"nuevas":2,"avisar":[{"tipo":"correr","km":5.2},{"tipo":"caminar","km":1.0},{"tipo":"yoga","km":9}]}"#).uploadActivities(body)
        XCTAssertEqual(r, .ok([NewActivity("correr", 5.2), NewActivity("caminar", 1.0)]))
    }

    func testOkWithoutNoticesIsEmpty() async {
        let r = await api(200, #"{"nuevas":0}"#).uploadActivities(body)
        XCTAssertEqual(r, .ok([]))
    }

    func testReadsTheRescanRequest() {
        XCTAssertEqual(AppAPI.rescanRequest(["releer": ["id": 3, "dias": 30]]), RescanRequest(id: 3, days: 30))
    }

    func testMissingOrMalformedIsNull() {
        XCTAssertNil(AppAPI.rescanRequest([:]))
        XCTAssertNil(AppAPI.rescanRequest(["releer": ["id": 3]]))
        XCTAssertNil(AppAPI.rescanRequest(["releer": "x"]))
    }

    func testReleerIsReadFromTheAnswer() async {
        let r = await api(200, #"{"nuevas":0,"releer":{"id":3,"dias":30}}"#).uploadActivities(body)
        XCTAssertEqual(r, .ok([], rescan: RescanRequest(id: 3, days: 30)))
        let old = await api(200, #"{"nuevas":0}"#).uploadActivities(body)
        XCTAssertEqual(old, .ok([]))
    }

    func testRetryableAndRefusedAreTold() async {
        let r1 = await api(nil).uploadActivities(body)
        let r2 = await api(401).uploadActivities(body)
        let r3 = await api(429).uploadActivities(body)
        let r4 = await api(503).uploadActivities(body)
        let r5 = await api(422, #"{"error":"tipo"}"#).uploadActivities(body)
        XCTAssertEqual(r1, .retry("red"))
        XCTAssertEqual(r2, .retry("sesion"))
        XCTAssertEqual(r3, .retry("limite"))
        XCTAssertEqual(r4, .retry("http_503"))
        XCTAssertEqual(r5, .rejected("http_422_tipo"))
    }

    func testRequestGoesToTheActivitiesEndpoint() {
        let req = api(200).activitiesRequest(body: Data("{}".utf8))
        XCTAssertEqual(req.url, "https://x.test/api/app/actividades")
        XCTAssertEqual(req.method, "POST")
    }

    func testOtherAccountIsTold() async {
        let r1 = await api(409, #"{"error":"otra_cuenta"}"#).uploadActivities(body, connection: "k")
        let r2 = await api(409, #"{"error":"otro"}"#).uploadActivities(body, connection: "k")
        XCTAssertEqual(r1, .otherAccount)
        XCTAssertEqual(r2, .rejected("http_409_otro"))
    }

    func testUploadCarriesTheConnectionKeyHeader() async {
        let t = SpyTransport(HttpResponse(status: 200, body: Data("{}".utf8)))
        _ = await AppAPI(base: "https://x.test", transport: t).uploadActivities(body, connection: "KEY1")
        XCTAssertEqual(t.last?.headers, ["X-Ahi-Conexion": "KEY1"])
        let t2 = SpyTransport(HttpResponse(status: 200, body: Data("{}".utf8)))
        _ = await AppAPI(base: "https://x.test", transport: t2).uploadActivities(body)
        XCTAssertEqual(t2.last?.headers, [:])
    }

    func testCreateAndRevokeTheKey() async {
        let t = SpyTransport(HttpResponse(status: 200, body: Data(#"{"conexion":"abc"}"#.utf8)))
        let r = await AppAPI(base: "https://x.test", transport: t).createConnection()
        XCTAssertEqual(r, .ok("abc"))
        XCTAssertEqual(t.last?.url, "https://x.test/api/app/conexion")
        _ = await AppAPI(base: "https://x.test", transport: t).revokeConnection(key: "abc")
        XCTAssertEqual(t.last?.url, "https://x.test/api/app/conexion/revocar")
        XCTAssertEqual(t.last?.headers, ["X-Ahi-Conexion": "abc"])
    }
}
