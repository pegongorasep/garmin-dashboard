import Foundation

/// The one rule for a server «send a diagnostic now» order (`fuentes.diagnostico.id`): same shape as `RescanRule`, shared by the
/// upload answer and the version check (port of Android `DiagnosticRule`).
public enum DiagnosticRule {
    /// True = this id is higher than the one obeyed, the phone is connected and a diagnostic is due. The id is only stored by the
    /// sync, once the diagnostic went out. A first connection (`connecting`, or no token yet) only remembers the id: there is
    /// nothing to report on.
    public static func observe(_ store: SyncStore, _ id: Int, connecting: Bool) -> Bool {
        let seen = store.diagnosticId
        if connecting || store.token == nil {
            if seen == nil || id > seen! { store.diagnosticId = id }
            return false
        }
        return seen == nil || id > seen!
    }
}
