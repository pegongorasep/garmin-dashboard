import Foundation

/// The app theme follows the web's ("light" | "dark", `AhiApp.tema`; port of Android `TemaApp`). Default dark.
public enum AppTheme {
    static let key = "tema.modo"

    /// Pure: the theme to apply ("light" or "dark"), or nil when invalid or already the current one.
    public static func decide(_ theme: String?, currentIsLight: Bool) -> String? {
        let t = theme?.trimmingCharacters(in: .whitespaces).lowercased()
        guard t == "light" || t == "dark" else { return nil }
        return (t == "light") == currentIsLight ? nil : t
    }

    /// The saved theme wins; with nothing saved (or garbage) the phone's current style decides.
    public static func loadIsLight(_ defaults: UserDefaults = .standard, systemIsLight: Bool = false) -> Bool {
        switch defaults.string(forKey: key) {
        case "light": return true
        case "dark": return false
        default: return systemIsLight
        }
    }

    /// Saves the theme if it differs from the current one; returns the new `isLight` or nil when nothing changed.
    @discardableResult
    public static func apply(_ theme: String?, currentIsLight: Bool, _ defaults: UserDefaults = .standard) -> Bool? {
        guard let new = decide(theme, currentIsLight: currentIsLight) else { return nil }
        defaults.set(new, forKey: key)
        return new == "light"
    }
}

/// An sRGB color as 0xRRGGBB (no UI framework in the core).
public struct RGB: Equatable {
    public let hex: UInt32
    public init(_ hex: UInt32) { self.hex = hex }
    public var red: Double { Double((hex >> 16) & 0xFF) / 255 }
    public var green: Double { Double((hex >> 8) & 0xFF) / 255 }
    public var blue: Double { Double(hex & 0xFF) / 255 }
}

/// The one palette of every native screen; values are diseno/tokens.json (dark / light), same as Android `Paleta`.
public struct Palette: Equatable {
    public let background: RGB      // page
    public let surface: RGB
    public let ink: RGB
    public let ink2: RGB
    public let accent: RGB
    public let onAccent: RGB
    public let error: RGB          // bad-texto
    public let trailOutline: RGB   // contrasts with the map

    public static let dark = Palette(background: RGB(0x111A24), surface: RGB(0x1A2532), ink: RGB(0xE9EEF4), ink2: RGB(0xC0CBD8),
                                     accent: RGB(0x52CFC2), onAccent: RGB(0x111A24), error: RGB(0xFF8A80), trailOutline: RGB(0x0B1219))
    public static let light = Palette(background: RGB(0xEEF3F7), surface: RGB(0xFFFFFF), ink: RGB(0x1D2A3A), ink2: RGB(0x44546A),
                                      accent: RGB(0x177E75), onAccent: RGB(0xFFFFFF), error: RGB(0xB42318), trailOutline: RGB(0xFFFFFF))

    public static func of(isLight: Bool) -> Palette { isLight ? light : dark }
}
