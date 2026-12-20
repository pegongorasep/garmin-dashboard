import Foundation

/// The rules of an outing: GPS fixes and pauses in, distance, times, paces, splits, gait, GPS light and route out.
/// Pure logic, a line by line port of Android `OutingEngine` (the shared fixtures in apps/shared/gps_fixtures prove it).
///
/// All times are milliseconds since the start of the outing. Fixes must arrive in order. The engine does not read
/// any clock: the caller says when a fix was received and what time it is now.
public final class OutingEngine {
    private struct PaceSample { let tMs: Int64; let distanceM: Double }

    private let rules: OutingRules
    private var counted: [Fix] = []
    private var lastCounted: Fix?     // anchor of the next step; nil at the start and after a cut
    private var lastGood: Fix?        // last fix with an acceptable accuracy, counted or not (for the speed)
    private var window: [Fix] = []    // valid fixes of the last moving window (plus one before it)
    private var paceWindow: [PaceSample] = []
    private let splitTracker = SplitTracker()
    private var pauses: [PauseSpan] = []
    private var endedMs: Int64?
    private var gapBefore = Set<Int64>()   // counted fixes whose link from the previous counted fix is a gap (dashed)
    private var gapPending = false         // signal lost or a pause since the last counted fix

    private var lastFix: Fix?              // last fix received, whatever its accuracy (for the GPS light)
    private var lastFixReceivedMs: Int64?
    private var lastCountedReceivedMs: Int64?
    private var liveLastSplit: Split?

    public private(set) var distanceM = 0.0
    /// Time in movement: the time between valid fixes while the person moves (window rule), plus the plausible steps after a signal gap.
    public private(set) var movingMs: Int64 = 0

    public init(rules: OutingRules = OutingRules()) { self.rules = rules }

    public var isPaused: Bool { endedMs == nil && pauses.last.map { $0.endMs == nil } == true }
    public var lastSplit: Split? { liveLastSplit }

    /// The fixes that counted, in order (the route before any drawing smoothing).
    public func countedFixes() -> [Fix] { counted }

    /// Times of the counted fixes reached after a signal gap or a pause: the route is dashed up to each of them.
    public func gapBeforeMs() -> Set<Int64> { gapBefore }

    /// A live fix, `receivedMs` being when it reached the app. Returns true when it counted.
    /// While paused or after the end it only updates the GPS light.
    @discardableResult
    public func add(_ fix: Fix, receivedMs: Int64) -> Bool {
        if endedMs != nil || fix.tMs < 0 { return false }
        lastFix = fix
        lastFixReceivedMs = receivedMs
        if isPaused { return false }
        let splitsBefore = splitTracker.count
        let didCount = accept(fix)
        if didCount {
            lastCountedReceivedMs = receivedMs
            if splitTracker.count > splitsBefore { liveLastSplit = splitTracker.last }
        }
        return didCount
    }

    /// The person paused: no fix counts until `resume`.
    public func pause(_ tMs: Int64) {
        if endedMs != nil || isPaused { return }
        pauses.append(PauseSpan(startMs: tMs, endMs: nil))
    }

    /// The person continues: the first fix after a pause starts a new step (nothing is measured across the pause).
    public func resume(_ tMs: Int64) {
        guard isPaused, let open = pauses.last else { return }
        pauses[pauses.count - 1] = PauseSpan(startMs: open.startMs, endMs: max(tMs, open.startMs))
        cutStep()
    }

    /// The outing is over: an open pause ends here and the clock stops.
    public func finish(_ tMs: Int64) {
        if endedMs != nil { return }
        let end = max(tMs, 0)
        if isPaused, let open = pauses.last {
            pauses[pauses.count - 1] = PauseSpan(startMs: open.startMs, endMs: max(end, open.startMs))
        }
        endedMs = end
    }

    public func snapshot(_ nowMs: Int64) -> OutingSnapshot {
        let recentPace = recentPaceSKm()
        return OutingSnapshot(
            distanceM: distanceM, movingMs: movingMs, elapsedMs: elapsedMs(nowMs),
            splits: splitTracker.all(), lastSplit: liveLastSplit,
            currentPaceSKm: currentPaceSKm(recentPace, nowMs), avgPaceSKm: avgPaceSKm(),
            gait: gaitOf(recentPace, nowMs), gpsStatus: gpsStatusAt(nowMs), trail: buildTrail())
    }

    /// Seconds per km of the whole outing (distance over time in movement), or nil without reliable data.
    public func avgPaceSKm() -> Double? {
        if distanceM < rules.avgMinDistM || movingMs < rules.avgMinMovingMs { return nil }
        return Double(movingMs) / 1000.0 / (distanceM / 1000.0)
    }

