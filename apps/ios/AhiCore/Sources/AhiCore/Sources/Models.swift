import Foundation
import HealthKit

/// The HealthKit data kinds the sync cares about (port of Android `Kind`; one anchor per kind covers the granted ones).
public enum HkKind: String, CaseIterable {
    case workout = "WORKOUT"
    case distance = "DISTANCE"
    case heartRate = "HEART_RATE"
    case resting = "RESTING"
}

/// A workout as HealthKit stores it, with no HealthKit objects (port of Android `HcSession`).
public struct HkSession: Equatable {
    /// The `HKWorkout` UUID.
    public var id: String
    public var start: Date
    public var end: Date
    /// UTC offset in seconds at the workout, from its time zone metadata; nil = use the phone's zone.
    public var startOffset: Int?
    public var endOffset: Int?
    public var activityType: HKWorkoutActivityType
    /// Bundle identifier of the app or device that saved it (HealthKit source).
    public var origin: String
    /// Distance in meters when HealthKit already summed it for the workout (nil = read the distance samples).
    public var reportedDistanceM: Double?
    /// Pause and auto-pause events of the workout (plain values; empty when the source writes none).
    public var pauseEvents: [PauseEvent]
    /// `HKWorkout.duration` in seconds (the time the watch itself counts); nil when unknown.
    public var activeDurationS: Double?
    /// The metadata values the server asked for (`fuentes.extras`), only the names it asked for and the workout has.
    public var extras: [String: ExtraValue]

    public init(id: String, start: Date, end: Date, startOffset: Int?, endOffset: Int?, activityType: HKWorkoutActivityType,
                origin: String, reportedDistanceM: Double? = nil, pauseEvents: [PauseEvent] = [], activeDurationS: Double? = nil, extras: [String: ExtraValue] = [:]) {
        self.id = id; self.start = start; self.end = end; self.startOffset = startOffset; self.endOffset = endOffset
        self.activityType = activityType; self.origin = origin; self.reportedDistanceM = reportedDistanceM
        self.pauseEvents = pauseEvents; self.activeDurationS = activeDurationS; self.extras = extras
    }
}

public struct HrSample: Equatable {
    public var time: Date
    public var bpm: Int64
    public init(time: Date, bpm: Int64) { self.time = time; self.bpm = bpm }
}

public struct HkResting: Equatable {
    public var time: Date
    public var offset: Int?
    public var bpm: Int64
    public init(time: Date, offset: Int?, bpm: Int64) { self.time = time; self.offset = offset; self.bpm = bpm }
}

/// One entry of a changes page.
public enum HkChange: Equatable {
    case sessionUpsert(HkSession)
    /// Heart rate or distance changed in this window: the session it falls in must be sent again.
    case seriesUpsert(origin: String, from: Date, to: Date)
    case restingUpsert(HkResting)
    case deleted(String)
}

public struct ChangesPage: Equatable {
    public var changes: [HkChange]
    public var next: String
    public var hasMore: Bool
    public var expired: Bool
    public init(changes: [HkChange], next: String, hasMore: Bool, expired: Bool = false) {
        self.changes = changes; self.next = next; self.hasMore = hasMore; self.expired = expired
    }
}

/// What HealthKit gives us; the real one is `HealthKitSource` (app target), tests use a fake.
public protocol HkGateway: AnyObject {
    func available() -> Bool
    /// The kinds the person was asked to share. HealthKit never tells an app which read permissions were denied, so
    /// this is "all of them once connected"; a denied kind just returns no data.
    func kinds() async -> Set<HkKind>
    /// True when background delivery of workouts is on (diagnostic only).
    func backgroundDelivery() async -> Bool
    /// A token meaning «now»: the anchors of every kind as they are at this moment.
    func newToken(kinds: Set<HkKind>) async throws -> String
    /// `extras`: names of workout metadata to carry in each session (`fuentes.extras`); empty by default.
    func changes(token: String, extras: [String]) async throws -> ChangesPage
    /// Distance of the workout from its own source only; nil if there is none.
    func distanceM(_ s: HkSession) async throws -> Double?
    /// Heart rate samples inside the workout from its own source only, any order.
    func heartSamples(_ s: HkSession) async throws -> [HrSample]
    func sessionsOverlapping(origin: String, from: Date, to: Date, extras: [String]) async throws -> [HkSession]
    func sessionsModifiedSince(_ since: Date, now: Date, extras: [String]) async throws -> [HkSession]
    func restingSince(_ since: Date, now: Date) async throws -> [HkResting]
}
