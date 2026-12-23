import Foundation
import HealthKit
import AhiCore

enum HealthKitSourceError: Error { case noAnchor }

/// HealthKit as an `HkGateway` (port of Android `HealthConnectSource`). Anchored queries are the changes token: they only return
/// what was added or deleted after the anchors, so the first token («now») means no history. Reads never leave the phone except
/// through `SourceSync` (the standard upload).
final class HealthKitSource: HkGateway, SleepGateway, @unchecked Sendable {
    static let pageLimit = 500
    private let store = HKHealthStore()
    private let defaults: DefaultsSyncStore

    init(defaults: DefaultsSyncStore = DefaultsSyncStore()) { self.defaults = defaults }

    // MARK: types

    private static let distanceTypes: [HKQuantityType] = [.distanceWalkingRunning, .distanceCycling, .distanceSwimming].compactMap { HKQuantityType.quantityType(forIdentifier: $0) }
    private static let heartRate = HKQuantityType(.heartRate)
    private static let restingHeartRate = HKQuantityType(.restingHeartRate)
    private static let workout = HKObjectType.workoutType()

    static func sampleTypes(for kinds: Set<HkKind>) -> [HKSampleType] {
        var out: [HKSampleType] = []
        if kinds.contains(.workout) { out.append(workout) }
        if kinds.contains(.distance) { out += distanceTypes }
        if kinds.contains(.heartRate) { out.append(heartRate) }
        if kinds.contains(.resting) { out.append(restingHeartRate) }
        return out
    }

    /// What one checklist row asks the system for (read only).
    static func readTypes(for row: PermissionRow) -> Set<HKObjectType> {
        switch row {
        case .workouts, .heart: return Set(sampleTypes(for: row.kinds))
        case .sleep: return [sleep]
        case .hrv: return [hrv]
        }
    }

    // Sleep and HRV stay out of `HkKind`: they have no anchors and sync apart from the workouts.
    private static let sleep = HKCategoryType(.sleepAnalysis)
    private static let hrv = HKQuantityType(.heartRateVariabilitySDNN)
    static var sleepTypes: Set<HKObjectType> { [sleep, hrv] }

    /// One system sheet for all the rows given.
    func requestAuthorization(_ rows: Set<PermissionRow>) async throws {
        try await store.requestAuthorization(toShare: [], read: rows.reduce(into: []) { $0.formUnion(Self.readTypes(for: $1)) })
    }

    /// The rows the system already asked about (it never says what was answered). A status that cannot be read counts as
    /// asked, so a passing error never drops a kind from the sync.
    func askedRows() async -> Set<PermissionRow> {
        guard available() else { return [] }
        var asked: Set<PermissionRow> = []
        for row in PermissionRow.allCases {
            let status = try? await store.statusForAuthorizationRequest(toShare: [], read: Self.readTypes(for: row))
            if status != .shouldRequest { asked.insert(row) }
        }
        return asked
    }

    /// For people who connected before sleep was read, or who want to decide on it later.
    func requestSleepAuthorization() async throws {
        try await store.requestAuthorization(toShare: [], read: Self.sleepTypes)
    }

