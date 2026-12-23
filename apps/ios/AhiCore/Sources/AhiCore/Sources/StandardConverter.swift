import Foundation

public struct HrPoint: Equatable {
    public var seconds: Int
    public var bpm: Int
    public init(_ seconds: Int, _ bpm: Int) { self.seconds = seconds; self.bpm = bpm }
}

public struct RestingDay: Equatable {
    public var date: String
    public var bpm: Int
    public func json() -> [String: Any] { ["fecha": date, "bpm": bpm] }
}

/// One activity in the standard upload format (web/sources/standard.py).
public struct StdActivity: Equatable {
    public var id: String
    public var start: String
    public var end: String
    public var zone: String
    public var type: String
    public var distanceM: Int?
    public var durationS: Int
    public var app: String
    public var hrAvg: Int?
    public var hrMax: Int?
    /// (seconds since the start, bpm).
    public var hr: [HrPoint]
    /// Pause facts (docs/PLAN_PAUSAS.md): the server applies the rule. Nil = not known.
    public var manualPauseS: Int? = nil
    public var autoPauseS: Int? = nil
    /// Paused seconds when the kind is unknown (no pause events, but the watch counted less time).
    public var unknownPauseS: Int? = nil
    /// Diagnostic only, never uploaded per activity: pause events seen by kind.
    public var manualPauseEvents = 0
    public var autoPauseEvents = 0
    /// The platform's own workout type (`HKWorkoutActivityType` raw value); `type` is our reading of it.
    public var rawType = 0
    /// Pauses one by one (manual / auto), sorted, from the workout start; empty = no list is sent.
    public var pauses: [PauseListEntry] = []
    /// Metadata the server asked for; empty = no `extras` key.
    public var extras: [String: ExtraValue] = [:]

    public func json() -> [String: Any] {
        var j: [String: Any] = [
            "id": id, "inicio": start, "fin": end, "zona": zone, "tipo": type,
            "distancia_m": distanceM.map { $0 as Any } ?? NSNull(),
            "duracion_s": durationS, "app": app, "tipo_origen": rawType,
            "fc_prom": hrAvg.map { $0 as Any } ?? NSNull(),
            "fc_max": hrMax.map { $0 as Any } ?? NSNull(),
        ]
        if let manualPauseS { j["pausa_manual_s"] = manualPauseS }
        if let autoPauseS { j["pausa_auto_s"] = autoPauseS }
        if let unknownPauseS { j["pausa_s"] = unknownPauseS }
        if !pauses.isEmpty { j["pausas"] = pauses.map { [$0.kind, $0.from, $0.to] as [Any] } }
        if let extras = Extras.json(extras) { j["extras"] = extras }
        if !hr.isEmpty { j["fc"] = hr.map { [$0.seconds, $0.bpm] } }
        return j
    }

    /// Heart rate samples per minute of the workout (for the diagnostic).
    public func hrPerMinute() -> Double? {
        hr.isEmpty || durationS <= 0 ? nil : Double(hr.count) / (Double(durationS) / 60.0)
    }
}

/// Pure conversion from HealthKit data to the standard format. Every rule mirrors the server validation:
/// one bad item would reject the batch (port of Android `StandardConverter`).
public enum StandardConverter {
    public static let maxSamples = 20_000
    public static let minBpm: Int64 = 25
    public static let maxBpm: Int64 = 250
    public static let maxDurationS = 24 * 3600
    public static let maxDistanceM = 1_000_000.0
    public static let maxApp = 100
    public static let maxId = 128
    private static let needsDistance: Set<String> = ["correr", "caminar"]

