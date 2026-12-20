import Foundation

/// Distance system of the outing screen. The web will decide it (like language); only km is wired today.
public enum DistanceUnit {
    case km, miles
    public var metersPerUnit: Double { self == .km ? 1000.0 : 1609.344 }
}

/// Text of numbers (units and clock format; port of Android `FormatoSalida`). Always `.` decimals and ASCII digits.
public enum OutingFormat {
    private static func fixed(_ v: Double, _ digits: Int) -> String {
        String(format: "%.\(digits)f", locale: Locale(identifier: "en_US_POSIX"), v)
    }

    public static func distance(_ m: Double, _ unit: DistanceUnit = .km) -> String { fixed(m / unit.metersPerUnit, 2) }
    public static func distanceUnit(_ unit: DistanceUnit = .km) -> String { unit == .km ? "km" : "mi" }
    public static func paceUnit(_ unit: DistanceUnit = .km) -> String { "/" + distanceUnit(unit) }

    public static func time(_ ms: Int64) -> String {
        let s = max(ms, 0) / 1000
        let h = s / 3600, m = (s % 3600) / 60, sec = s % 60
        return h > 0 ? String(format: "%d:%02d:%02d", h, m, sec) : String(format: "%02d:%02d", m, sec)
    }

    public static let noPace = "–:––"

    /// m:ss of a pace given in seconds per km, expressed per `unit`; "–:––" when unknown.
    public static func paceOrDash(_ sKm: Double?, _ unit: DistanceUnit = .km) -> String {
        sKm.map { pace($0, unit) } ?? noPace
    }

    public static func splitTime(_ ms: Int64, _ unit: DistanceUnit = .km) -> String { pace(Double(ms) / 1000.0, unit) }

    /// `sKm` is always seconds per km; one mile takes 1.609344 times as long.
    public static func pace(_ sKm: Double, _ unit: DistanceUnit = .km) -> String {
        let s = Int(sKm * unit.metersPerUnit / 1000.0)
        return String(format: "%d:%02d", s / 60, s % 60)
    }
}
