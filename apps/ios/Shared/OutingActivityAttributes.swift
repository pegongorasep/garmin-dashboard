import ActivityKit
import Foundation

/// The Live Activity of an outing in progress (lock screen and Dynamic Island). Shared by the app (starts and updates it
/// locally, no server) and the widget extension (draws it).
struct OutingActivityAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        /// Running: the clock reads `Date.now - timerStart` and ticks by itself. Paused: `pausedActiveS` is shown still.
        var timerStart: Date
        var pausedActiveS: Int?
        var distanceKm: String
        var isPaused: Bool { pausedActiveS != nil }
    }
}
