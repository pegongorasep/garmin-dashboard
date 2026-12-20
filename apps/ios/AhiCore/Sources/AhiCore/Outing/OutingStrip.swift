import Foundation

/// The pieces of the "outing in progress" strip over the web and of the Live Activity (port of Android `FranjaSalida`).
public enum OutingStrip {
    /// Fixed strip height in points (the web below it shifts down by exactly this much).
    public static let height: Double = 40

    /// An outing exists and is not finished: running, paused, or left unfinished on disk (recoverable).
    public static func isActive(isFinished: Bool?) -> Bool { isFinished == false }

    /// Elapsed active time as the strip shows it ("31:05", "1:02:03").
    public static func time(activeMs: Int64) -> String { OutingFormat.time(activeMs) }

    /// Distance in km with one decimal and a `.` ("2.3").
    public static func km(distanceM: Double) -> String {
        String(format: "%.1f", locale: Locale(identifier: "en_US_POSIX"), max(distanceM, 0) / 1000.0)
    }

    /// Whether a Live Activity update is worth sending: the distance moved by 10 m or the paused state changed.
    public static func shouldUpdate(lastDistanceM: Double?, distanceM: Double, lastPaused: Bool?, paused: Bool) -> Bool {
        guard let lastDistanceM, let lastPaused else { return true }
        return lastPaused != paused || abs(distanceM - lastDistanceM) >= 10
    }
}
