import Foundation

/// Pure logic of the iOS push registration (APNs token straight to our server, no Firebase; docs/CONTRATO_APP.md).
public enum PushRegistration {
    /// Bundle id of the app: also the APNs topic the server sends to.
    public static let topic = "com.ahilallevas.app"

    /// The device token as the lowercase hex string the server needs for `/3/device/<token>`.
    public static func hex(_ token: Data) -> String { token.map { String(format: "%02x", $0) }.joined() }

    /// APNs environment of this build: Xcode debug builds get sandbox tokens, everything else production.
    public static func environment(isDebug: Bool) -> String { isDebug ? "sandbox" : "production" }

    /// Where a delivered notification wants to go: the custom `url` key beside `aps` (`web/push.py` `_envio_apns`).
    /// nil when it carries none; the app then just opens.
    public static func url(from userInfo: [AnyHashable: Any]) -> String? {
        guard let u = userInfo["url"] as? String, !u.trimmingCharacters(in: .whitespaces).isEmpty else { return nil }
        return u
    }

    /// The same token and environment already sent for this session need not be sent again.
    /// `lastSent` is "<environment>:<token>" or nil.
    public static func needsSending(token: String, environment: String, lastSent: String?) -> Bool {
        lastSent != "\(environment):\(token)"
    }

    public static func marker(token: String, environment: String) -> String { "\(environment):\(token)" }
}
