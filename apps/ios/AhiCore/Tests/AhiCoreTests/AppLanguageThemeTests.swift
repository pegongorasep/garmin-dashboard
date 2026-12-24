import XCTest
@testable import AhiCore

final class AppLanguageThemeTests: XCTestCase {
    private func defaults() -> UserDefaults {
        let d = UserDefaults(suiteName: UUID().uuidString)!
        return d
    }

    func testValidDifferentCodeApplies() {
        XCTAssertEqual(AppLanguage.decide("es", current: "en"), "es")
        XCTAssertEqual(AppLanguage.decide(" EN ", current: nil), "en")
    }
    func testSameAsCurrentDoesNothing() {
        XCTAssertNil(AppLanguage.decide("es", current: "es"))
        XCTAssertNil(AppLanguage.decide("en", current: "en-US"))
    }
    func testInvalidLanguageIgnored() {
        XCTAssertNil(AppLanguage.decide(nil, current: "en"))
        XCTAssertNil(AppLanguage.decide("", current: "en"))
        XCTAssertNil(AppLanguage.decide("fr", current: "en"))
        XCTAssertNil(AppLanguage.decide("es-MX", current: "en"))
    }
    func testDefaultIsPhoneLanguageThenSaved() {
        let d = defaults()
        XCTAssertEqual(AppLanguage.load(d, preferred: ["en-US"]), "en")
        XCTAssertEqual(AppLanguage.load(d, preferred: ["fr-FR"]), "es")
        XCTAssertEqual(AppLanguage.apply("en", current: "es", d), "en")
        XCTAssertEqual(AppLanguage.load(d, preferred: ["es-MX"]), "en")
        XCTAssertNil(AppLanguage.apply("en", current: "en", d))
    }

    func testValidDifferentThemeApplies() {
        XCTAssertEqual(AppTheme.decide("light", currentIsLight: false), "light")
        XCTAssertEqual(AppTheme.decide(" DARK ", currentIsLight: true), "dark")
    }
    func testSameThemeDoesNothing() {
        XCTAssertNil(AppTheme.decide("dark", currentIsLight: false))
        XCTAssertNil(AppTheme.decide("light", currentIsLight: true))
    }
    func testInvalidThemeIgnored() {
        for bad in [nil, "", "claro", "auto"] { XCTAssertNil(AppTheme.decide(bad, currentIsLight: true)) }
    }
    func testThemeDefaultsDarkAndPersists() {
        let d = defaults()
        XCTAssertFalse(AppTheme.loadIsLight(d))
        XCTAssertEqual(AppTheme.apply("light", currentIsLight: false, d), true)
        XCTAssertTrue(AppTheme.loadIsLight(d))
        XCTAssertNil(AppTheme.apply("light", currentIsLight: true, d))
    }
    func testNothingSavedFollowsSystemAndSavedWins() {
        let d = defaults()
        XCTAssertTrue(AppTheme.loadIsLight(d, systemIsLight: true))
        XCTAssertFalse(AppTheme.loadIsLight(d, systemIsLight: false))
        _ = AppTheme.apply("dark", currentIsLight: true, d)
        XCTAssertFalse(AppTheme.loadIsLight(d, systemIsLight: true))
        _ = AppTheme.apply("light", currentIsLight: false, d)
        XCTAssertTrue(AppTheme.loadIsLight(d, systemIsLight: false))
    }
    func testPaletteMatchesTokens() {
        XCTAssertEqual(Palette.of(isLight: false).background.hex, 0x111A24)
        XCTAssertEqual(Palette.of(isLight: true).accent.hex, 0x177E75)
        XCTAssertEqual(Palette.dark.ink.red, Double(0xE9) / 255, accuracy: 1e-9)
    }
}
