import XCTest
@testable import AhiCore

/// Twin of Android `outing/OutingEngineFixturesTest`: runs every shared fixture (apps/shared/gps_fixtures) through the bare engine.
final class OutingEngineFixturesTests: XCTestCase {
    private struct Expected {
        let distanceM: Double, movingMs: Int64, elapsedMs: Int64, splitsMs: [Int64]
        let avgPace: Double?, currentPace: Double?
        let gait: String, gps: String, trail: [String]
    }

    private var folder: URL {
        URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("shared/gps_fixtures")
    }

    private func expectedOf(_ e: [String: Any]) -> Expected {
        func n(_ k: String) -> Double? { (e[k] as? NSNumber)?.doubleValue }
        return Expected(distanceM: n("distance_m")!, movingMs: Int64(n("moving_ms")!), elapsedMs: Int64(n("elapsed_ms")!),
                        splitsMs: (e["splits_ms"] as! [NSNumber]).map(\.int64Value), avgPace: n("avg_pace_s_km"),
                        currentPace: n("current_pace_s_km"), gait: e["gait"] as! String, gps: e["gps_status"] as! String,
                        trail: e["trail_kinds"] as! [String])
    }

    private func run(_ json: [String: Any]) -> OutingSnapshot {
        var engine = OutingEngine()
        var saved: [Fix] = []   // what the app wrote to disk: every fix received while not paused
        var pauses: [PauseSpan] = []
        for e in json["events"] as! [[String: Any]] {
            let t = (e["t_ms"] as! NSNumber).int64Value
            let isPaused = pauses.last.map { $0.endMs == nil } == true
            switch e["type"] as! String {
            case "fix":
                let f = Fix(tMs: t, lat: (e["lat"] as! NSNumber).doubleValue, lon: (e["lon"] as! NSNumber).doubleValue,
                            accuracyM: (e["accuracy_m"] as! NSNumber).doubleValue, altM: (e["alt_m"] as? NSNumber)?.doubleValue)
                if !isPaused { saved.append(f) }
                engine.add(f, receivedMs: t)
            case "pause":
                if !isPaused { pauses.append(PauseSpan(startMs: t, endMs: nil)) }
                engine.pause(t)
            case "resume":
                if isPaused, let open = pauses.last { pauses[pauses.count - 1] = PauseSpan(startMs: open.startMs, endMs: max(t, open.startMs)) }
                engine.resume(t)
            case "restart":
                let lastSaved = saved.last?.tMs ?? 0
                if !isPaused && t > lastSaved { pauses.append(PauseSpan(startMs: lastSaved, endMs: t)) }
                engine = OutingEngine.replay(fixes: saved, pauses: pauses)
            default: XCTFail("unknown event type")
            }
        }
        return engine.snapshot((json["now_ms"] as! NSNumber).int64Value)
    }

    private func difference(_ x: Expected, _ s: OutingSnapshot) -> String? {
        var p: [String] = []
        if abs(x.distanceM - s.distanceM) > 1.0 { p.append("distance_m \(x.distanceM) vs \(s.distanceM)") }
        if abs(x.movingMs - s.movingMs) > 1000 { p.append("moving_ms \(x.movingMs) vs \(s.movingMs)") }
        if abs(x.elapsedMs - s.elapsedMs) > 1000 { p.append("elapsed_ms \(x.elapsedMs) vs \(s.elapsedMs)") }
        if x.splitsMs.count != s.splits.count { p.append("splits_ms \(x.splitsMs) vs \(s.splits.map(\.ms))") }
        else { for (a, b) in zip(x.splitsMs, s.splits) where abs(a - b.ms) > 1000 { p.append("split \(a) vs \(b.ms)") } }
        for (name, a, b) in [("avg_pace", x.avgPace, s.avgPaceSKm), ("current_pace", x.currentPace, s.currentPaceSKm)] {
            if a == nil && b == nil { continue }
            if a == nil || b == nil || abs(a! - b!) > 1.0 { p.append("\(name) \(String(describing: a)) vs \(String(describing: b))") }
        }
        if x.gait != s.gait.rawValue { p.append("gait \(x.gait) vs \(s.gait.rawValue)") }
        if x.gps != s.gpsStatus.rawValue { p.append("gps_status \(x.gps) vs \(s.gpsStatus.rawValue)") }
        if x.trail != s.trail.map(\.kind.rawValue) { p.append("trail_kinds \(x.trail) vs \(s.trail.map(\.kind.rawValue))") }
        return p.isEmpty ? nil : p.joined(separator: "; ")
    }

    func testEveryFixtureMatchesItsExpectedResult() throws {
        let files = try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)
            .filter { $0.pathExtension == "json" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
        XCTAssertGreaterThanOrEqual(files.count, 9, "fixtures not found in \(folder.path)")
        var failures: [String] = []
        for file in files {
            let json = try JSONSerialization.jsonObject(with: Data(contentsOf: file)) as! [String: Any]
            guard let e = json["expected"] as? [String: Any] else { failures.append("\(file.lastPathComponent): no expected block"); continue }
            if let d = difference(expectedOf(e), run(json)) { failures.append("\(file.lastPathComponent): \(d)") }
        }
        XCTAssertTrue(failures.isEmpty, failures.joined(separator: "\n"))
    }
}