    // MARK: SleepGateway

    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep] {
        try await query(Self.sleep, window: (from, to), strict: false).compactMap { $0 as? HKCategorySample }
            .map { RawSleep(value: $0.value, start: $0.startDate, end: $0.endDate, app: $0.sourceRevision.source.bundleIdentifier) }
    }

    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample] {
        try await query(Self.hrv, window: (from, to), strict: false).compactMap { $0 as? HKQuantitySample }
            .map { HrvSample(time: $0.startDate, ms: $0.quantity.doubleValue(for: .secondUnit(with: .milli))) }
    }

    func shouldAskSleep() async -> Bool {
        guard available() else { return false }
        return (try? await store.statusForAuthorizationRequest(toShare: [], read: Self.sleepTypes)) == .shouldRequest
    }

    // MARK: HkGateway

    func available() -> Bool { HKHealthStore.isHealthDataAvailable() }

    func kinds() async -> Set<HkKind> { PermissionChecklist.kinds(asked: await askedRows()) }

    func backgroundDelivery() async -> Bool { defaults.backgroundDelivery }

    func newToken(kinds: Set<HkKind>) async throws -> String {
        var anchors: [String: String] = [:]
        for type in Self.sampleTypes(for: kinds) {
            let now = HKQuery.predicateForSamples(withStart: Date(), end: nil, options: [])
            let r = try await anchored(type, anchor: nil, predicate: now, limit: HKObjectQueryNoLimit)
            guard let a = r.anchor else { throw HealthKitSourceError.noAnchor }
            anchors[type.identifier] = Self.encode(a)
        }
        return Self.encode(anchors)
    }

    func changes(token: String, extras: [String]) async throws -> ChangesPage {
        guard var anchors = Self.decodeToken(token) else { return ChangesPage(changes: [], next: token, hasMore: false) }
        var changes: [HkChange] = []
        var windows: [String: (from: Date, to: Date)] = [:]
        var more = false
        for type in Self.sampleTypes(for: Set(HkKind.allCases)) {
            guard let anchor = anchors[type.identifier].flatMap(Self.decodeAnchor) else { continue }
            let r = try await anchored(type, anchor: anchor, predicate: nil, limit: Self.pageLimit)
            if let a = r.anchor { anchors[type.identifier] = Self.encode(a) }
            if r.added.count + r.deleted.count >= Self.pageLimit { more = true }
            for s in r.added { collect(s, type: type, extras: extras, into: &changes, windows: &windows) }
            if type == Self.workout { changes += r.deleted.map { .deleted($0.uuid.uuidString) } }
        }
        for (origin, w) in windows { changes.append(.seriesUpsert(origin: origin, from: w.from, to: w.to)) }
        return ChangesPage(changes: changes, next: Self.encode(anchors), hasMore: more)
    }

    private func collect(_ s: HKSample, type: HKSampleType, extras: [String], into changes: inout [HkChange], windows: inout [String: (from: Date, to: Date)]) {
        if let w = s as? HKWorkout {
            changes.append(.sessionUpsert(Self.session(w, extras: extras)))
        } else if type == Self.restingHeartRate, let q = s as? HKQuantitySample {
            changes.append(.restingUpsert(HkResting(time: q.endDate, offset: Self.offset(q), bpm: Int64(Self.bpm(q).rounded()))))
        } else {
            // Heart rate or distance changed: coalesce into one window per source (many samples arrive together).
            let origin = s.sourceRevision.source.bundleIdentifier
            let cur = windows[origin]
            windows[origin] = (min(cur?.from ?? s.startDate, s.startDate), max(cur?.to ?? s.endDate, s.endDate))
        }
    }

    func distanceM(_ s: HkSession) async throws -> Double? {
        if let d = s.reportedDistanceM, d > 0 { return d }
        let type = Self.distanceType(for: s.activityType)
        let samples = try await query(type, window: (s.start, s.end), strict: true)
        let meters = samples.compactMap { $0 as? HKQuantitySample }
            .filter { $0.sourceRevision.source.bundleIdentifier == s.origin }
            .reduce(0.0) { $0 + $1.quantity.doubleValue(for: .meter()) }
        return meters > 0 ? meters : nil
    }

    func heartSamples(_ s: HkSession) async throws -> [HrSample] {
        try await query(Self.heartRate, window: (s.start, s.end), strict: true)
            .compactMap { $0 as? HKQuantitySample }
            .filter { $0.sourceRevision.source.bundleIdentifier == s.origin }
            .map { HrSample(time: $0.startDate, bpm: Int64(Self.bpm($0).rounded())) }
    }

    func sessionsOverlapping(origin: String, from: Date, to: Date, extras: [String]) async throws -> [HkSession] {
        try await query(Self.workout, window: (from, to), strict: false).compactMap { $0 as? HKWorkout }
            .filter { $0.sourceRevision.source.bundleIdentifier == origin }.map { Self.session($0, extras: extras) }
    }

    func sessionsModifiedSince(_ since: Date, now: Date, extras: [String]) async throws -> [HkSession] {
        // HealthKit has no modification date: workouts that ended since then.
        try await query(Self.workout, window: (since, now), strict: false).compactMap { $0 as? HKWorkout }.map { Self.session($0, extras: extras) }
    }

    func restingSince(_ since: Date, now: Date) async throws -> [HkResting] {
        try await query(Self.restingHeartRate, window: (since, now), strict: false).compactMap { $0 as? HKQuantitySample }
            .map { HkResting(time: $0.endDate, offset: Self.offset($0), bpm: Int64(Self.bpm($0).rounded())) }
    }

    // MARK: HealthKit objects to plain values

    private static func session(_ w: HKWorkout, extras: [String]) -> HkSession {
        let tz = (w.metadata?[HKMetadataKeyTimeZone] as? String).flatMap { TimeZone(identifier: $0) }
        let type = distanceType(for: w.workoutActivityType)
        let meters = w.statistics(for: type)?.sumQuantity()?.doubleValue(for: .meter())
        return HkSession(id: w.uuid.uuidString, start: w.startDate, end: w.endDate,
                         startOffset: tz?.secondsFromGMT(for: w.startDate), endOffset: tz?.secondsFromGMT(for: w.endDate),
                         activityType: w.workoutActivityType, origin: w.sourceRevision.source.bundleIdentifier, reportedDistanceM: meters,
                         pauseEvents: pauseEvents(w), activeDurationS: w.duration, extras: extraValues(w, names: extras))
    }

    /// The workout metadata the server asked for, by name, as plain values; a name the workout does not have is left out
    /// (`ExtraValue.make` decides what can be sent: bool, number, short text or a quantity in a known unit).
    private static func extraValues(_ w: HKWorkout, names: [String]) -> [String: ExtraValue] {
        var out: [String: ExtraValue] = [:]
        for name in names {
            if let raw = w.metadata?[name], let value = ExtraValue.make(raw) { out[name] = value }
        }
        return out
    }

    /// Only the pause kinds as plain values; `.pause/.resume` are the person's, `.motionPaused/.motionResumed` the watch's own.
    private static func pauseEvents(_ w: HKWorkout) -> [PauseEvent] {
        (w.workoutEvents ?? []).compactMap { e in
            switch e.type {
            case .pause: return PauseEvent(.manualPause, e.dateInterval.start)
            case .resume: return PauseEvent(.manualResume, e.dateInterval.start)
            case .motionPaused: return PauseEvent(.autoPause, e.dateInterval.start)
            case .motionResumed: return PauseEvent(.autoResume, e.dateInterval.start)
            default: return nil
            }
        }
    }

    private static func distanceType(for t: HKWorkoutActivityType) -> HKQuantityType {
        switch t {
        case .cycling: return HKQuantityType(.distanceCycling)
        case .swimming: return HKQuantityType(.distanceSwimming)
        default: return HKQuantityType(.distanceWalkingRunning)
        }
    }

    private static func offset(_ s: HKSample) -> Int? {
        (s.metadata?[HKMetadataKeyTimeZone] as? String).flatMap { TimeZone(identifier: $0) }?.secondsFromGMT(for: s.endDate)
    }

    private static func bpm(_ s: HKQuantitySample) -> Double {
        s.quantity.doubleValue(for: HKUnit.count().unitDivided(by: .minute()))
    }

    // MARK: query wrappers

    private func anchored(_ type: HKSampleType, anchor: HKQueryAnchor?, predicate: NSPredicate?, limit: Int) async throws
        -> (added: [HKSample], deleted: [HKDeletedObject], anchor: HKQueryAnchor?) {
        try await withCheckedThrowingContinuation { c in
            let q = HKAnchoredObjectQuery(type: type, predicate: predicate, anchor: anchor, limit: limit) { _, added, deleted, newAnchor, error in
                if let error { c.resume(throwing: error) } else { c.resume(returning: (added ?? [], deleted ?? [], newAnchor)) }
            }
            store.execute(q)
        }
    }

    private func query(_ type: HKSampleType, window: (Date, Date), strict: Bool) async throws -> [HKSample] {
        let options: HKQueryOptions = strict ? [.strictStartDate, .strictEndDate] : []
        let predicate = HKQuery.predicateForSamples(withStart: window.0, end: window.1, options: options)
        return try await withCheckedThrowingContinuation { c in
            let q = HKSampleQuery(sampleType: type, predicate: predicate, limit: HKObjectQueryNoLimit, sortDescriptors: nil) { _, samples, error in
                if let error { c.resume(throwing: error) } else { c.resume(returning: samples ?? []) }
            }
            store.execute(q)
        }
    }

    // MARK: token coding (a JSON map: sample type identifier -> archived anchor)

    private static func encode(_ a: HKQueryAnchor) -> String {
        ((try? NSKeyedArchiver.archivedData(withRootObject: a, requiringSecureCoding: true)) ?? Data()).base64EncodedString()
    }

    private static func decodeAnchor(_ s: String) -> HKQueryAnchor? {
        Data(base64Encoded: s).flatMap { try? NSKeyedUnarchiver.unarchivedObject(ofClass: HKQueryAnchor.self, from: $0) }
    }

    private static func encode(_ anchors: [String: String]) -> String {
        (try? JSONSerialization.data(withJSONObject: anchors, options: [.sortedKeys])).flatMap { String(data: $0, encoding: .utf8) } ?? "{}"
    }

    private static func decodeToken(_ t: String) -> [String: String]? {
        (try? JSONSerialization.jsonObject(with: Data(t.utf8))) as? [String: String]
    }

    // MARK: background delivery

    private var observers: [HKObserverQuery] = []

    /// Wakes the app when a workout, a resting heart rate or a night of sleep arrives (call at every launch while connected).
    /// `onChange` must call the completion handler when its run ends.
    func startObserving(onChange: @escaping (@escaping () -> Void) -> Void) {
        stopObserving()
        let watched: [(HKSampleType, HKUpdateFrequency)] = [(Self.workout, .immediate), (Self.restingHeartRate, .hourly), (Self.sleep, .hourly)]
        for (type, frequency) in watched {
            let q = HKObserverQuery(sampleType: type, predicate: nil) { _, completion, error in
                if error != nil { completion(); return }
                onChange(completion)
            }
            store.execute(q)
            observers.append(q)
            store.enableBackgroundDelivery(for: type, frequency: frequency) { [defaults] ok, _ in
                if type == Self.workout { defaults.backgroundDelivery = ok }
            }
        }
    }

    func stopObserving() {
        observers.forEach { store.stop($0) }
        observers = []
        for type in [Self.workout as HKSampleType, Self.restingHeartRate, Self.sleep] { store.disableBackgroundDelivery(for: type) { _, _ in } }
        defaults.backgroundDelivery = false
    }
}
