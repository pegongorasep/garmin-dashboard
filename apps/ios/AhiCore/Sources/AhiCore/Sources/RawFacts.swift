import Foundation
import HealthKit

/// One workout metadata value the server asked for (`fuentes.extras`), as a plain value: no HealthKit objects travel further than
/// `ExtraValue.make` (docs/PLAN_APP_OBEDECE.md).
public enum ExtraValue: Equatable {
    case bool(Bool)
    case number(Double)
    case text(String)
    /// A quantity in the first unit of `Extras.units` it is compatible with, and that unit as HealthKit prints it.
    case quantity(Double, String)

    /// Units tried in order for a quantity; the first one the quantity can be read in wins.
    static let units: [HKUnit] = [
        .meter(), .kilocalorie(), .degreeCelsius(), .percent(), .count(), .meter().unitDivided(by: .second()), .second(),
        .kilocalorie().unitDivided(by: HKUnit.gramUnit(with: .kilo).unitMultiplied(by: .hour())),
    ]

    /// The value of one metadata entry; nil = not sent (a type that is not a bool, a number, short text or a known quantity).
    public static func make(_ raw: Any) -> ExtraValue? {
        if let quantity = raw as? HKQuantity { return fromQuantity(quantity) }
        if let n = raw as? NSNumber {
            if CFGetTypeID(n) == CFBooleanGetTypeID() { return .bool(n.boolValue) }
            return n.doubleValue.isFinite ? .number(n.doubleValue) : nil
        }
        if let text = raw as? String { return text.count <= Extras.maxText ? .text(text) : nil }
        return nil
    }

    private static func fromQuantity(_ quantity: HKQuantity) -> ExtraValue? {
        for unit in units where quantity.is(compatibleWith: unit) {
            let name = unit.unitString
            let value = quantity.doubleValue(for: unit)
            if name.count <= Extras.maxUnit && value.isFinite { return .quantity(value, name) }
        }
        return nil
    }
}

/// The `extras` object of an activity, held to the server's limits so one odd value never rejects a batch.
public enum Extras {
    public static let maxKeys = 20
    public static let maxKey = 60
    public static let maxText = 40
    public static let maxUnit = 12

    /// Nil when nothing is left to send (the key is then omitted). Over the key limit the first names in alphabetical order stay.
    public static func json(_ values: [String: ExtraValue]) -> [String: Any]? {
        var out: [String: Any] = [:]
        for (key, value) in values.sorted(by: { $0.key < $1.key }) where !key.isEmpty && key.count <= maxKey && out.count < maxKeys {
            switch value {
            case .bool(let b): out[key] = b
            case .number(let n): if n.isFinite { out[key] = n }
            case .text(let t): if t.count <= maxText { out[key] = t }
            case .quantity(let n, let unit): if n.isFinite && !unit.isEmpty && unit.count <= maxUnit { out[key] = [n, unit] as [Any] }
            }
        }
        return out.isEmpty ? nil : out
    }
}
