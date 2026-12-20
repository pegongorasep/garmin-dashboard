import Foundation
import AhiCore

/// Where the app keeps what the outing needs, and the API client with the saved session.
enum OutingSupport {
    /// Application Support (not backed up as Documents, survives launches): `outings/` and `monito/` live here.
    static var baseDir: URL {
        let u = (try? FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true))
            ?? FileManager.default.temporaryDirectory
        return u
    }

    static var monito: MonitoFolder { MonitoFolder(base: baseDir) }

    static func api(session: String? = SessionStore.read()) -> AppAPI {
        AppAPI(base: AppConfig.baseURL, transport: URLSessionTransport(
            userAgent: AppURLs.applicationName(version: AppConfig.version), session: session))
    }

    // MARK: GPS numbers (kept in UserDefaults; `GpsRulesStore` on Android)

    private static let rulesKey = "outing.gps_rules"

    /// What a new outing starts with: the saved numbers, or the compiled defaults.
    static func currentRules() -> OutingRules {
        guard let data = UserDefaults.standard.data(forKey: rulesKey),
              let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return OutingRules() }
        return GpsRulesJSON.parse(j) ?? OutingRules()
    }

    static func saveRules(_ r: OutingRules) {
        if let data = try? JSONSerialization.data(withJSONObject: GpsRulesJSON.toJSON(r)) { UserDefaults.standard.set(data, forKey: rulesKey) }
    }

    // MARK: Monito choice (the zone is remembered on the device)

    private static let zoneKey = "outing.monito_zone"
    static var savedZone: String? {
        get { UserDefaults.standard.string(forKey: zoneKey) }
        set { UserDefaults.standard.set(newValue, forKey: zoneKey) }
    }
}

/// Background chores of the native outing: fresh numbers and monito package, and uploads that did not go up.
/// Everything is silent on error and never blocks anything (ports of `GpsRulesStore.refresh`, `MonitoPaquete.sincronizar`,
/// `SubidaSalida.reencolarPendientes`).
@MainActor
enum OutingSync {
    private static var syncingMonito = false
    private static var syncingRules = false
    private static var uploading = false

    /// Bumped each time a new monito package lands: an open outing screen reloads its overlay.
    static let monitoInstalled = Notification.Name("OutingMonitoInstalled")

    static func refreshRules() {
        guard !syncingRules else { return }
        syncingRules = true
        Task {
            if case .ok(let r) = await OutingSupport.api(session: nil).gpsRules() { OutingSupport.saveRules(r) }
            syncingRules = false
        }
    }

    static func syncMonito() {
        guard !syncingMonito, let session = SessionStore.read() else { return }
        syncingMonito = true
        Task {
            defer { syncingMonito = false }
            let api = OutingSupport.api(session: session)
            let folder = OutingSupport.monito
            guard case .ok(let remote) = await api.monitoHash(), MonitoRules.shouldDownload(remote: remote, local: folder.hash()),
                  case .ok(let package) = await api.monitoPackage() else { return }
            if folder.install(package) { NotificationCenter.default.post(name: monitoInstalled, object: nil) }
        }
    }

    /// Everything saved that did not go up (restart, expired session). Returns true when something uploaded.
    @discardableResult
    static func uploadPending() async -> Bool {
        guard !uploading, let session = SessionStore.read() else { return false }
        uploading = true
        defer { uploading = false }
        return await OutingUploader.uploadPending(base: OutingSupport.baseDir, api: OutingSupport.api(session: session)) > 0
    }

    /// An outing is waiting on disk that was not finished or not yet saved: the screen opens on it when the app opens.
    static func hasPending() -> Bool {
        OutingFolder.all(OutingSupport.baseDir).contains { f in f.readState().map { !($0.isFinished && $0.saved) } == true }
    }
}
