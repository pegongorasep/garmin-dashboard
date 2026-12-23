import Foundation

/// One pause-related event of a workout as plain values (the app target converts `HKWorkoutEvent` into these).
public struct PauseEvent: Equatable {
    public enum Kind: Equatable {
        /// `.pause`: the person paused the workout.
        case manualPause
        case manualResume
        /// `.motionPaused`: the watch paused on its own.
        case autoPause
        case autoResume
    }
    public var kind: Kind
    public var date: Date
    public init(_ kind: Kind, _ date: Date) { self.kind = kind; self.date = date }
}

/// Seconds paused inside a workout, by kind, plus how many pause events of each kind were seen (diagnostic).
public struct PauseFacts: Equatable {
    public var manualS: Int
    public var autoS: Int
    public var manualEvents: Int
    public var autoEvents: Int
    public var hasEvents: Bool { manualEvents + autoEvents > 0 }
}

/// One entry of the pause list the server stores: `kind` is "manual" or "auto", seconds counted from the workout start.
public struct PauseListEntry: Equatable {
    public var kind: String
    public var from: Int
    public var to: Int
    public init(_ kind: String, _ from: Int, _ to: Int) { self.kind = kind; self.from = from; self.to = to }
}

/// Pure interval arithmetic over the pause events of a workout. Facts only: the server decides what counts.
public enum Pauses {
    public static func facts(_ events: [PauseEvent], start: Date, end: Date) -> PauseFacts {
        let manual = merged(intervals(events, open: .manualPause, close: .manualResume, start: start, end: end))
        let auto = merged(intervals(events, open: .autoPause, close: .autoResume, start: start, end: end))
        let manualSeconds = length(manual)
        // Time inside a manual pause is manual: it is not counted again as automatic.
        let autoSeconds = max(0, length(merged(manual + auto)) - manualSeconds)
        let span = max(0, end.timeIntervalSince(start))
        let manualWhole = min(Int(manualSeconds.rounded()), Int(span.rounded(.down)))
        let autoWhole = min(Int(autoSeconds.rounded()), Int(span.rounded(.down)) - manualWhole)
        return PauseFacts(manualS: manualWhole, autoS: max(0, autoWhole),
                          manualEvents: events.filter { $0.kind == .manualPause }.count,
                          autoEvents: events.filter { $0.kind == .autoPause }.count)
    }

    public static let maxList = 200

    /// The pauses one by one for the server's list: per kind clipped to the workout and merged, time inside a manual pause not
    /// listed again as auto, sorted by start, whole seconds from the start, at most `maxList`. Same intervals as `facts`.
    public static func list(_ events: [PauseEvent], start: Date, end: Date) -> [PauseListEntry] {
        let manual = merged(intervals(events, open: .manualPause, close: .manualResume, start: start, end: end))
        let auto = merged(intervals(events, open: .autoPause, close: .autoResume, start: start, end: end))
        let all = wholeSecondSpans(manual, start: start, end: end).map { PauseListEntry("manual", $0.0, $0.1) }
            + wholeSecondSpans(subtracting(auto, manual), start: start, end: end).map { PauseListEntry("auto", $0.0, $0.1) }
        return Array(all.sorted { ($0.from, $0.to) < ($1.from, $1.to) }.prefix(maxList))
    }

    /// Intervals clipped to the workout, overlapping or touching ones merged, as whole seconds from the start with from < to.
    static func wholeSecondSpans(_ list: [(Date, Date)], start: Date, end: Date) -> [(Int, Int)] {
        let clipped = list.compactMap { a, b -> (Date, Date)? in
            let lo = max(a, start), hi = min(b, end)
            return hi > lo ? (lo, hi) : nil
        }
        var out: [(Int, Int)] = []
        for (a, b) in merged(clipped) {
            let from = Int(a.timeIntervalSince(start).rounded(.down)), to = Int(b.timeIntervalSince(start).rounded(.down))
            if from >= to { continue }
            if let last = out.last, from <= last.1 { out[out.count - 1].1 = max(last.1, to) } else { out.append((from, to)) }
        }
        return out
    }

    /// `list` without the parts covered by `cut` (both already merged and sorted).
    private static func subtracting(_ list: [(Date, Date)], _ cut: [(Date, Date)]) -> [(Date, Date)] {
        var out: [(Date, Date)] = []
        for (a, b) in list {
            var cursor = a
            for c in cut where c.1 > cursor && c.0 < b {
                if c.0 > cursor { out.append((cursor, c.0)) }
                cursor = max(cursor, c.1)
            }
            if cursor < b { out.append((cursor, b)) }
        }
        return out
    }

    /// Intervals from each `open` event to the next `close` event, clipped to the workout; an unclosed one runs to its end.
    private static func intervals(_ events: [PauseEvent], open: PauseEvent.Kind, close: PauseEvent.Kind,
                                  start: Date, end: Date) -> [(Date, Date)] {
        var out: [(Date, Date)] = []
        var openedAt: Date?
        // At the same instant a resume goes before a pause, so back-to-back pauses stay two intervals.
        for e in events.sorted(by: { ($0.date, $0.kind == close ? 0 : 1) < ($1.date, $1.kind == close ? 0 : 1) }) {
            if e.kind == open { if openedAt == nil { openedAt = e.date } }
            else if e.kind == close, let from = openedAt { out.append((from, e.date)); openedAt = nil }
        }
        if let from = openedAt { out.append((from, end)) }
        return out.compactMap { a, b in
            let lo = max(a, start), hi = min(b, end)
            return hi > lo ? (lo, hi) : nil
        }
    }

    private static func merged(_ list: [(Date, Date)]) -> [(Date, Date)] {
        var out: [(Date, Date)] = []
        for i in list.sorted(by: { $0.0 < $1.0 }) {
            if let last = out.last, i.0 <= last.1 { out[out.count - 1].1 = max(last.1, i.1) } else { out.append(i) }
        }
        return out
    }

    private static func length(_ list: [(Date, Date)]) -> Double { list.reduce(0) { $0 + $1.1.timeIntervalSince($1.0) } }
}
