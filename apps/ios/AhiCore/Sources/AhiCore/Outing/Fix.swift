import Foundation

/// The accuracy given to a fix when the phone gave none; it is worse than any limit, so the fix is ignored.
public let noAccuracyM: Double = 999.0

/// One GPS fix (port of Android `Fix`). `tMs` is milliseconds since the start of the outing. `accuracyM` is the
/// horizontal accuracy in meters, or `noAccuracyM` when the phone gave none. `altM` is the altitude in meters, when known.
public struct Fix: Equatable {
    public let tMs: Int64
    public let lat: Double
    public let lon: Double
    public let accuracyM: Double
    public let altM: Double?

    public init(tMs: Int64, lat: Double, lon: Double, accuracyM: Double, altM: Double? = nil) {
        self.tMs = tMs; self.lat = lat; self.lon = lon; self.accuracyM = accuracyM; self.altM = altM
    }

    /// The one place where a `CLLocation` becomes a fix (`FixSource` on Android). `timeMs` is the wall-clock time of
    /// the fix and `startMs` the start of the outing. A negative horizontal accuracy means "no accuracy" in CoreLocation.
    public static func make(timeMs: Int64, lat: Double, lon: Double, horizontalAccuracy: Double,
                            verticalAccuracy: Double, altitude: Double, startMs: Int64) -> Fix {
        Fix(tMs: timeMs - startMs, lat: lat, lon: lon,
            accuracyM: horizontalAccuracy >= 0 ? horizontalAccuracy : noAccuracyM,
            altM: verticalAccuracy >= 0 ? altitude : nil)
    }
}

/// A pause, in milliseconds since the start of the outing. `endMs` is nil while the pause is still open.
public struct PauseSpan: Equatable {
    public let startMs: Int64
    public let endMs: Int64?
    public init(startMs: Int64, endMs: Int64?) { self.startMs = startMs; self.endMs = endMs }
}

/// Distances on the Earth.
public enum Geo {
    private static let degreesToRadians = 0.017453292519943295

    /// Great-circle distance in meters (haversine).
    public static func distanceM(_ lat1: Double, _ lon1: Double, _ lat2: Double, _ lon2: Double) -> Double {
        let phi1 = lat1 * degreesToRadians
        let phi2 = lat2 * degreesToRadians
        let deltaPhi = (lat2 - lat1) * degreesToRadians
        let deltaLambda = (lon2 - lon1) * degreesToRadians
        let h = sin(deltaPhi / 2) * sin(deltaPhi / 2) + cos(phi1) * cos(phi2) * sin(deltaLambda / 2) * sin(deltaLambda / 2)
        return 2 * OutingRules.earthRadiusM * atan2(h.squareRoot(), (1 - h).squareRoot())
    }

    public static func distanceM(_ a: Fix, _ b: Fix) -> Double { distanceM(a.lat, a.lon, b.lat, b.lon) }
}

/// A kilometer (or other split) done: its number (1, 2, ...) and how long it took, in time in movement.
public struct Split: Equatable {
    public let number: Int
    public let ms: Int64
    public init(number: Int, ms: Int64) { self.number = number; self.ms = ms }
}

/// What the person is doing.
public enum Gait: String, Equatable { case still, walk, run }

/// GPS light next to the clock.
public enum GpsStatus: String, Equatable { case good, weak, none }

public enum TrailKind: String, Equatable { case moving, gap }

/// A run of the drawn route. `moving`: consecutive counted fixes. `gap`: counted fixes that are far apart in time
/// (no signal, a pause or a long stop). Neighbor runs share the fix where they meet.
public struct TrailSegment: Equatable {
    public let kind: TrailKind
    public let fixes: [Fix]
}

/// Everything the screen shows about the outing at one moment. A nil pace means "no pace to show".
public struct OutingSnapshot: Equatable {
    public let distanceM: Double
    /// Time in movement: the sum of the steps that added distance.
    public let movingMs: Int64
    /// The running clock: elapsed time without pauses.
    public let elapsedMs: Int64
    public let splits: [Split]
    /// The split completed by the last live fix (not the ones of an outing that was replayed).
    public let lastSplit: Split?
    public let currentPaceSKm: Double?
    public let avgPaceSKm: Double?
    public let gait: Gait
    public let gpsStatus: GpsStatus
    public let trail: [TrailSegment]
}

/// Finds each split done. It is fed with (distance, time in movement) after every counted fix and places the
/// crossing by linear interpolation between the previous fix and the current one.
public final class SplitTracker {
    private var splits: [Split] = []
    private var lastSplitAtMs = 0.0
    private var previousDistanceM = 0.0
    private var previousMovingMs = 0.0

    public init() {}

    public func all() -> [Split] { splits }
    public var count: Int { splits.count }
    public var last: Split? { splits.last }

    /// Returns the last split done with this fix, or nil when none was done.
    @discardableResult
    public func register(distanceM: Double, movingMs: Int64) -> Split? {
        var latest: Split?
        var number = splits.count + 1
        while distanceM >= Double(number) * OutingRules.splitM && distanceM > previousDistanceM {
            let fraction = (Double(number) * OutingRules.splitM - previousDistanceM) / (distanceM - previousDistanceM)
            let crossingMs = previousMovingMs + fraction * (Double(movingMs) - previousMovingMs)
            var duration = Int64(crossingMs - lastSplitAtMs)   // truncates toward zero, like Kotlin's toLong()
            if duration < 0 { duration = 0 }
            let split = Split(number: number, ms: duration)
            latest = split
            splits.append(split)
            lastSplitAtMs = crossingMs
            number += 1
        }
        previousDistanceM = distanceM
        previousMovingMs = Double(movingMs)
        return latest
    }
}
