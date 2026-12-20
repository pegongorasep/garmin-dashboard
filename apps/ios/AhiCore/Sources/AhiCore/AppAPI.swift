import Foundation
import CryptoKit

/// Outcome of a call to the app API (port of Android `Resultado`).
public enum ApiResult<T: Equatable>: Equatable {
    case ok(T)
    /// 4xx: wrong or expired code, invalid token.
    case invalid
    /// 429: too many attempts.
    case limit
    /// No internet reachable (no connection, cellular data off for the app, connection lost, DNS/host unreachable).
    case offline
    /// The request timed out.
    case timeout
    /// The server answered with something unusable: 5xx, a redirect, or a body that cannot be read.
    case server
    /// Any other transport failure. Never a success.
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
    let base: String
    let transport: HttpTransport

    public init(base: String, transport: HttpTransport) {
        self.base = base.hasSuffix("/") ? String(base.dropLast()) : base
        self.transport = transport
    }

    /// SHA-256 as lowercase hex: what the app gives Apple as `request.nonce` (the server compares the token's claim to it).
    public static func sha256Hex(_ text: String) -> String {
        SHA256.hash(data: Data(text.utf8)).map { String(format: "%02x", $0) }.joined()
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

    public func appleRequest(identityToken: String, nonce: String) -> HttpRequest {
        post("/api/app/apple", ["identity_token": identityToken, "nonce": nonce])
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

    /// Maps a thrown transport error: offline-like URLErrors -> offline, timedOut -> timeout, anything else -> network.
    public static func classify<T: Equatable>(_ error: Error) -> ApiResult<T> {
        guard let e = error as? URLError else { return .network }
        switch e.code {
        case .timedOut: return .timeout
        case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff, .callIsActive,
             .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed:
            return .offline
        default: return .network
        }
    }

    /// Maps status and body: 429 -> limit, other 4xx -> invalid, 2xx with a readable body -> ok, everything else
    /// (5xx, 3xx, status 0, unreadable body) -> server. Never ok without a 2xx.
    public static func interpret<T: Equatable>(_ r: HttpResponse, read: ([String: Any]) -> T?) -> ApiResult<T> {
        switch r.status {
        case 429: return .limit
        case 400..<500: return .invalid
        case 200..<300:
            let json: [String: Any]
            if r.body.allSatisfy({ $0 == 0x20 || $0 == 0x0A }) { json = [:] }
            else if let j = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] { json = j }
            else { return .server }
            return read(json).map(ApiResult.ok) ?? .server
        default: return .server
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

    func call<T: Equatable>(_ request: HttpRequest, read: ([String: Any]) -> T?) async -> ApiResult<T> {
        do { return Self.interpret(try await transport.send(request), read: read) } catch { return Self.classify(error) }
    }

    public func nonce() async -> ApiResult<String> { await call(nonceRequest(), read: Self.parseNonce) }

    /// The server always answers 200 `{"ok": true}` (it does not reveal whether the email exists). Only that counts as
    /// sent: any other body, status or error is not a success.
    public func requestCode(email: String, language: String) async -> ApiResult<Bool> {
        await call(codeRequest(email: email, language: language)) { ($0["ok"] as? Bool) == true ? true : nil }
    }

    public func enter(email: String, code: String) async -> ApiResult<Session> {
        await call(enterRequest(email: email, code: code), read: Self.parseSession)
    }

    /// `nonce` is the raw one from `nonce()`; Apple got `AppAPI.sha256Hex(nonce)`.
    public func apple(identityToken: String, nonce: String) async -> ApiResult<Session> {
        await call(appleRequest(identityToken: identityToken, nonce: nonce), read: Self.parseSession)
    }

    public func google(idToken: String, nonce: String) async -> ApiResult<Session> {
        await call(googleRequest(idToken: idToken, nonce: nonce), read: Self.parseSession)
    }
}
