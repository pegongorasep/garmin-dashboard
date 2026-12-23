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

/// Answer of a sign-in call: a session, or `.newAccount(path)` = this sign-in would create an account, so the app shows the
/// site's «¿Es tu primera vez?» page (`/cuenta/nueva/<token>`) in a web view (docs/CONTRATO_APP.md, `nuevo_ok`).
public enum EntryOutcome: Equatable {
    case session(Session)
    case newAccount(path: String, cookie: RegistrationCookie)
}

/// The cookie the app sets in its web view BEFORE opening the question page: it binds the registration to this device,
/// so a link forwarded to anyone else is refused by the server.
public struct RegistrationCookie: Equatable {
    public let name: String
    public let value: String
    public let maxAge: Int
    public let secure: Bool
    public init(name: String, value: String, maxAge: Int, secure: Bool) { self.name = name; self.value = value; self.maxAge = maxAge; self.secure = secure }
}

public struct HttpRequest: Equatable {
    public let method: String
    public let url: String
    public let body: Data?
    /// Extra request headers (e.g. the connection key of an upload).
    public let headers: [String: String]
    public init(method: String, url: String, body: Data?, headers: [String: String] = [:]) {
        self.method = method; self.url = url; self.body = body; self.headers = headers
    }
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
        post("/api/app/codigo", ["correo": email, "idioma": language, "nuevo_ok": true])
    }

    public func enterRequest(email: String, code: String) -> HttpRequest {
        post("/api/app/entrar", ["correo": email, "codigo": code, "nuevo_ok": true])
    }

    public func googleRequest(idToken: String, nonce: String) -> HttpRequest {
        post("/api/app/google", ["id_token": idToken, "nonce": nonce, "nuevo_ok": true])
    }

    public func appleRequest(identityToken: String, nonce: String) -> HttpRequest {
        post("/api/app/apple", ["identity_token": identityToken, "nonce": nonce, "nuevo_ok": true])
    }

    /// End of the «¿Es tu primera vez?» flow: trades the one-use `liga` of `/app/listo?c=` for the session.
    public func handoffRequest(liga: String) -> HttpRequest { post("/api/app/liga", ["liga": liga]) }

    /// Standard activity batch (`POST /api/app/actividades`, web/sources/standard.py); the transport carries the `sesion` cookie.
    /// With the connection key as `X-Ahi-Conexion` when there is one.
    public func activitiesRequest(body: Data, connection: String? = nil) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/actividades", body: body,
                    headers: connection.map { [Self.connectionHeader: $0] } ?? [:])
    }

    /// Sleep intervals and HRV samples (`POST /api/app/sueno`, docs/PLAN_SUENO.md); same session and connection key.
    public func sleepRequest(body: Data, connection: String? = nil) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/sueno", body: body,
                    headers: connection.map { [Self.connectionHeader: $0] } ?? [:])
    }

    public static let connectionHeader = "X-Ahi-Conexion"

    /// Creates the key of this account's Health connection (`POST /api/app/conexion`; returned once, the server keeps its hash).
    public func connectionRequest() -> HttpRequest { post("/api/app/conexion", [:]) }

    /// Revokes the key (`POST /api/app/conexion/revocar`, idempotent); the session is the cookie of the transport.
    public func revokeConnectionRequest(key: String) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/conexion/revocar", body: Data("{}".utf8), headers: [Self.connectionHeader: key])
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

    private func post(_ path: String, _ fields: [String: Any]) -> HttpRequest {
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

    /// `{estado: "nuevo", url}` (only a path under `/cuenta/nueva/`) or a normal `{sesion, nuevo}`.
    public static func parseEntry(_ json: [String: Any]) -> EntryOutcome? {
        if (json["estado"] as? String) == "nuevo" {
            guard let path = json["url"] as? String, path.hasPrefix("/cuenta/nueva/"),
                  let c = json["cookie"] as? [String: Any], (c["name"] as? String) == "registro_nuevo",
                  let value = c["value"] as? String, !value.isEmpty,
                  value.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }) else { return nil }
            return .newAccount(path: path, cookie: RegistrationCookie(
                name: "registro_nuevo", value: value, maxAge: (c["max_age"] as? Int) ?? 1800, secure: (c["secure"] as? Bool) ?? true))
        }
        return parseSession(json).map { .session($0) }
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
            let config = SyncConfig.parse(json)   // `fuentes.releer` wins over the top-level `releer`
            return .ok(items, rescan: config.rescan, config: config.fromServer ? config : nil)
        case 401, 403: return .retry("sesion")
        case 409 where uploadError(r) == "otra_cuenta": return .otherAccount
        case 429: return .retry("limite")
        case 400..<500:
            let error = uploadError(r)
            return .rejected("http_\(r.status)_" + error.prefix(20))
        default: return .retry("http_\(r.status)")
        }
    }

    /// `releer: {id, dias}` of an answer; nil when absent or malformed (old servers).
    public static func rescanRequest(_ json: [String: Any]) -> RescanRequest? {
        guard let r = json["releer"] as? [String: Any], let id = (r["id"] as? NSNumber)?.intValue,
              let days = (r["dias"] as? NSNumber)?.intValue else { return nil }
        return RescanRequest(id: id, days: days)
    }

    private static func uploadError(_ r: HttpResponse) -> String {
        ((try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any])?["error"] as? String ?? ""
    }

    // MARK: calls

    /// Uploads one standard batch; never throws (network trouble is `.retry("red")`).
    public func uploadActivities(_ body: [String: Any], connection: String? = nil) async -> UploadResult {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .rejected("cuerpo") }
        do { return Self.interpretUpload(try await transport.send(activitiesRequest(body: data, connection: connection))) } catch { return .retry("red") }
    }

    /// Uploads sleep and HRV; answered and classified like an activity batch.
    public func uploadSleep(_ body: [String: Any], connection: String? = nil) async -> UploadResult {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .rejected("cuerpo") }
        do { return Self.interpretUpload(try await transport.send(sleepRequest(body: data, connection: connection))) } catch { return .retry("red") }
    }

    /// The new connection key; anything but a 2xx with a key is not a connection (offline, signed out...).
    public func createConnection() async -> ApiResult<String> {
        await call(connectionRequest()) { ($0["conexion"] as? String).flatMap { $0.isEmpty ? nil : $0 } }
    }

    public func revokeConnection(key: String) async -> ApiResult<Bool> {
        await call(revokeConnectionRequest(key: key)) { _ in true }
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

    public func enter(email: String, code: String) async -> ApiResult<EntryOutcome> {
        await call(enterRequest(email: email, code: code), read: Self.parseEntry)
    }

    public func handoff(liga: String) async -> ApiResult<Session> {
        await call(handoffRequest(liga: liga), read: Self.parseSession)
    }

    /// `nonce` is the raw one from `nonce()`; Apple got `AppAPI.sha256Hex(nonce)`.
    public func apple(identityToken: String, nonce: String) async -> ApiResult<EntryOutcome> {
        await call(appleRequest(identityToken: identityToken, nonce: nonce), read: Self.parseEntry)
    }

    public func google(idToken: String, nonce: String) async -> ApiResult<EntryOutcome> {
        await call(googleRequest(idToken: idToken, nonce: nonce), read: Self.parseEntry)
    }
}
