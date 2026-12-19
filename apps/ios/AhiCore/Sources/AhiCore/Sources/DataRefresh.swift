import Foundation

/// Tells the open page to quietly re-fetch its data after a native sync changed something on the server (port of Android `DataRefresh`).
/// The web screen sets `listener` while it is showing (it runs `window.AhiDatos.refrescar()` in the web view); with no page open nothing happens.
public final class DataRefresh {
    public static let shared = DataRefresh()
    private let lock = NSLock()
    private var handler: (() -> Void)?

    public init() {}

    public var listener: (() -> Void)? {
        get { lock.lock(); defer { lock.unlock() }; return handler }
        set { lock.lock(); handler = newValue; lock.unlock() }
    }

    /// Only a run that uploaded or deleted something (or new resting heart rate) changes what the page shows.
    public static func changedData(_ result: RunResult) -> Bool {
        if case .done(let sent, let deleted, let resting) = result { return sent > 0 || deleted > 0 || resting > 0 }
        return false
    }

    public func afterRun(_ result: RunResult) {
        if Self.changedData(result) { listener?() }
    }
}
