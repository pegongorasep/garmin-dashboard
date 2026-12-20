import Foundation

/// What the app must do about a newer build (`GET /api/app/version`, docs/CONTRATO_APP.md).
public enum UpdateAction: String, Equatable { case none = "nada", optional = "opcional", forced = "obligatorio" }

public struct UpdateInfo: Equatable {
    public let action: UpdateAction
    public let build: Int
    public let url: String
    public init(action: UpdateAction, build: Int, url: String) { self.action = action; self.build = build; self.url = url }
}

/// Pure logic of the in-app update prompt.
public enum UpdatePrompt {
    /// Minimum seconds between two checks while the app stays installed.
    public static let interval: TimeInterval = 600
    public static let testFlightURL = "itms-beta://"

    public static func request(base: String, build: Int) -> HttpRequest {
        let b = base.hasSuffix("/") ? String(base.dropLast()) : base
        return HttpRequest(method: "GET", url: b + "/api/app/version?plataforma=ios&build=\(build)", body: nil)
    }

    /// Anything unusable (error status, bad JSON, unknown action) is nil: the app shows nothing and never blocks.
    public static func parse(_ response: HttpResponse) -> UpdateInfo? {
        guard response.status == 200,
              let json = (try? JSONSerialization.jsonObject(with: response.body)) as? [String: Any],
              let raw = json["accion"] as? String, let action = UpdateAction(rawValue: raw) else { return nil }
        return UpdateInfo(action: action, build: json["build"] as? Int ?? 0, url: json["url"] as? String ?? "")
    }

    public static func shouldCheck(now: Date, last: Date?) -> Bool {
        guard let last else { return true }
        return now.timeIntervalSince(last) >= interval || now < last
    }

    /// What to show: forced always; optional only when `dismissedBuild` (the build the person said «not now» to) is older than the latest.
    public static func visible(_ info: UpdateInfo?, dismissedBuild: Int) -> UpdateAction {
        guard let info else { return .none }
        switch info.action {
        case .none: return .none
        case .forced: return .forced
        case .optional: return info.build > dismissedBuild ? .optional : .none
        }
    }

    /// TestFlight builds update through the TestFlight app; the App Store build through the store page the server gives.
    public static func destination(_ info: UpdateInfo, isTestFlight: Bool) -> String {
        (isTestFlight || info.url.isEmpty) ? testFlightURL : info.url
    }
}
