import Foundation

/// Pull-to-refresh decisions, free of UIKit so they can be unit tested.
public enum PullRefresh {
    /// What a pull reloads: the page being shown, or the last URL we tried when it failed (no current URL); the base as a last resort.
    public static func reloadTarget(current: URL?, last: URL?, base: String) -> URL? {
        if let current, current.absoluteString != "about:blank" { return current }
        return last ?? URL(string: base)
    }
}
