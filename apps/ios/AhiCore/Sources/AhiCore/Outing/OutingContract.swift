import Foundation

/// What the server computed from a saved outing (`tipo` is "caminar" or "correr").
public struct OutingServerResult: Equatable {
    public let distanceM: Double
    public let durationS: Double
    public let movingS: Double
    public let paceSKm: Double?
    public let type: String
    public let activityId: Int64

    public init(distanceM: Double, durationS: Double, movingS: Double, paceSKm: Double?, type: String, activityId: Int64) {
        self.distanceM = distanceM; self.durationS = durationS; self.movingS = movingS
        self.paceSKm = paceSKm; self.type = type; self.activityId = activityId
    }
}

/// Builds the JSON of `POST /api/app/salida` (docs/REQUISITOS_NATIVA.md, section 8; port of Android `ContratoSalida`).
public enum OutingContract {
    /// ISO 8601 UTC, truncated to the second (`2026-12-19T18:06:20Z`).
    public static func iso(_ ms: Int64) -> String {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        f.timeZone = TimeZone(identifier: "UTC")
        return f.string(from: Date(timeIntervalSince1970: Double(Int64(floor(Double(ms) / 1000.0)))))
    }

    public static func json(_ state: OutingState, points: [GpsPoint], distanceM: Double) -> [String: Any]? {
        guard let end = state.endedMs else { return nil }
        let pauses = state.pauses.map { [iso($0.startMs), iso($0.endMs ?? end)] }
        let pts = points.map { [$0.tMs, $0.lat, $0.lon, $0.accuracy, $0.alt as Any? ?? NSNull()] as [Any] }
        return [
            "id": state.id,
            "inicio": iso(state.startMs),
            "fin": iso(end),
            "zona": state.zone,
            "rules_version": state.rules.version,
            "pausas": pauses,
            "puntos": pts,
            "celular": ["distancia_m": Int64(distanceM.rounded()), "duracion_s": state.activeMs(end) / 1000],
        ]
    }

    public static func parseResult(_ j: [String: Any]) -> OutingServerResult? {
        guard let type = j["tipo"] as? String, !type.isEmpty, j["distancia_m"] != nil else { return nil }
        func num(_ k: String) -> Double { (j[k] as? NSNumber)?.doubleValue ?? 0 }
        return OutingServerResult(
            distanceM: num("distancia_m"), durationS: num("duracion_s"), movingS: num("movimiento_s"),
            paceSKm: (j["ritmo_s_km"] as? NSNumber)?.doubleValue, type: type,
            activityId: (j["actividad_id"] as? NSNumber)?.int64Value ?? 0)
    }
}

/// The monito package as served: its hash and every file by name (docs/CONTRATO_APP.md, "Local monito page").
public struct MonitoPackage: Equatable {
    public let hash: String
    public let files: [String: String]
    public init(hash: String, files: [String: String]) { self.hash = hash; self.files = files }
}

extension AppAPI {
    /// Saves an outing (cookie `sesion` in the transport). Idempotent by `id`.
    public func saveOuting(_ body: [String: Any]) async -> ApiResult<OutingServerResult> {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .invalid }
        return await call(HttpRequest(method: "POST", url: base + "/api/app/salida", body: data), read: OutingContract.parseResult)
    }

    /// The «cambiar» of the summary: `type` is "caminar" or "correr".
    public func changeOutingType(id: String, type: String) async -> ApiResult<Bool> {
        let body = try? JSONSerialization.data(withJSONObject: ["tipo": type])
        return await call(HttpRequest(method: "PATCH", url: base + "/api/app/salida/\(id)", body: body)) { _ in true }
    }

    /// The GPS numbers (`GET /api/app/gps`, public). A value outside its range already fell back to the default.
    public func gpsRules() async -> ApiResult<OutingRules> {
        await call(HttpRequest(method: "GET", url: base + "/api/app/gps", body: nil), read: GpsRulesJSON.parse)
    }

    /// Monito package hash (cheap, no photo bytes).
    public func monitoHash() async -> ApiResult<String> {
        await call(HttpRequest(method: "GET", url: base + "/api/app/monito", body: nil)) { j in
            (j["hash"] as? String).flatMap { $0.isEmpty ? nil : $0 }
        }
    }

    /// The whole monito package (`?bajar=1`): hash and files by name.
    public func monitoPackage() async -> ApiResult<MonitoPackage> {
        await call(HttpRequest(method: "GET", url: base + "/api/app/monito?bajar=1", body: nil)) { j in
            guard let hash = j["hash"] as? String, !hash.isEmpty, let files = j["archivos"] as? [String: Any], !files.isEmpty else { return nil }
            return MonitoPackage(hash: hash, files: files.compactMapValues { $0 as? String })
        }
    }
}

/// Uploads saved outings (port of Android `SubidaSalidaWorker` and `SubidaSalida.reencolarPendientes`).
public enum OutingUploader {
    public enum Outcome: Equatable {
        case uploaded(OutingServerResult)
        /// Network, 429 or 5xx: try again later (the folder stays).
        case retryLater
        /// Session expired or the body was refused: the folder stays and the next app open tries again.
        case failed
    }

    /// Uploads one finished and saved folder; on success the folder is deleted.
    public static func upload(_ folder: OutingFolder, api: AppAPI) async -> Outcome {
        guard let state = folder.readState(), state.isFinished else { return .failed }
        let points = folder.readPoints()
        let distance = state.replay(points).distanceM
        guard let body = OutingContract.json(state, points: points, distanceM: distance) else { return .failed }
        switch await api.saveOuting(body) {
        case .ok(let r):
            folder.delete()
            return .uploaded(r)
        case .network, .offline, .timeout, .server, .limit: return .retryLater
        case .invalid: return .failed
        }
    }

    /// Everything saved that has not been uploaded (restart, expired session). Returns how many went up.
    public static func uploadPending(base: URL, api: AppAPI) async -> Int {
        var done = 0
        for folder in OutingFolder.all(base) {
            guard let s = folder.readState(), s.isFinished, s.saved else { continue }
            if case .uploaded = await upload(folder, api: api) { done += 1 }
        }
        return done
    }
}
