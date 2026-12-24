import XCTest

/// App Store screenshots for the disposable local demo. The views are listed in screens.json.
final class ScreenshotTests: XCTestCase {
    private struct Screen: Decodable {
        let name: String
        let path: String
        let anchors: [String: String]
    }

    private let base = "http://localhost:8001"
    private let email = "alex@example.invalid"

    override func setUp() {
        continueAfterFailure = false
    }

    @MainActor private func launch(path: String? = nil) throws -> XCUIApplication {
        let app = XCUIApplication()
        setupSnapshot(app)
        _ = try XCTUnwrap(argument("-AHI_CAPTURE_LOG", in: app), "Start this test with fastlane capturas")
        app.launchArguments += ["-AHI_BASE_URL", base]
        if let path { app.launchArguments += ["-AHI_START_PATH", path] }
        app.launch()
        let system = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let alert = system.alerts.firstMatch
        if alert.waitForExistence(timeout: 3) { alert.buttons.firstMatch.tap() }
        return app
    }

    private func argument(_ flag: String, in app: XCUIApplication) -> String? {
        let args = app.launchArguments
        guard let index = args.firstIndex(of: flag), index + 1 < args.count else { return nil }
        return args[index + 1]
    }

    private func lastCode(in logPath: String) -> String? {
        guard let text = try? String(contentsOfFile: logPath, encoding: .utf8),
              let regex = try? NSRegularExpression(pattern: ": (\\d{6})\\b") else { return nil }
        let ns = text as NSString
        guard let m = regex.matches(in: text, range: NSRange(location: 0, length: ns.length)).last else { return nil }
        return ns.substring(with: m.range(at: 1))
    }

    private func signInIfNeeded(_ app: XCUIApplication) throws {
        let emailButton = app.buttons["entry.email"]
        guard emailButton.waitForExistence(timeout: 8) else { return }
        let logPath = try XCTUnwrap(argument("-AHI_CAPTURE_LOG", in: app))
        emailButton.tap()
        let field = app.textFields["entry.email.field"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText(email)
        app.buttons["entry.send_code"].tap()
        let codeField = app.textFields["entry.code.field"]
        XCTAssertTrue(codeField.waitForExistence(timeout: 10))
        Thread.sleep(forTimeInterval: 1)
        let code = try XCTUnwrap(lastCode(in: logPath), "The local server did not log a sign-in code")
        codeField.tap()
        codeField.typeText(code)
        app.buttons["entry.enter"].tap()
        // First sign-in asks «¿Tienes un reloj inteligente?»: answer «No tengo» so the app goes straight to the web.
        let noWatch = app.buttons["connect.no"]
        if noWatch.waitForExistence(timeout: 10) { noWatch.tap() }
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
    }

    @MainActor func testScreenshots() throws {
        let manifest = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "screens", withExtension: "json"))
        let screens = try JSONDecoder().decode([Screen].self, from: Data(contentsOf: manifest))
        let initial = try launch()
        let languageArg = try XCTUnwrap(argument("-AppleLanguages", in: initial))
        let language = languageArg.trimmingCharacters(in: CharacterSet(charactersIn: "()\""))
        try signInIfNeeded(initial)
        initial.terminate()

        for screen in screens {
            let app = try launch(path: screen.path)
            let web = app.webViews.firstMatch
            let label = try XCTUnwrap(screen.anchors[language], "Missing \(language) anchor for \(screen.name)")
            let anchor = web.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] %@", label)).firstMatch
            XCTAssertTrue(anchor.waitForExistence(timeout: 25), "Missing '\(label)' in \(screen.name) at \(screen.path)")
            let testBanner = NSPredicate(format: "label BEGINSWITH %@ OR label BEGINSWITH %@", "Test account ·", "Cuenta de prueba ·")
            XCTAssertFalse(web.staticTexts.matching(testBanner).firstMatch.exists, "Test account banner in \(screen.name)")
            XCTAssertFalse(XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch.exists, "System alert in \(screen.name)")
            snapshot(screen.name, timeWaitingForIdle: 5)
            app.terminate()
        }
    }
}
