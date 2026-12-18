import Foundation

public enum Screen: Equatable { case entry, web }

/// Pure startup and session-cookie logic (port of Android `Inicio`).
public enum Startup {
    /// With a saved session go straight to the web; otherwise to the entry screen.
    public static func initialScreen(savedSession: String?) -> Screen {
        (savedSession ?? "").isEmpty ? .entry : .web
    }

    private static func secure(_ base: String) -> String { base.hasPrefix("https://") ? "; Secure" : "" }

    /// Same attributes as `web/deps.poner_sesion` (Secure except on debug http).
    public static func sessionCookie(_ value: String, base: String, sessionDays: Int = 60) -> String {
        "sesion=\(value); Path=/; Max-Age=\(sessionDays * 86400); HttpOnly; SameSite=Lax\(secure(base))"
    }

    /// Marks the app for the server (`web/app_nativa.es_app`).
    public static func appCookie(version: String, base: String) -> String {
        "ahi_app=ios/\(version); Path=/; Max-Age=\(365 * 86400); HttpOnly; SameSite=Lax\(secure(base))"
    }

    public static func isValidEmail(_ email: String) -> Bool {
        email.trimmingCharacters(in: .whitespacesAndNewlines)
            .range(of: #"^[^@\s]+@[^@\s]+\.[^@\s]+$"#, options: .regularExpression) != nil
    }

    /// Digits only, at most 6.
    public static func codeOnly(_ text: String) -> String {
        String(text.filter { $0.isASCII && $0.isNumber }.prefix(6))
    }

    /// True if `url` is the web's entry page (the session expired).
    public static func isEntry(_ url: String?, base: String) -> Bool {
        guard let url, AppURLs.isInternal(url, base: base),
              let path = URLComponents(string: url)?.path else { return false }
        return path == "/entrar" || path.hasPrefix("/entrar/")
    }
}
