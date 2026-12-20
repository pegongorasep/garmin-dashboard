import XCTest
@testable import AhiCore

final class BridgeTests: XCTestCase {
    func testParsesTheFourFunctions() {
        XCTAssertEqual(BridgeCall.parse(["fn": "salir", "args": []]), .outing)
        XCTAssertEqual(BridgeCall.parse(["fn": "conectarReloj", "args": []]), .connectWatch)
        XCTAssertEqual(BridgeCall.parse(["fn": "sesionCerrada", "args": []]), .sessionClosed)
        XCTAssertEqual(BridgeCall.parse(["fn": "idioma", "args": ["en"]]), .language("en"))
        XCTAssertEqual(BridgeCall.parse(["fn": "tema", "args": ["light"]]), .theme("light"))
        XCTAssertEqual(BridgeCall.parse(["fn": "compartir", "args": ["hola", "https://x.com"]]),
                       .share(text: "hola", url: "https://x.com"))
    }
    func testUnknownOrBrokenIsIgnored() {
        XCTAssertNil(BridgeCall.parse(["fn": "formatear", "args": []]))
        XCTAssertNil(BridgeCall.parse("salir"))
        XCTAssertNil(BridgeCall.parse(["args": []]))
        XCTAssertEqual(BridgeCall.parse(["fn": "idioma", "args": [5]]), .language(nil))
    }
    func testShareContentJoinsNonBlank() {
        XCTAssertEqual(BridgeCall.shareContent(text: "a", url: "b"), "a\nb")
        XCTAssertEqual(BridgeCall.shareContent(text: "  ", url: "b"), "b")
        XCTAssertNil(BridgeCall.shareContent(text: nil, url: " "))
    }
    func testUserScriptDefinesAllFunctionsOnBaseOrigin() {
        let js = BridgeCall.userScript(base: "https://ahilallevas.com")
        for f in BridgeCall.functionNames { XCTAssertTrue(js.contains("\(f): function")) }
        XCTAssertTrue(js.contains("salir: function"))   // the native outing exists: the web shows «Empezar»
        XCTAssertTrue(js.contains("location.origin !== 'https://ahilallevas.com'"))
        XCTAssertTrue(BridgeCall.userScript(base: "http://localhost:8000").contains("'http://localhost:8000'"))
    }
}
