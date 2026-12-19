import Foundation

/// The app language follows the web account's (`AhiApp.idioma`, docs/CONTRATO_APP.md section 2; port of Android `IdiomaApp`).
/// Until the web says something (entry screen) the phone's language rules. Stored in `UserDefaults`.
public enum AppLanguage {
    public static let valid: Set<String> = ["es", "en"]
    static let key = "idioma.codigo"

    /// Pure: the code to apply, or nil when it is invalid or already the current one (no-op).
    public static func decide(_ code: String?, current: String?) -> String? {
        guard let c = code?.trimmingCharacters(in: .whitespaces).lowercased(), valid.contains(c) else { return nil }
        let a = current?.trimmingCharacters(in: .whitespaces).lowercased()
            .split(whereSeparator: { $0 == "-" || $0 == "_" }).first.map(String.init)
        return c == a ? nil : c
    }

    /// The phone's language when it is one we have (first preferred language), otherwise Spanish.
    public static func phoneDefault(preferred: [String] = Locale.preferredLanguages) -> String {
        let first = preferred.first?.lowercased().split(whereSeparator: { $0 == "-" || $0 == "_" }).first.map(String.init)
        return first.flatMap { valid.contains($0) ? $0 : nil } ?? "es"
    }

    /// Saved code, or the phone's language when nothing was saved.
    public static func load(_ defaults: UserDefaults = .standard, preferred: [String] = Locale.preferredLanguages) -> String {
        if let saved = defaults.string(forKey: key), valid.contains(saved) { return saved }
        return phoneDefault(preferred: preferred)
    }

    /// Saves `code` if it differs from `current`; returns the new code or nil when nothing changed.
    @discardableResult
    public static func apply(_ code: String?, current: String, _ defaults: UserDefaults = .standard) -> String? {
        guard let new = decide(code, current: current) else { return nil }
        defaults.set(new, forKey: key)
        return new
    }
}
