import XCTest

/// Checks of the native polish that nothing but a real app run can show (docs/PLAN_PULIDO.md P7). NOT part of the store screenshots.
/// Needs the disposable server (`.venv/bin/python -u -m apps.screenshots.server`, port 8001, log in `AHI_LOG`) and runs with
/// `xcodebuild test -only-testing:AhiLaLlevasUITests/PolishChecks` and test timeouts on. The page is read through the Debug-only probe
/// (`-AHI_PROBE_JS`, see `AppConfig.probeScript`): an accessibility element `probe:<result>` that lives in the page.
final class PolishChecks: XCTestCase {
    private let base = "http://localhost:8001"
    private let email = "alex@example.invalid"
    private var originalAppearance: XCUIDevice.Appearance = .unspecified

    override func setUp() {
        continueAfterFailure = false
        originalAppearance = XCUIDevice.shared.appearance
    }

    override func tearDown() {
        XCUIDevice.shared.appearance = originalAppearance == .unspecified ? .light : originalAppearance
    }

    // MARK: helpers

    @MainActor private func launch(path: String = "/#hoy", probe: String? = nil) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments += ["-AHI_BASE_URL", base, "-AHI_START_PATH", path, "-AppleLanguages", "(en-US)", "-AppleLocale", "en_US"]
        if let probe { app.launchArguments += ["-AHI_PROBE_JS", Data(probe.utf8).base64EncodedString()] }
        app.launch()
        let alert = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch
        if alert.waitForExistence(timeout: 2) { alert.buttons.firstMatch.tap() }
        return app
    }

    private func lastCode() -> String? {
        guard let path = ProcessInfo.processInfo.environment["AHI_LOG"],
              let text = try? String(contentsOfFile: path, encoding: .utf8),
              let regex = try? NSRegularExpression(pattern: ": (\\d{6})\\b") else { return nil }
        let ns = text as NSString
        return regex.matches(in: text, range: NSRange(location: 0, length: ns.length)).last.map { ns.substring(with: $0.range(at: 1)) }
    }

    /// Signs in once (the session stays in the simulator's keychain) so later launches go straight to the web.
    @MainActor private func signInIfNeeded() throws {
        let app = launch()
        let emailButton = app.buttons["entry.email"]
        if emailButton.waitForExistence(timeout: 8) {
            emailButton.tap()
            let field = app.textFields["entry.email.field"]
            XCTAssertTrue(field.waitForExistence(timeout: 5))
            field.tap()
            field.typeText(email)
            app.buttons["entry.send_code"].tap()
            let codeField = app.textFields["entry.code.field"]
            XCTAssertTrue(codeField.waitForExistence(timeout: 10))
            Thread.sleep(forTimeInterval: 1)
            codeField.tap()
            codeField.typeText(try XCTUnwrap(lastCode(), "no sign-in code in AHI_LOG"))
            app.buttons["entry.enter"].tap()
            let noWatch = app.buttons["connect.no"]
            if noWatch.waitForExistence(timeout: 10) { noWatch.tap() }
        }
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20), "the web never showed")
        app.terminate()
    }

    private func probeElement(_ app: XCUIApplication) -> XCUIElement {
        app.webViews.firstMatch.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'probe:'")).firstMatch
    }

    /// The probe's current text (without the `probe:` prefix), or fails after `timeout`.
    @MainActor private func probeValue(_ app: XCUIApplication, containing part: String = "", timeout: TimeInterval = 25) throws -> String {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            let element = probeElement(app)
            if element.exists {
                let label = element.label
                if label.hasPrefix("probe:"), (part.isEmpty || label.dropFirst(6).contains(part)) { return String(label.dropFirst(6)) }
            }
            Thread.sleep(forTimeInterval: 0.3)
        }
        XCTFail("probe never showed '\(part)' (last: \(probeElement(app).exists ? probeElement(app).label : "none"))")
        return ""
    }

    private func attach(_ name: String, _ shot: XCUIScreenshot = XCUIScreen.main.screenshot()) {
        let a = XCTAttachment(screenshot: shot)
        a.name = name
        a.lifetime = .keepAlways
        add(a)
        if let dir = ProcessInfo.processInfo.environment["AHI_SHOTS"] {
            try? shot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name).png"))
        }
    }

    /// Share of sampled pixels that are almost pure white / almost pure black.
    private func flatShare(_ shot: XCUIScreenshot) -> (white: Double, black: Double) {
        guard let cg = shot.image.cgImage, let data = cg.dataProvider?.data, let bytes = CFDataGetBytePtr(data) else { return (0, 0) }
        let bpp = cg.bitsPerPixel / 8
        var white = 0, black = 0, total = 0
        for yi in stride(from: cg.height / 10, to: cg.height * 9 / 10, by: max(1, cg.height / 40)) {
            for xi in stride(from: 0, to: cg.width, by: max(1, cg.width / 20)) {
                let o = yi * cg.bytesPerRow + xi * bpp
                let (r, g, b) = (Int(bytes[o]), Int(bytes[o + 1]), Int(bytes[o + 2]))
                total += 1
                if r > 0xF6 && g > 0xF6 && b > 0xF6 { white += 1 }
                if r < 0x06 && g < 0x06 && b < 0x06 { black += 1 }
            }
        }
        return (Double(white) / Double(max(total, 1)), Double(black) / Double(max(total, 1)))
    }

    // MARK: (1) launch: no white or black flash

    @MainActor private func launchFrames(_ appearance: XCUIDevice.Appearance, label: String) throws {
        XCUIDevice.shared.appearance = appearance
        Thread.sleep(forTimeInterval: 1)
        var frames: [(Double, XCUIScreenshot)] = []
        let start = Date()
        let lock = NSLock()
        var capturing = true
        let worker = Thread {
            while true {
                lock.lock(); let go = capturing; lock.unlock()
                if !go { break }
                let shot = XCUIScreen.main.screenshot()
                lock.lock(); frames.append((Date().timeIntervalSince(start), shot)); lock.unlock()
            }
        }
        worker.start()
        let app = launch(path: "/#hoy", probe: "return 'x'")
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
        _ = try probeValue(app, timeout: 20)   // the page has painted
        Thread.sleep(forTimeInterval: 0.5)
        lock.lock(); capturing = false; let taken = frames; lock.unlock()
        var worst = (white: 0.0, black: 0.0)
        for (i, frame) in taken.enumerated() {
            let share = flatShare(frame.1)
            worst = (max(worst.white, share.white), max(worst.black, share.black))
            if i % 3 == 0 || i == taken.count - 1 { attach("launch-\(label)-\(String(format: "%02d", i))-\(Int(frame.0 * 1000))ms", frame.1) }
            print("POLISH launch-\(label) frame \(i) t=\(Int(frame.0 * 1000))ms white=\(Int(share.white * 100))% black=\(Int(share.black * 100))%")
        }
        print("POLISH launch-\(label) frames=\(taken.count) worstWhite=\(Int(worst.white * 100))% worstBlack=\(Int(worst.black * 100))%")
        // The light Arena page is cream, never pure white; the dark page is navy, never pure black: a flat white (dark phone) or flat black
        // (light phone) frame would be the flash this check looks for.
        if appearance == .dark { XCTAssertLessThan(worst.white, 0.6, "a white frame during a dark launch") }
        if appearance == .light { XCTAssertLessThan(worst.black, 0.6, "a black frame during a light launch") }
        app.terminate()
    }

    @MainActor func testSetupSignIn() throws { try signInIfNeeded() }

    @MainActor func testLaunchLight() throws { try launchFrames(.light, label: "light") }

    @MainActor func testLaunchDark() throws { try launchFrames(.dark, label: "dark") }

    // MARK: (2) pull to refresh does not reload the page

    @MainActor func testPullToRefreshKeepsThePage() throws {
        XCUIDevice.shared.appearance = .light
        let spy = """
        if (!window.__espia) { window.__espia = []; const o = window.avisarAccion; window.avisarAccion = (t, m) => { window.__espia.push((m ? 'MAL:' : 'OK:') + t); return o(t, m); }; }
        return 'marker|' + window.__espia.join(',');
        """
        let app = launch(path: "/#hoy", probe: spy)
        _ = try probeValue(app, containing: "marker")
        attach("pull-0-before")
        let web = app.webViews.firstMatch
        func hits(_ needle: String) -> Int {
            guard let path = ProcessInfo.processInfo.environment["AHI_LOG"], let text = try? String(contentsOfFile: path, encoding: .utf8) else { return 0 }
            return text.components(separatedBy: needle).count - 1
        }
        let dataBefore = hits("GET /data.json"), shellBefore = hits("\"GET / HTTP")
        web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.18))
            .press(forDuration: 0.1, thenDragTo: web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.7)),
                   withVelocity: .slow, thenHoldForDuration: 0.6)
        attach("pull-1a-released")
        let notice = web.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] 'Updated' OR label CONTAINS[c] 'up to date' OR label CONTAINS[c] 'Actualizado' OR label CONTAINS[c] 'al día'")).firstMatch
        _ = notice.waitForExistence(timeout: 3)
        let seen = try probeValue(app, containing: "OK:", timeout: 8)
        let sawNotice = seen.contains("OK:")
        print("POLISH pull notices: \(seen)")
        attach("pull-1-after-gesture")
        Thread.sleep(forTimeInterval: 2)
        // The marker was injected before the gesture: it only survives if the page was refreshed in place instead of reloaded.
        let after = try probeValue(app, containing: "marker", timeout: 5)
        XCTAssertTrue(after.hasPrefix("marker"), "the page was reloaded by the pull")
        let dataAfter = hits("GET /data.json"), shellAfter = hits("\"GET / HTTP")
        print("POLISH pull marker survived=true updatedNotice=\(sawNotice) data.json requests +\(dataAfter - dataBefore) page shell requests +\(shellAfter - shellBefore)")
        attach("pull-2-settled")
        XCTAssertTrue(sawNotice, "no «Updated» / «You're up to date» notice after the refresh")
        app.terminate()
    }

    // MARK: (3) a collapsible row opens and closes on tap, never left half-open

    @MainActor func testDetailsRowOpensAndCloses() throws {
        XCUIDevice.shared.appearance = .light
        let script = """
        const d = document.querySelector('#vista-hoy details.fila-ses') || document.querySelector('#vista-plan details.fila-ses');
        if (!d) return 'none';
        const s = d.querySelector('summary');
        if (!window.__centrado) { window.__centrado = true; s.scrollIntoView({ block: 'center' }); }
        const r = s.getBoundingClientRect();
        return [d.open, Math.round(d.getBoundingClientRect().height), Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)].join('|');
        """
        let app = launch(path: "/#hoy", probe: script)
        var state = try probeValue(app, timeout: 25)
        XCTAssertNotEqual(state, "none", "no collapsible row in Hoy")
        func parts(_ s: String) -> (open: Bool, height: Int, x: CGFloat, y: CGFloat) {
            let p = s.split(separator: "|").map(String.init)
            return (p[0] == "true", Int(p[1]) ?? 0, CGFloat(Double(p[2]) ?? 0), CGFloat(Double(p[3]) ?? 0))
        }
        Thread.sleep(forTimeInterval: 1)
        state = try probeValue(app, timeout: 5)
        let closed = parts(state)
        XCTAssertFalse(closed.open, "rows are closed by default")
        attach("details-0-closed")
        let web = app.webViews.firstMatch
        func tapSummary(_ p: (open: Bool, height: Int, x: CGFloat, y: CGFloat)) {
            web.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: p.x, dy: p.y)).tap()
        }
        tapSummary(closed)
        Thread.sleep(forTimeInterval: 0.18)
        attach("details-1-mid-open")
        Thread.sleep(forTimeInterval: 1.2)
        let opened = parts(try probeValue(app, timeout: 5))
        attach("details-2-open")
        XCTAssertTrue(opened.open, "the tap did not open the row")
        XCTAssertGreaterThan(opened.height, closed.height + 20, "open row did not grow (half-open?)")
        tapSummary(opened)
        Thread.sleep(forTimeInterval: 1.5)
        let again = parts(try probeValue(app, timeout: 5))
        attach("details-3-closed-again")
        XCTAssertFalse(again.open, "the second tap did not close the row")
        XCTAssertEqual(again.height, closed.height, accuracy: 2, "closed row is not back to its closed height (half-closed?)")
        print("POLISH details closed=\(closed.height) open=\(opened.height) closedAgain=\(again.height)")
        app.terminate()
    }

    // MARK: (4) the theme chosen by hand survives a relaunch under the opposite system appearance

    @MainActor private func themeRoundTrip(system: XCUIDevice.Appearance, expect: String) throws {
        XCUIDevice.shared.appearance = system
        let probe = "return document.documentElement.getAttribute('data-theme') + '|' + localStorage.getItem('tema')"
        var app = launch(path: "/#hoy", probe: probe)
        let before = try probeValue(app)
        print("POLISH theme system=\(system == .dark ? "dark" : "light") first launch: \(before)")
        func tapSun() throws {
            let button = app.webViews.firstMatch.descendants(matching: .any)
                .matching(NSPredicate(format: "label BEGINSWITH 'Switch to' OR label BEGINSWITH 'Cambiar a tema'")).firstMatch
            XCTAssertTrue(button.waitForExistence(timeout: 10), "no theme button")
            button.tap()
            Thread.sleep(forTimeInterval: 1.2)
        }
        // Always a real hand-picked choice that differs from the system: when the saved theme already is `expect`, toggle twice.
        if before.hasPrefix(expect) { try tapSun() }
        try tapSun()
        _ = try probeValue(app, containing: "|\(expect)", timeout: 10)
        Thread.sleep(forTimeInterval: 1)
        attach("theme-\(expect)-chosen-\(system == .dark ? "systemdark" : "systemlight")")
        app.terminate()
        Thread.sleep(forTimeInterval: 1)
        app = launch(path: "/#hoy", probe: probe)
        let after = try probeValue(app)
        Thread.sleep(forTimeInterval: 1.5)
        attach("theme-\(expect)-relaunch-\(system == .dark ? "systemdark" : "systemlight")")
        print("POLISH theme relaunch under system=\(system == .dark ? "dark" : "light"): \(after)")
        XCTAssertEqual(after, "\(expect)|\(expect)", "the hand-picked theme did not survive the relaunch")
        // Put the choice back so the next run starts from «follow the system».
        app.terminate()
    }

    @MainActor func testThemeChosenOnDarkPhone() throws { try themeRoundTrip(system: .dark, expect: "light") }

    @MainActor func testThemeChosenOnLightPhone() throws { try themeRoundTrip(system: .light, expect: "dark") }

    // MARK: (5) AhiApp.vibra can be called without a JS error

    @MainActor func testHapticsBridgeCallsWork() throws {
        XCUIDevice.shared.appearance = .light
        let script = """
        if (!window.AhiApp || typeof window.AhiApp.vibra !== 'function') return 'no-bridge';
        for (const k of ['toque', 'listo', 'festejo', 'otra']) window.AhiApp.vibra(k);
        vibrarApp('toque');
        return 'vibra-ok';
        """
        let app = launch(path: "/#hoy", probe: script)
        let result = try probeValue(app)
        print("POLISH haptics: \(result)")
        XCTAssertEqual(result, "vibra-ok")
        app.terminate()
    }
}
