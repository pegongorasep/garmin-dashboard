import Foundation

/// Outcome of a call to the app API (port of Android `Resultado`).
public enum ApiResult<T: Equatable>: Equatable {
    case ok(T)
    /// 4xx: wrong or expired code, invalid token.
    case invalid
    /// 429: too many attempts.
    case limit
    /// No internet, server down or a body that cannot be read.
    case network
}

public struct Session: Equatable {
    public let value: String
    public let isNew: Bool
    public init(value: String, isNew: Bool) { self.value = value; self.isNew = isNew }
}

public struct HttpRequest: Equatable {
    public let method: String
    public let url: String
    public let body: Data?
}

public struct HttpResponse: Equatable {
    public let status: Int
    public let body: Data
    public init(status: Int, body: Data) { self.status = status; self.body = body }
}

/// Sends one request. The real one wraps `URLSession`; tests inject a fake. Throws when there is no connection.
public protocol HttpTransport {
    func send(_ request: HttpRequest) async throws -> HttpResponse
}

/// Client of `/api/app/` entry calls (docs/CONTRATO_APP.md section 3; port of Android `ApiApp`).
public struct AppAPI {
    private let base: String
    private let transport: HttpTransport

    public init(base: String, transport: HttpTransport) {
        self.base = base.hasSuffix("/") ? String(base.dropLast()) : base
        self.transport = transport
    }

    // MARK: request building (pure)

    public func nonceRequest() -> HttpRequest { HttpRequest(method: "GET", url: base + "/api/app/nonce", body: nil) }

    public func codeRequest(email: String, language: String) -> HttpRequest {
        post("/api/app/codigo", ["correo": email, "idioma": language])
    }

    public func enterRequest(email: String, code: String) -> HttpRequest {
        post("/api/app/entrar", ["correo": email, "codigo": code])
    }

    public func googleRequest(idToken: String, nonce: String) -> HttpRequest {
        post("/api/app/google", ["id_token": idToken, "nonce": nonce])
    }

    /// Standard activity batch (`POST /api/app/actividades`, web/sources/standard.py); the transport carries the `sesion` cookie.
    public func activitiesRequest(body: Data) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/actividades", body: body)
    }

    /// Registers this phone's APNs token (`POST /api/app/dispositivo`); `environment` = "production" | "sandbox".
    public func deviceRequest(token: String, environment: String) -> HttpRequest {
        post("/api/app/dispositivo", ["token_apns": token, "plataforma": "ios", "entorno": environment])
    }

    /// Removes it on sign-out (`DELETE /api/app/dispositivo`).
    public func deleteDeviceRequest(token: String) -> HttpRequest {
        HttpRequest(method: "DELETE", url: base + "/api/app/dispositivo",
                    body: try? JSONSerialization.data(withJSONObject: ["token_apns": token], options: [.sortedKeys]))
    }

    private func post(_ path: String, _ fields: [String: String]) -> HttpRequest {
        HttpRequest(method: "POST", url: base + path,
                    body: try? JSONSerialization.data(withJSONObject: fields, options: [.sortedKeys]))
    }

    // MARK: response parsing (pure)

    public static func parseNonce(_ json: [String: Any]) -> String? {
        (json["nonce"] as? String).flatMap { $0.isEmpty ? nil : $0 }
    }

    public static func parseSession(_ json: [String: Any]) -> Session? {
        guard let v = json["sesion"] as? String, !v.isEmpty else { return nil }
        return Session(value: v, isNew: json["nuevo"] as? Bool ?? false)
    }

    /// Maps status and body: 429 -> limit, other 4xx -> invalid, non-2xx -> network, unreadable 2xx -> network.
    public static func interpret<T: Equatable>(_ r: HttpResponse, read: ([String: Any]) -> T?) -> ApiResult<T> {
        switch r.status {
        case 429: return .limit
        case 400..<500: return .invalid
        case 200..<300:
            let json: [String: Any]
            if r.body.allSatisfy({ $0 == 0x20 || $0 == 0x0A }) { json = [:] }
            else if let j = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] { json = j }
            else { return .network }
            return read(json).map(ApiResult.ok) ?? .network
        default: return .network
        }
    }

    /// Tells apart what a retry can fix (network, 429, 5xx, expired session) from a refused body (422, 413...).
    /// `avisar` keeps only visible runs and walks (port of Android `subirActividades`).
    public static func interpretUpload(_ r: HttpResponse) -> UploadResult {
        switch r.status {
        case 200..<300:
            let json: [String: Any]
            if r.body.allSatisfy({ $0 == 0x20 || $0 == 0x0A }) { json = [:] }
            else if let j = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] { json = j }
            else { return .retry("respuesta") }
            let items = (json["avisar"] as? [[String: Any]] ?? []).compactMap { i -> NewActivity? in
                guard let t = i["tipo"] as? String, t == "correr" || t == "caminar", let km = (i["km"] as? NSNumber)?.doubleValue else { return nil }
                return NewActivity(t, km)
            }
            return .ok(items)
        case 401, 403: return .retry("sesion")
        case 429: return .retry("limite")
        case 400..<500:
            let error = ((try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any])?["error"] as? String ?? ""
            return .rejected("http_\(r.status)_" + error.prefix(20))
        default: return .retry("http_\(r.status)")
        }
    }

    // MARK: calls

    /// Uploads one standard batch; never throws (network trouble is `.retry("red")`).
    public func uploadActivities(_ body: [String: Any]) async -> UploadResult {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .rejected("cuerpo") }
        do { return Self.interpretUpload(try await transport.send(activitiesRequest(body: data))) } catch { return .retry("red") }
    }

    private func call<T: Equatable>(_ request: HttpRequest, read: ([String: Any]) -> T?) async -> ApiResult<T> {
        do { return Self.interpret(try await transport.send(request), read: read) } catch { return .network }
    }

    public func nonce() async -> ApiResult<String> { await call(nonceRequest(), read: Self.parseNonce) }

    /// The server always answers 200 (it does not reveal whether the email exists).
    public func requestCode(email: String, language: String) async -> ApiResult<Bool> {
        await call(codeRequest(email: email, language: language)) { _ in true }
    }

    public func enter(email: String, code: String) async -> ApiResult<Session> {
        await call(enterRequest(email: email, code: code), read: Self.parseSession)
    }

    public func google(idToken: String, nonce: String) async -> ApiResult<Session> {
        await call(googleRequest(idToken: idToken, nonce: nonce), read: Self.parseSession)
    }
}
