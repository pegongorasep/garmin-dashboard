import SwiftUI
import AhiCore

/// Language and theme of every native screen (set by `AhiApp.idioma` / `AhiApp.tema`, saved in UserDefaults).
@MainActor
final class AppSettings: ObservableObject {
    static let shared = AppSettings()

    @Published private(set) var language: String
    @Published private(set) var isLight: Bool

    private init() {
        language = AppLanguage.load()
        isLight = AppTheme.currentIsLight()
    }

    var palette: Palette { Palette.of(isLight: isLight) }
    var colorScheme: ColorScheme { isLight ? .light : .dark }
    var interfaceStyle: UIUserInterfaceStyle { isLight ? .light : .dark }

    func setLanguage(_ code: String?) {
        if let new = AppLanguage.apply(code, current: language) { language = new }
    }

    func setTheme(_ theme: String?) {
        if let new = AppTheme.apply(theme, currentIsLight: isLight) { isLight = new }
    }

    /// Native text in the app language (String Catalog `Localizable.xcstrings`, es/en).
    func tr(_ key: String) -> String { Self.tr(key, language) }

    nonisolated static func tr(_ key: String, _ language: String) -> String {
        guard let path = Bundle.main.path(forResource: language, ofType: "lproj"), let bundle = Bundle(path: path) else {
            return NSLocalizedString(key, comment: "")
        }
        return bundle.localizedString(forKey: key, value: nil, table: nil)
    }
}

extension Color {
    init(_ c: RGB) { self.init(red: c.red, green: c.green, blue: c.blue) }
}

extension UIColor {
    convenience init(_ c: RGB) { self.init(red: c.red, green: c.green, blue: c.blue, alpha: 1) }
}

/// SwiftUI colors of the core `Palette`.
struct UIPalette {
    let background, surface, ink, ink2, accent, onAccent, error: Color
    init(_ p: Palette) {
        background = Color(p.background); surface = Color(p.surface); ink = Color(p.ink); ink2 = Color(p.ink2)
        accent = Color(p.accent); onAccent = Color(p.onAccent); error = Color(p.error)
    }
}

extension AppTheme {
    /// Saved theme, or the phone's current light/dark style when none was saved yet.
    static func currentIsLight() -> Bool {
        loadIsLight(systemIsLight: UIScreen.main.traitCollection.userInterfaceStyle != .dark)
    }
}
