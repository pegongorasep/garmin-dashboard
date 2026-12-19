import Foundation
import BackgroundTasks
import UIKit
import UserNotifications
import OSLog
import AhiCore

private let log = Logger(subsystem: "com.ahilallevas.app", category: "sources")

enum SourcesStatus { case available, unavailable }

/// The small API of the Apple Health sync (docs/PLAN_FUENTES.md, F6a; port of Android `Sources`). The connect screen (F6b) uses:
/// - `status()`: is Health there (iPads without it, restricted devices)
/// - `requestAccess()`: the system's Health sheet; then `connect()` (starts from now, no history), `disconnect()`, `isConnected`
/// Triggers of a run: HealthKit background delivery (workouts, immediately), a BGAppRefreshTask fallback, and every app open.
enum Sources {
    static let refreshTask = "com.ahilallevas.app.sources.refresh"
    private static let store = DefaultsSyncStore()
    private static let source = HealthKitSource(defaults: store)

    static var isConnected: Bool { store.connected }
    static var connectedAt: Date? { store.connectedAt }
    /// Bundle identifiers of the sources that sent workouts (for the connect screen).
    static var origins: [String] { store.origins }
    static var lastError: String? { store.lastError }
    static var lastSuccess: Date? { store.lastSuccess }

    static func status() -> SourcesStatus { source.available() ? .available : .unavailable }

    /// Shows the Health permission sheet (a no-op after the first time: iOS asks once). Never says what was denied.
    static func requestAccess() async -> Bool {
        do { try await source.requestAuthorization(); return true } catch { log.error("authorization failed: \(error.localizedDescription, privacy: .public)"); return false }
    }

    /// Starts reading from this moment on: a fresh anchor is taken by the first run.
    static func connect() {
        store.reset()
        store.connected = true
        store.connectedAt = Date()
        ActivityNotifier.requestPermission()
        startTriggers()
        Task { await runOnce(reason: "connect") }
    }

    static func disconnect() {
        store.reset()
        store.connected = false
        source.stopObserving()
        BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: refreshTask)
    }

    /// At every launch, before the app finishes starting: the background task handler must be registered now, and the
    /// observer queries must exist again (HealthKit only wakes a launched-in-background app that sets them up).
    static func launch() {
        UNUserNotificationCenter.current().delegate = NotificationDelegate.shared
        BGTaskScheduler.shared.register(forTaskWithIdentifier: refreshTask, using: nil) { task in
            scheduleRefresh()
            let work = Task {
                let r = await runOnce(reason: "refresh")
                task.setTaskCompleted(success: r != nil)
            }
            task.expirationHandler = { work.cancel() }
        }
        if store.connected { startTriggers() }
    }

    /// Every time the app comes to the foreground: run once now.
    static func onAppOpen() {
        guard store.connected else { return }
        Task { await runOnce(reason: "open") }
    }

    private static func startTriggers() {
        source.startObserving { completion in
            Task { await runOnce(reason: "observer"); completion() }
        }
        scheduleRefresh()
    }

    private static func scheduleRefresh() {
        let r = BGAppRefreshTaskRequest(identifier: refreshTask)
        r.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        do { try BGTaskScheduler.shared.submit(r) } catch { log.notice("refresh not scheduled: \(error.localizedDescription, privacy: .public)") }
    }

    /// One sync with the real pieces. Nil = nothing to do (not connected or signed out).
    @discardableResult
    static func runOnce(reason: String) async -> RunResult? {
        guard store.connected else { return nil }
        guard let session = SessionStore.read() else { return nil }   // signed out: nothing to upload to
        let api = AppAPI(base: AppConfig.baseURL, transport: URLSessionTransport(
            userAgent: AppURLs.applicationName(version: AppConfig.version), session: session))
        let device = await MainActor.run { DeviceInfo(appVersion: AppConfig.version, os: UIDevice.current.systemVersion, model: UIDevice.current.model) }
        let sync = SourceSync(hk: source, store: store, uploader: AppUploader(api: api), notifier: ActivityNotifier(), device: device)
        let r = await sync.run()
        log.notice("sync reason=\(reason, privacy: .public) result=\(String(describing: r), privacy: .public)")
        DataRefresh.shared.afterRun(r)   // the open page re-fetches its data when this run changed something
        return r
    }
}

private struct AppUploader: Uploader {
    let api: AppAPI
    func upload(_ body: [String: Any]) async -> UploadResult { await api.uploadActivities(body) }
}