    /// The clock: time since the start minus the pauses (an open pause is cut at `nowMs`).
    public func elapsedMs(_ nowMs: Int64) -> Int64 {
        let end = endedMs ?? nowMs
        var total = end
        for pause in pauses {
            let start = max(pause.startMs, 0)
            let stop = min(pause.endMs ?? end, end)
            if stop > start { total -= stop - start }
        }
        return max(total, 0)
    }

    // MARK: Fix rules

    /// The rules for one fix, in order. Returns true when the fix counted as a point of the route.
    private func accept(_ fix: Fix) -> Bool {
        if fix.accuracyM > rules.maxAccuracyM || fix.accuracyM < 0 { return false }
        let good = lastGood
        if let g = good, fix.tMs <= g.tMs { return false }
        if let g = good, fix.tMs - g.tMs > rules.signalGapMs { return acceptAfterGap(g, fix) }
        guard let g = good, let anchor = lastCounted else {
            // First fix of the outing, or the first after a cut: it only starts the route.
            startWindow(fix)
            lastGood = fix
            recordCounted(fix)
            return true
        }
        let anchorSeconds = Double(fix.tMs - anchor.tMs) / 1000.0
        let step = Geo.distanceM(anchor, fix)
        if step / anchorSeconds > rules.maxSpeedMps { return false }   // a jump: ignored, not even part of the window
        lastGood = fix
        window.append(fix)
        while window.count > 2 && window[1].tMs <= fix.tMs - rules.movingWindowMs { window.removeFirst() }
        if !isMoving() { return false }
        let seconds = Double(fix.tMs - g.tMs) / 1000.0
        if Geo.distanceM(g, fix) / seconds <= rules.maxSpeedMps { movingMs += fix.tMs - g.tMs }
        if step < rules.minStepM { return false }
        distanceM += step
        splitTracker.register(distanceM: distanceM, movingMs: movingMs)
        recordCounted(fix)
        return true
    }

    /// The fix becomes the last point of the route; a gap or pause since the previous one marks the link as dashed.
    private func recordCounted(_ fix: Fix) {
        if gapPending && !counted.isEmpty { gapBefore.insert(fix.tMs) }
        gapPending = false
        lastCounted = fix
        counted.append(fix)
        paceWindow.append(PaceSample(tMs: fix.tMs, distanceM: distanceM))
        while paceWindow.count > 1 && paceWindow[0].tMs < fix.tMs - rules.paceWindowMs { paceWindow.removeFirst() }
    }

    /// Rule 5: the signal was lost (no valid fix for more than `signalGapMs`). The step from the last valid fix to this
    /// one counts distance and time together when its speed is believable, else nothing.
    private func acceptAfterGap(_ good: Fix, _ fix: Fix) -> Bool {
        gapPending = true
        let ms = fix.tMs - good.tMs
        let step = Geo.distanceM(good, fix)
        let speed = step / (Double(ms) / 1000.0)
        if speed > rules.maxSpeedMps { return false }
        lastGood = fix
        startWindow(fix)   // the window starts over after a gap
        if speed < rules.minMovingSpeedMps { return false }
        distanceM += step
        movingMs += ms
        splitTracker.register(distanceM: distanceM, movingMs: movingMs)
        recordCounted(fix)
        return true
    }

    /// Rule 3: moving or standing, decided over the last `movingWindowMs`. With less than half a window of data
    /// (the start, after a cut or a gap) the person gets the benefit of the doubt.
    private func isMoving() -> Bool {
        let n = window.count
        let spanMs = window[n - 1].tMs - window[0].tMs
        if n < 3 || spanMs < rules.movingWindowMs / 2 { return true }
        let group = max(1, min(3, n / 3))
        let first = mean(Array(window[0..<group]))
        let last = mean(Array(window[(n - group)..<n]))
        return Geo.distanceM(first.0, first.1, last.0, last.1) >= rules.minMovingSpeedMps * Double(rules.movingWindowMs) / 1000.0
    }

    private func mean(_ fixes: [Fix]) -> (Double, Double) {
        (fixes.reduce(0) { $0 + $1.lat } / Double(fixes.count), fixes.reduce(0) { $0 + $1.lon } / Double(fixes.count))
    }

    private func startWindow(_ fix: Fix) {
        window.removeAll()
        window.append(fix)
    }

    /// The next fix does not measure a step from the previous one.
    fileprivate func cutStep() {
        gapPending = true
        lastCounted = nil
        lastGood = nil
        window.removeAll()
        paceWindow.removeAll()
    }

    // MARK: Paces and gait

