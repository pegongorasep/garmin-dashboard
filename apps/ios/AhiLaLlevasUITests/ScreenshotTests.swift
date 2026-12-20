import XCTest

/// App Store screenshots (`fastlane capturas`). Debug build against the LOCAL temporary server
/// (`./run_web.sh --temporal` + `scripts/seed_local.py`), never production. The sign-in code is read from the
/// server log (`/tmp/ahi_web.log`, where the temporary server prints the e-mail it would have sent).
final class ScreenshotTests: XCTestCase {
    private let base = "http://localhost:8000"
    private let logPath = "/tmp/ahi_web.log"
    private let email = "admin@prueba.test"

    override func setUp() {
        continueAfterFailure = false
    }

    private func launch(path: String? = nil) -> XCUIApplication {
        let app = XCUIApplication()
        setupSnapshot(app)
        app.launchArguments += ["-AHI_BASE_URL", base]
        if let path { app.launchArguments += ["-AHI_START_PATH", path] }
        app.launch()
        return app
    }

    /// The last 6-digit code printed by the temporary server.
    private func lastCode() -> String? {
        guard let text = try? String(contentsOfFile: logPath, encoding: .utf8),
              let regex = try? NSRegularExpression(pattern: ": (\\d{6})\\b") else { return nil }
        let ns = text as NSString
        guard let m = regex.matches(in: text, range: NSRange(location: 0, length: ns.length)).last else { return nil }
        return ns.substring(with: m.range(at: 1))
    }

    private func signInIfNeeded(_ app: XCUIApplication) {
        let emailButton = app.buttons["entry.email"]
        guard emailButton.waitForExistence(timeout: 8) else { return }   // already signed in (session in the Keychain)
        emailButton.tap()
        let field = app.textFields["entry.email.field"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText(email)
        app.buttons["entry.send_code"].tap()
        let codeField = app.textFields["entry.code.field"]
        XCTAssertTrue(codeField.waitForExistence(timeout: 10))
        Thread.sleep(forTimeInterval: 1)
        guard let code = lastCode() else { return XCTFail("no code in \(logPath)") }
        codeField.tap()
        codeField.typeText(code)
        app.buttons["entry.enter"].tap()
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
    }

    func testScreenshots() {
        signInIfNeeded(launch())
        // name, page of the site (hash routes), seconds to let it load and animate
        let screens: [(String, String, UInt32)] = [
            ("01_Hoy", "/#hoy", 7),
            ("02_TuViaje", "/#viaje", 8),
            ("03_Grupo", "/#juntos/1", 8),
            ("04_Plan", "/#plan", 7),
            ("05_Progreso", "/#progreso", 7),
        ]
        for (name, path, wait) in screens {
            let app = launch(path: path)
            XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20), name)
            sleep(wait)
            XCTAssertFalse(app.buttons["entry.email"].exists, "login screen in \(name)")
            snapshot(name, timeWaitingForIdle: 5)
            app.terminate()
        }
    }
}
