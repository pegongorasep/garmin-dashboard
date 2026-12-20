import Foundation

/// Universal Links: which shared links open inside the app, and how they map onto the app's base URL.
/// Keep the allowlist in sync with `web/enlaces.py` (the apple-app-site-association file) and Android `EnlacesApp`.
public enum AppLinks {
    public static let host = "ahilallevas.com"
    /// Path prefixes (everything below them is allowed); only person-to-person share links.
    public static let pathPrefixes = ["/grupos/unirse/"]

    /// The URL to load in the web view for an incoming link, or nil if it is not one of ours.
    /// Debug builds point `base` at a local server: only path and query are kept, the origin is swapped.
    public static func destination(_ link: URL, base: String) -> String? {
        guard let c = URLComponents(url: link, resolvingAgainstBaseURL: false),
              c.scheme?.lowercased() == "https", c.host?.lowercased() == host, c.user == nil, c.password == nil,
              c.port == nil || c.port == 443 else { return nil }
        let path = c.path
        guard !path.contains(".."), !path.contains("\\"),
              pathPrefixes.contains(where: { path.hasPrefix($0) && path.count > $0.count }) else { return nil }
        var b = base
        while b.hasSuffix("/") { b.removeLast() }
        let query = c.percentEncodedQuery.map { "?" + $0 } ?? ""
        let out = b + c.percentEncodedPath + query
        return URL(string: out) != nil ? out : nil
    }
}
