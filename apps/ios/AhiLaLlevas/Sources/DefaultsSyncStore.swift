import Foundation
import AhiCore

/// The sync state kept in `UserDefaults` (port of Android `PrefsSyncStore`). Survives launches and background wake-ups.
final class DefaultsSyncStore: SyncStore {
    private let d: UserDefaults
    private func key(_ k: String) -> String { "sources.\(k)" }

    init(_ defaults: UserDefaults = .standard) { d = defaults }

    private func date(_ k: String) -> Date? { d.object(forKey: key(k)) == nil ? nil : Date(timeIntervalSince1970: d.double(forKey: key(k))) }
    private func set(_ k: String, _ v: Date?) { if let v { d.set(v.timeIntervalSince1970, forKey: key(k)) } else { d.removeObject(forKey: key(k)) } }
    private func set(_ k: String, _ v: String?) { if let v { d.set(v, forKey: key(k)) } else { d.removeObject(forKey: key(k)) } }

    var connected: Bool { get { d.bool(forKey: key("connected")) } set { d.set(newValue, forKey: key("connected")) } }
    var token: String? { get { d.string(forKey: key("token")) } set { set("token", newValue) } }
    var tokenKinds: String? { get { d.string(forKey: key("tokenKinds")) } set { set("tokenKinds", newValue) } }
    var sentIds: [String] { get { d.stringArray(forKey: key("sentIds")) ?? [] } set { d.set(newValue, forKey: key("sentIds")) } }
    var rescanSince: Date? { get { date("rescanSince") } set { set("rescanSince", newValue) } }
    var sleepRescanSince: Date? { get { date("sleepRescanSince") } set { set("sleepRescanSince", newValue) } }
    var rescanId: Int? { get { d.object(forKey: key("rescanId")) as? Int } set { if let newValue { d.set(newValue, forKey: key("rescanId")) } else { d.removeObject(forKey: key("rescanId")) } } }
    /// The numbers and switches the server sent. Kept in the server's own shape, as text; survives a disconnect and an account change.
    var syncConfig: SyncConfig {
        get {
            guard let text = d.string(forKey: key("syncConfig")),
                  let stored = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [String: Any] else { return SyncConfig() }
            return SyncConfig.parse(["fuentes": stored])
        }
        set {
            let data = try? JSONSerialization.data(withJSONObject: newValue.stored(), options: [.sortedKeys])
            d.set(data.flatMap { String(data: $0, encoding: .utf8) }, forKey: key("syncConfig"))
        }
    }
    var diagnosticId: Int? {
        get { d.object(forKey: key("diagnosticId")) as? Int }
        set { if let newValue { d.set(newValue, forKey: key("diagnosticId")) } else { d.removeObject(forKey: key("diagnosticId")) } }
    }
    var lastSuccess: Date? { get { date("lastSuccess") } set { set("lastSuccess", newValue) } }
    var lastError: String? { get { d.string(forKey: key("lastError")) } set { set("lastError", newValue) } }
    var lastReportedError: String? { get { d.string(forKey: key("lastReportedError")) } set { set("lastReportedError", newValue) } }
    var connectedAt: Date? { get { date("connectedAt") } set { set("connectedAt", newValue) } }
    var origins: [String] { get { d.stringArray(forKey: key("origins")) ?? [] } set { d.set(newValue, forKey: key("origins")) } }

    /// The connection key is a credential for uploads: kept in the Keychain like the session, not in defaults.
    var connectionKey: String? { get { ConnectionKeyStore.read() } set { if let newValue { ConnectionKeyStore.save(newValue) } else { ConnectionKeyStore.delete() } } }
    /// The first-start watch offer was shown for this account. Not part of the sync state: survives a plain disconnect.
    var offered: Bool { get { d.bool(forKey: key("offered")) } set { d.set(newValue, forKey: key("offered")) } }

    var sleepSent: Bool { get { d.bool(forKey: key("sleepSent")) } set { d.set(newValue, forKey: key("sleepSent")) } }

    /// The Health sheet for sleep and HRV was shown by itself once after updating (never twice).
    var sleepAutoAsked: Bool { get { d.bool(forKey: key("sleepAutoAsked")) } set { d.set(newValue, forKey: key("sleepAutoAsked")) } }

    /// True once `enableBackgroundDelivery` succeeded (diagnostic).
    var backgroundDelivery: Bool { get { d.bool(forKey: key("backgroundDelivery")) } set { d.set(newValue, forKey: key("backgroundDelivery")) } }
}
