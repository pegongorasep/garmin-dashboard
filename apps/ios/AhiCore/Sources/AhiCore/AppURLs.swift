import Foundation

/// Pure URL and User-Agent logic (port of Android `Urls`).
public enum AppURLs {
    private static func origin(_ url: String) -> String? {
        guard let c = URLComponents(string: url), let scheme = c.scheme?.lowercased(),
              let host = c.host?.lowercased(), !host.isEmpty else { return nil }
        return scheme + "://" + (c.port.map { "\(host):\($0)" } ?? host)
    }

    /// True if `url` is the same site as `base` (same scheme, host and port): it opens inside the app.
    public static func isInternal(_ url: String, base: String) -> Bool {
        guard let a = origin(url), let b = origin(base) else { return false }
        return a == b
    }

    /// True if the page may use the `AhiApp` JS bridge: only the base site.
    public static func canUseBridge(_ url: String?, base: String) -> Bool {
        guard let url else { return false }
        return isInternal(url, base: base)
    }

    /// The web view's User-Agent plus the app mark.
    public static func userAgent(webView: String, version: String) -> String {
        "\(webView) AhiLaLlevasApp/\(version) (ios)"
    }

    /// Value for `WKWebViewConfiguration.applicationNameForUserAgent` (WebKit appends it to its own UA).
    public static func applicationName(version: String) -> String {
        "AhiLaLlevasApp/\(version) (ios)"
    }
}
