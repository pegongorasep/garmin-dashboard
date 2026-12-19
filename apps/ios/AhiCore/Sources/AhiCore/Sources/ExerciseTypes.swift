import Foundation
import HealthKit

/// HealthKit workout type to the server's `manual.TIPOS` key (web/manual.py). Unknown types become «otra».
/// Same keys as Android `ExerciseTypes`. HealthKit has no treadmill type (a treadmill run is `.running`).
public enum ExerciseTypes {
    private static let map: [HKWorkoutActivityType: String] = {
        var m: [HKWorkoutActivityType: String] = [
            .running: "correr",
            .walking: "caminar",
            .hiking: "senderismo",
            .cycling: "bicicleta",
            .swimming: "natacion",
            .elliptical: "eliptica",
            .yoga: "yoga",
            .traditionalStrengthTraining: "gimnasio",
            .functionalStrengthTraining: "gimnasio",
            .highIntensityIntervalTraining: "crossfit",
            .crossTraining: "crossfit",
        ]
        let sports: [HKWorkoutActivityType] = [
            .badminton, .baseball, .basketball, .americanFootball, .australianFootball, .handball, .rugby, .soccer,
            .softball, .squash, .tableTennis, .tennis, .volleyball, .hockey, .cricket,
        ]
        for t in sports { m[t] = "deporte" }
        return m
    }()

    public static func typeKey(_ type: HKWorkoutActivityType) -> String { map[type] ?? "otra" }

    public static func typeKey(rawValue: UInt) -> String {
        HKWorkoutActivityType(rawValue: rawValue).map(typeKey) ?? "otra"
    }
}
