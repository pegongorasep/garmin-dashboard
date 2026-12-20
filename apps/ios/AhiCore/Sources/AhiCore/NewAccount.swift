import Foundation

/// Where the «¿Es tu primera vez?» web view ended (port of Android `Inicio.listo`): the site's handoff page
/// `/app/listo?c=<liga>[&next=/cuenta/formas]`. The `liga` is one-use and is traded for the session (`AppAPI.handoff`).
public struct NewAccountHandoff: Equatable {
    public let liga: String
    public let next: String?

    /// nil unless `url` is the handoff page of our own site. `next` only from a one-item allow-list.
    public static func parse(_ url: String?, base: String) -> NewAccountHandoff? {
        guard let url, AppURLs.isInternal(url, base: base), let c = URLComponents(string: url), c.path == "/app/listo" else { return nil }
        let items = c.queryItems ?? []
        guard let liga = items.first(where: { $0.name == "c" })?.value, !liga.isEmpty,
              liga.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }) else { return nil }
        let next = items.first(where: { $0.name == "next" })?.value
        return NewAccountHandoff(liga: liga, next: next == "/cuenta/formas" ? next : nil)
    }

    /// Absolute URL of the question page for a path the server sent (only `/cuenta/nueva/...`).
    public static func questionURL(path: String, base: String) -> URL? {
        guard path.hasPrefix("/cuenta/nueva/") else { return nil }
        return URL(string: (base.hasSuffix("/") ? String(base.dropLast()) : base) + path)
    }
}
