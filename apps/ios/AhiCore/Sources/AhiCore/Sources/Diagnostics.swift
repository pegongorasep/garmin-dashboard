import Foundation

public struct DeviceInfo: Equatable {
    public var appVersion: String
    public var os: String
    public var model: String
    public init(appVersion: String, os: String, model: String) { self.appVersion = appVersion; self.os = os; self.model = model }
}

/// The diagnostic that goes with each batch: scalars and short lists of text only, nothing personal
/// (web/sources/standard.py `diagnostic`).
public enum Diagnostics {
    public static func build(device: DeviceInfo, kinds: Set<HkKind>, background: Bool, activities: [StdActivity], lastError: String?,
                             extra: [String: Any] = [:]) -> [String: Any] {
        var d: [String: Any] = [:]
        d["app"] = device.appVersion
        d["ios"] = device.os
        d["modelo"] = String(device.model.prefix(60))
        d["permisos"] = Array(kinds.map(\.rawValue).sorted().prefix(20))
        d["segundo_plano"] = background ? "si" : "no"
        var counts: [(String, Int)] = []
        for a in activities {
            if let i = counts.firstIndex(where: { $0.0 == a.app }) { counts[i].1 += 1 } else { counts.append((a.app, 1)) }
        }
        let ordered = counts.enumerated().sorted { ($0.element.1, -$0.offset) > ($1.element.1, -$1.offset) }.map(\.element)
        d["origenes"] = ordered.prefix(10).map { "\(String($0.0.suffix(70))):\($0.1)" }
        let withHr = activities.filter { !$0.hr.isEmpty }
        if let latest = withHr.reduce(nil as StdActivity?, { best, a in best == nil || a.start > best!.start ? a : best }),
           let perMin = latest.hrPerMinute() {
            d["fc_por_min"] = (perMin * 10).rounded() / 10
        }
        d["actividades"] = activities.count
        // What real watches write about pauses (counts only): events by kind and workouts that only had the duration gap.
        d["pausas_manual_eventos"] = activities.reduce(0) { $0 + $1.manualPauseEvents }
        d["pausas_auto_eventos"] = activities.reduce(0) { $0 + $1.autoPauseEvents }
        d["pausas_sin_tipo"] = activities.filter { $0.unknownPauseS != nil }.count
        if let e = lastError { d["error"] = String(e.prefix(80)) }
        d.merge(extra) { current, _ in current }
        return d
    }
}
