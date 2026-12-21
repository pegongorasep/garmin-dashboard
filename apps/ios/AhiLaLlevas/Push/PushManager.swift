import UIKit
import UserNotifications
import OSLog
import AhiCore

private let pushLog = Logger(subsystem: "com.ahilallevas.app", category: "push")

/// Receives the APNs token callbacks (SwiftUI has no app-delegate methods of its own).
final class PushAppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
        PushManager.didRegister(PushRegistration.hex(deviceToken))
    }

    func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
        pushLog.error("APNs registration failed: \(error.localizedDescription, privacy: .public)")
    }
}

/// APNs push (docs/CONTRATO_APP.md section 4): asks for permission once, registers the token with the server
/// (`POST /api/app/dispositivo`, `platform: ios`), removes it on sign-out, and opens the `url` of a tapped notification.
enum PushManager {
    static let opened = Notification.Name("AhiPushOpened")
    private static let askedKey = "push.asked"
    private static let tokenKey = "push.token"
    private static let sentKey = "push.sent"
    private static var defaults: UserDefaults { .standard }

    static var environment: String {
        #if DEBUG
        PushRegistration.environment(isDebug: true)
        #else
        PushRegistration.environment(isDebug: false)
        #endif
    }

    /// The system alerts dialog is open: the watch offer waits for the answer so it never covers the dialog.
    @MainActor static var alertsDialogOpen = false
    /// Posted (main thread) when the alerts dialog was answered, allow or deny.
    static let alertsAnswered = Notification.Name("AhiAlertsAnswered")

    /// A tapped notification's full URL that the web view has not shown yet (cold start or entry screen).
    @MainActor static var pendingURL: String?

    /// Signed in (every launch and right after sign-in): ask once, then ask iOS for the token (it re-delivers it when it changes).
    @MainActor static func start() {
        guard SessionStore.read() != nil else { return }
        let center = UNUserNotificationCenter.current()
        if !defaults.bool(forKey: askedKey) {
            defaults.set(true, forKey: askedKey)
            alertsDialogOpen = true
            center.requestAuthorization(options: [.alert, .sound, .badge]) { granted, _ in
                DispatchQueue.main.async {
                    alertsDialogOpen = false
                    if granted { UIApplication.shared.registerForRemoteNotifications() }
                    NotificationCenter.default.post(name: alertsAnswered, object: nil)
                }
            }
        } else {
            UIApplication.shared.registerForRemoteNotifications()
        }
        sync()
    }

    static func didRegister(_ token: String) {
        defaults.set(token, forKey: tokenKey)
        sync()
    }

    /// Sends the token if this session has not sent this token and environment yet; the marker only moves after a 2xx.
    static func sync() {
        guard let session = SessionStore.read(), let token = defaults.string(forKey: tokenKey) else { return }
        let env = environment
        guard PushRegistration.needsSending(token: token, environment: env, lastSent: defaults.string(forKey: sentKey)) else { return }
        Task {
            let c = client(session: session)
            guard let r = try? await c.transport.send(c.api.deviceRequest(token: token, environment: env)), (200..<300).contains(r.status) else { return }
            defaults.set(PushRegistration.marker(token: token, environment: env), forKey: sentKey)
        }
    }

    /// Sign-out: tell the server (best effort, with the session about to be deleted), and forget what was sent.
    static func unregister(session: String) {
        defaults.removeObject(forKey: sentKey)
        guard let token = defaults.string(forKey: tokenKey) else { return }
        let c = client(session: session)
        Task { _ = try? await c.transport.send(c.api.deleteDeviceRequest(token: token)) }
    }

    /// A notification was tapped: remember where to go and tell the web view if it exists.
    @MainActor static func open(url: String?) {
        guard let dest = PushRules.destination(url, base: AppConfig.baseURL) else { return }
        pendingURL = dest
        NotificationCenter.default.post(name: opened, object: nil)
    }

    /// A shared link (Universal Link) was opened: same pending mechanism as a tapped notification, so it waits
    /// for sign-in (the web view only exists once signed in) and loads right after.
    @MainActor static func openLink(_ link: URL) {
        guard let dest = AppLinks.destination(link, base: AppConfig.baseURL) else { return }
        pendingURL = dest
        NotificationCenter.default.post(name: opened, object: nil)
    }

    @MainActor static func takePending() -> URL? {
        defer { pendingURL = nil }
        return pendingURL.flatMap(URL.init(string:))
    }

    private static func client(session: String) -> (api: AppAPI, transport: URLSessionTransport) {
        let t = URLSessionTransport(userAgent: AppURLs.applicationName(version: AppConfig.version), session: session)
        return (AppAPI(base: AppConfig.baseURL, transport: t), t)
    }
}
