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

    static func shouldAskSleep() async -> Bool { await source.shouldAskSleep() }

    /// Asks for sleep and HRV only, then reads the whole first window again.
    static func requestSleepAccess() async {
        do { try await source.requestSleepAuthorization() } catch {
            log.error("sleep authorization failed: \(error.localizedDescription, privacy: .public)")
        }
        guard store.connected else { return }
        store.sleepSent = false
        startTriggers()   // the sleep observer fails until the system has asked
        _ = await runOnce(reason: "sleep_permission")
    }

    static var isOffered: Bool { store.offered }
    /// Marks the first-start offer as shown: it is never shown twice for an account, whatever the person does.
    static func markOffered() { store.offered = true }
    /// «No tengo»: the offer stays marked as shown (true = close the screen).
    static func noWatch() -> Bool { ConnectModel.noWatch(store: store) }
    static var currentKey: String? { store.connectionKey }

    private static func api(session: String) -> AppAPI {
        AppAPI(base: AppConfig.baseURL, transport: URLSessionTransport(userAgent: AppURLs.applicationName(version: AppConfig.version), session: session))
    }

    /// Asks the server for this account's connection key, then starts reading. False (and nothing connected) when the key
    /// could not be obtained, e.g. offline or signed out.
    static func connectWithKey() async -> Bool {
        guard let session = SessionStore.read(), case .ok(let key) = await api(session: session).createConnection() else { return false }
        connect(key: key)
        return true
    }

    /// Starts reading from this moment on: a fresh anchor is taken by the first run.
    static func connect(key: String?) {
        store.reset()
        store.connectionKey = key
        store.connected = true
        store.connectedAt = Date()
        ActivityNotifier.requestPermission()
        startTriggers()
        Task { await runOnce(reason: "connect") }
    }

    static func disconnect() {
        ConnectionLifecycle.disconnect(store)
        stopTriggers()
    }

    /// Logout: like `disconnect`, and the next account is offered the connection again.
    static func signOut() {
        ConnectionLifecycle.signOut(store)
        stopTriggers()
    }

    private static func stopTriggers() {
        source.stopObserving()
        BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: refreshTask)
    }

    /// Best effort: tells the server to drop this phone's key. Read the key with `currentKey` before `signOut`, and pass the
    /// session explicitly (it is deleted right after).
    static func revokeKey(_ key: String?, session: String?) async {
        guard let key, let session else { return }
        _ = await api(session: session).revokeConnection(key: key)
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
        Task {
            // People who connected before sleep was read: the system asks them once, by itself, the first time they open
            // the updated app. Later they decide from the connect screen.
            if !store.sleepAutoAsked, await source.shouldAskSleep() {
                store.sleepAutoAsked = true
                try? await Task.sleep(nanoseconds: 1_500_000_000)   // let the first screen settle before the Health sheet
                await requestSleepAccess()
            } else {
                await runOnce(reason: "open")
            }
        }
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
        let api = api(session: session)
        // Connected with an older version (no key yet): get one first; offline = try again next time, upload nothing.
        guard let key = await ConnectionLifecycle.ensureKey(store, fetch: {
            if case .ok(let k) = await api.createConnection() { return k } else { return nil }
        }) else { return nil }
        let device = await MainActor.run { DeviceInfo(appVersion: AppConfig.version, os: UIDevice.current.systemVersion, model: UIDevice.current.model) }
        let sleep = SleepSync(hk: source, store: store, uploader: SleepUploader(api: api, key: key))
        let sync = SourceSync(hk: source, store: store, uploader: AppUploader(api: api, key: key), notifier: ActivityNotifier(), device: device,
                              extraDiagnostics: { await sleep.diagnostics() })
        let r = await sync.run()
        log.notice("sync reason=\(reason, privacy: .public) result=\(String(describing: r), privacy: .public)")
        if r == .otherAccount { stopTriggers() }   // the store is already cleared; stop observing
        DataRefresh.shared.afterRun(r)   // the open page re-fetches its data when this run changed something
        // Sleep goes after and apart: whatever the workouts did, and without changing their result.
        let slept = await sleep.run()
        log.notice("sleep reason=\(reason, privacy: .public) result=\(String(describing: slept), privacy: .public)")
        if slept == .otherAccount { stopTriggers() }
        if slept == .sent { DataRefresh.shared.listener?() }
        return r
    }
}

private struct SleepUploader: Uploader {
    let api: AppAPI
    let key: String
    func upload(_ body: [String: Any]) async -> UploadResult { await api.uploadSleep(body, connection: key) }
}

private struct AppUploader: Uploader {
    let api: AppAPI
    let key: String
    func upload(_ body: [String: Any]) async -> UploadResult { await api.uploadActivities(body, connection: key) }
}
