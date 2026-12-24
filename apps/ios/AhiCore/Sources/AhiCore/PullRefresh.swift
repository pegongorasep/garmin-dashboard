import Foundation

/// Pull-to-refresh decisions, free of UIKit so they can be unit tested.
public enum PullRefresh {
    /// What a pull reloads: the page being shown, or the last URL we tried when it failed (no current URL); the base as a last resort.
    public static func reloadTarget(current: URL?, last: URL?, base: String) -> URL? {
        if let current, current.absoluteString != "about:blank" { return current }
        return last ?? URL(string: base)
    }

    /// How long the web has to answer `AhiDatos.actualizar()` before the page is reloaded the old way.
    public static let timeout: TimeInterval = 8

    /// Body of an async JS function (`callAsyncJavaScript`): refreshes the web's data in place.
    /// Returns "ok" (refreshed), "falso" (the web could not) or "falta" (no such function: server-rendered or old page).
    public static let script = """
    if (!window.AhiDatos || typeof window.AhiDatos.actualizar !== 'function') return 'falta';
    try { return (await window.AhiDatos.actualizar({ aviso: true })) === true ? 'ok' : 'falso'; } catch (e) { return 'falso'; }
    """

    /// Only an "ok" answer ends the spinner without reloading; anything else (missing function, false, error, no answer) reloads.
    public static func needsReload(after result: Any?) -> Bool { (result as? String) != "ok" }
}

/// `AhiApp.vibra(kind)`: the haptic pulses of each kind, free of UIKit so the mapping can be unit tested.
public enum HapticKind: Equatable {
    case tap, ready, celebration

    public enum Pulse: Equatable { case lightImpact, mediumImpact, success }

    /// nil for anything that is not "toque" | "listo" | "festejo" (ignored).
    public init?(name: String?) {
        switch name {
        case "toque": self = .tap
        case "listo": self = .ready
        case "festejo": self = .celebration
        default: return nil
        }
    }

    /// Pulses and the delay (seconds) after the call at which each plays.
    public var pulses: [(pulse: Pulse, delay: TimeInterval)] {
        switch self {
        case .tap: return [(.lightImpact, 0)]
        case .ready: return [(.success, 0)]
        case .celebration: return [(.success, 0), (.mediumImpact, 0.12), (.success, 0.24)]
        }
    }
}