    /// Seconds per km of the last 30 s, or nil without enough data. Not limited by the slowest pace.
    private func recentPaceSKm() -> Double? {
        guard paceWindow.count >= 2, let first = paceWindow.first, let last = paceWindow.last else { return nil }
        let seconds = Double(last.tMs - first.tMs) / 1000.0
        let meters = last.distanceM - first.distanceM
        if seconds < Double(rules.paceMinSpanMs) / 1000.0 || meters < rules.paceMinDistM { return nil }
        return seconds / (meters / 1000.0)
    }

    private func isStale(_ nowMs: Int64, _ limitMs: Int64) -> Bool {
        guard let received = lastCountedReceivedMs else { return true }
        return nowMs - received > limitMs
    }

    /// The pace to show now: hidden when paused, without data, without a recent fix or slower than 30:00 per km.
    private func currentPaceSKm(_ recentPace: Double?, _ nowMs: Int64) -> Double? {
        guard !isPaused, let pace = recentPace else { return nil }
        if isStale(nowMs, rules.staleMs) { return nil }
        if pace > rules.slowestPaceSKm { return nil }
        return pace
    }

    private func gaitOf(_ recentPace: Double?, _ nowMs: Int64) -> Gait {
        guard !isPaused, let pace = recentPace else { return .still }
        if isStale(nowMs, rules.staleMs) { return .still }
        return pace < rules.runPaceSKm ? .run : .walk
    }

    private func gpsStatusAt(_ nowMs: Int64) -> GpsStatus {
        guard let fix = lastFix, let received = lastFixReceivedMs else { return .none }
        return Self.gpsStatus(accuracyM: fix.accuracyM, ageMs: nowMs - received, rules: rules)
    }

    // MARK: Route

    /// The counted fixes as runs of moving and gap; neighbor runs share the fix where they meet.
    private func buildTrail() -> [TrailSegment] {
        var segments: [TrailSegment] = []
        if counted.count < 2 { return segments }
        var runKind = linkKind(counted[0], counted[1])
        var runFixes = [counted[0], counted[1]]
        for i in 1..<(counted.count - 1) {
            let kind = linkKind(counted[i], counted[i + 1])
            if kind == runKind {
                runFixes.append(counted[i + 1])
            } else {
                segments.append(TrailSegment(kind: runKind, fixes: runFixes))
                runKind = kind
                runFixes = [counted[i], counted[i + 1]]
            }
        }
        segments.append(TrailSegment(kind: runKind, fixes: runFixes))
        return segments
    }

    private func linkKind(_ a: Fix, _ b: Fix) -> TrailKind {
        gapBefore.contains(b.tMs) || b.tMs <= a.tMs ? .gap : .moving
    }

    // MARK: Statics

    /// GPS light: good = accuracy up to `goodAccuracyM` and a fix in the last `goodFixAgeMs`; weak = up to
    /// `maxAccuracyM` and `weakFixAgeMs`; none otherwise, or with no fix at all (`accuracyM` or `ageMs` nil).
    public static func gpsStatus(accuracyM: Double?, ageMs: Int64?, rules: OutingRules = OutingRules()) -> GpsStatus {
        guard let accuracyM, let ageMs, accuracyM >= 0 else { return .none }
        if accuracyM > rules.maxAccuracyM || ageMs > rules.weakFixAgeMs { return .none }
        if accuracyM <= rules.goodAccuracyM && ageMs <= rules.goodFixAgeMs { return .good }
        return .weak
    }

    /// Rebuilds an outing from its saved fixes and pauses (the app came back, or the summary is shown).
    /// A fix inside a pause is skipped; a pause between two fixes, or after the last one, cuts the step.
    public static func replay(fixes: [Fix], pauses: [PauseSpan], rules: OutingRules = OutingRules()) -> OutingEngine {
        let engine = OutingEngine(rules: rules)
        engine.pauses.append(contentsOf: pauses)
        var previousMs = Int64.min
        for fix in fixes {
            if isInsideAPause(fix.tMs, pauses) {
                previousMs = fix.tMs
                continue
            }
            if hasPauseStartBetween(previousMs, fix.tMs, pauses) { engine.cutStep() }
            _ = engine.accept(fix)
            previousMs = fix.tMs
        }
        // A pause after the last fix (the app came back after dying) cuts the step to the next live fix.
        if hasPauseStartBetween(previousMs, Int64.max, pauses) { engine.cutStep() }
        return engine
    }

    private static func isInsideAPause(_ tMs: Int64, _ pauses: [PauseSpan]) -> Bool {
        pauses.contains { tMs >= $0.startMs && tMs < ($0.endMs ?? Int64.max) }
    }

    private static func hasPauseStartBetween(_ afterMs: Int64, _ upToMs: Int64, _ pauses: [PauseSpan]) -> Bool {
        pauses.contains { $0.startMs >= afterMs && $0.startMs < upToMs }
    }
}
