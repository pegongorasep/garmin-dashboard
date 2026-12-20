import Foundation
import UserNotifications
import AhiCore

/// «Llegó tu corrida: 5.2 km»: one local notification per new visible run or walk; tapping opens the app
/// (port of Android `ActivityNotifier`).
struct ActivityNotifier: Notifier {
    func show(_ items: [NewActivity]) {
        let center = UNUserNotificationCenter.current()
        let language = AppLanguage.load()
        center.getNotificationSettings { settings in
            guard [.authorized, .provisional, .ephemeral].contains(settings.authorizationStatus) else { return }
            for item in items {
                let content = UNMutableNotificationContent()
                content.title = "Ahí la Llevas"
                content.body = Self.text(item, language: language)
                content.sound = .default
                center.add(UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: nil))
            }
        }
    }

    static func text(_ item: NewActivity, language: String) -> String {
        let key = item.type == "caminar" ? "sources.arrived_walk" : "sources.arrived_run"
        return String(format: AppSettings.tr(key, language), kmText(item.km))
    }

    /// One decimal, with the phone's decimal mark.
    static func kmText(_ km: Double, locale: Locale = .current) -> String { String(format: "%.1f", locale: locale, km) }

    /// Asked once when the person connects (a no-op if already decided).
    static func requestPermission() {
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in }
    }
}

/// Lets a notification show as a banner while the app is open too.
final class NotificationDelegate: NSObject, UNUserNotificationCenterDelegate {
    static let shared = NotificationDelegate()

    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .list, .sound])
    }
}

extension NotificationDelegate {
    /// A tap on any notification (APNs push or the local «Llegó tu corrida»): a push carries `url`; the local one has none.
    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                withCompletionHandler completionHandler: @escaping () -> Void) {
        let url = PushRegistration.url(from: response.notification.request.content.userInfo)
        Task { @MainActor in PushManager.open(url: url) }
        completionHandler()
    }
}