    /// Nil = the workout cannot be sent (no distance for a run/walk, absurd length, future...).
    public static func activity(_ s: HkSession, distanceM: Double?, samples: [HrSample], zone: TimeZone, now: Date,
                                minBpm: Int64 = StandardConverter.minBpm, maxBpm: Int64 = StandardConverter.maxBpm) -> StdActivity? {
        let span = wholeSeconds(from: s.start, to: s.end)
        if span <= 0 || span > maxDurationS || s.start > now.addingTimeInterval(23 * 3600)
            || s.id.trimmingCharacters(in: .whitespaces).isEmpty || s.id.count > maxId { return nil }
        let type = ExerciseTypes.typeKey(s.activityType)
        let distance = distanceM.flatMap { $0 > 0 && $0 <= maxDistanceM ? Int($0.rounded()) : nil }
        if needsDistance.contains(type) && (distance ?? 0) <= 0 { return nil }
        let points = heartPoints(samples, start: s.start, end: s.end, minBpm: minBpm, maxBpm: maxBpm)
        let bpm = points.map(\.bpm)
        let pauses = Pauses.facts(s.pauseEvents, start: s.start, end: s.end)
        var unknown: Int?
        if !pauses.hasEvents, let active = s.activeDurationS, Double(span) - active > 1 {
            unknown = min(span, Int((Double(span) - active).rounded()))
        }
        return StdActivity(
            id: s.id,
            start: iso(s.start, offset: s.startOffset, zone: zone),
            end: iso(s.end, offset: s.endOffset, zone: zone),
            zone: zone.identifier,
            type: type,
            distanceM: distance,
            durationS: span,
            app: String(s.origin.prefix(maxApp)),
            hrAvg: bpm.isEmpty ? nil : Int((Double(bpm.reduce(0, +)) / Double(bpm.count)).rounded()),
            hrMax: bpm.max(),
            hr: points,
            manualPauseS: pauses.hasEvents ? pauses.manualS : nil,
            autoPauseS: pauses.hasEvents ? pauses.autoS : nil,
            unknownPauseS: unknown,
            manualPauseEvents: pauses.manualEvents,
            autoPauseEvents: pauses.autoEvents,
            rawType: Int(s.activityType.rawValue),
            pauses: Pauses.list(s.pauseEvents, start: s.start, end: s.end),
            extras: s.extras)
    }

    static func wholeSeconds(from a: Date, to b: Date) -> Int { Int(b.timeIntervalSince(a).rounded(.down)) }

    /// Samples inside the workout, valid bpm only, sorted, one per second at most, thinned to the server limit.
    public static func heartPoints(_ samples: [HrSample], start: Date, end: Date,
                                   minBpm: Int64 = StandardConverter.minBpm, maxBpm: Int64 = StandardConverter.maxBpm) -> [HrPoint] {
        let indexed = samples.enumerated()
            .filter { $0.element.bpm >= minBpm && $0.element.bpm <= maxBpm && $0.element.time >= start && $0.element.time <= end }
            .map { (sec: wholeSeconds(from: start, to: $0.element.time), bpm: Int($0.element.bpm), index: $0.offset) }
            .sorted { ($0.sec, $0.index) < ($1.sec, $1.index) }   // stable: the first of a second wins
        var inside: [HrPoint] = []
        var seen = Set<Int>()
        for p in indexed where seen.insert(p.sec).inserted { inside.append(HrPoint(p.sec, p.bpm)) }
        if inside.count <= maxSamples { return inside }
        let step = (inside.count + maxSamples - 1) / maxSamples
        return inside.enumerated().filter { $0.offset % step == 0 }.map(\.element)
    }

    /// Daily resting heart rate: the last valid reading of each local day.
    public static func resting(_ records: [HkResting], zone: TimeZone,
                               minBpm: Int64 = StandardConverter.minBpm, maxBpm: Int64 = StandardConverter.maxBpm) -> [RestingDay] {
        var last: [String: HkResting] = [:]
        for r in records where r.bpm >= minBpm && r.bpm <= maxBpm {
            let day = localDate(r.time, offset: r.offset ?? zone.secondsFromGMT(for: r.time))
            if let cur = last[day], cur.time >= r.time { continue }
            last[day] = r
        }
        return last.map { RestingDay(date: $0.key, bpm: Int($0.value.bpm)) }.sorted { $0.date < $1.date }
    }

    private static func parts(_ t: Date, offset: Int) -> DateComponents {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = TimeZone(secondsFromGMT: offset) ?? .gmt
        return cal.dateComponents([.year, .month, .day, .hour, .minute, .second], from: t)
    }

    static func localDate(_ t: Date, offset: Int) -> String {
        let c = parts(t, offset: offset)
        return String(format: "%04d-%02d-%02d", c.year!, c.month!, c.day!)
    }

    /// ISO 8601 with offset, whole seconds («Z» for UTC), like Java's `ISO_OFFSET_DATE_TIME`.
    public static func iso(_ t: Date, offset: Int?, zone: TimeZone) -> String {
        let whole = Date(timeIntervalSince1970: t.timeIntervalSince1970.rounded(.down))
        let off = offset ?? zone.secondsFromGMT(for: whole)
        let c = parts(whole, offset: off)
        var s = String(format: "%04d-%02d-%02dT%02d:%02d:%02d", c.year!, c.month!, c.day!, c.hour!, c.minute!, c.second!)
        if off == 0 { return s + "Z" }
        let a = abs(off)
        s += String(format: "%@%02d:%02d", off < 0 ? "-" : "+", a / 3600, a % 3600 / 60)
        if a % 60 != 0 { s += String(format: ":%02d", a % 60) }
        return s
    }
}
