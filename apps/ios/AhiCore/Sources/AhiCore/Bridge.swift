import Foundation

/// A call from the web through `window.AhiApp` (port of Android `PuenteJs`; contract: docs/CONTRATO_APP.md).
public enum BridgeCall: Equatable {
    case outing                        // AhiApp.salir()
    case sessionClosed                 // AhiApp.sesionCerrada()
    case language(String?)             // AhiApp.idioma(code)
    case theme(String?)                // AhiApp.tema("light"|"dark")
    case share(text: String?, url: String?)   // AhiApp.compartir(texto, url)
    case connectWatch                  // AhiApp.conectarReloj()
    case haptic(HapticKind)            // AhiApp.vibra("toque"|"listo"|"festejo"); other kinds are ignored

    /// The function names, as the web calls them. Adding one means writing it in the contract and in Android too.
    public static let functionNames = ["salir", "sesionCerrada", "idioma", "tema", "compartir", "conectarReloj", "vibra"]

    /// Parses the message the user script posts: `{fn: String, args: [Any]}`. Unknown functions are ignored (nil).
    public static func parse(_ body: Any) -> BridgeCall? {
        guard let dict = body as? [String: Any], let name = dict["fn"] as? String else { return nil }
        let args = dict["args"] as? [Any] ?? []
        func str(_ i: Int) -> String? { i < args.count ? args[i] as? String : nil }
        switch name {
        case "salir": return .outing
        case "sesionCerrada": return .sessionClosed
        case "idioma": return .language(str(0))
        case "tema": return .theme(str(0))
        case "compartir": return .share(text: str(0), url: str(1))
        case "conectarReloj": return .connectWatch
        case "vibra": return HapticKind(name: str(0)).map { .haptic($0) }
        default: return nil
        }
    }

    /// Text for the share sheet: non-blank text and url joined by a newline; nil if both are blank.
    public static func shareContent(text: String?, url: String?) -> String? {
        let parts = [text, url].compactMap { s -> String? in
            guard let s, !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
            return s
        }
        return parts.isEmpty ? nil : parts.joined(separator: "\n")
    }

    /// JS injected at document start in the main frame: defines `window.AhiApp` only on the base origin
    /// (the native side checks the origin again on every message).
    public static func userScript(base: String) -> String {
        let origin = (URLComponents(string: base)).map { c -> String in
            (c.scheme ?? "https") + "://" + (c.host ?? "") + (c.port.map { ":\($0)" } ?? "")
        } ?? base
        let funcs = functionNames.map { name in
            "\(name): function () { post('\(name)', Array.prototype.slice.call(arguments)); }"
        }.joined(separator: ",\n    ")
        return """
        (function () {
          if (location.origin !== '\(origin)') return;
          function post(fn, args) {
            window.webkit.messageHandlers.AhiApp.postMessage({ fn: fn, args: args });
          }
          window.AhiApp = {
            \(funcs)
          };
        })();
        """
    }
}
