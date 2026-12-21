import Foundation

/// Apple Health on this device (port of Android `HcAvailability`; iPads without Health and restricted devices are unavailable).
public enum HkAvailability: Equatable {
    case unavailable
    case available

    public static func of(healthDataAvailable: Bool) -> HkAvailability { healthDataAvailable ? .available : .unavailable }
}

/// What the «Connect your watch» screen shows (port of Android `ConnectStep`).
public enum ConnectStep: Equatable {
    /// Health does not exist on this device: nothing to connect.
    case unsupported
    /// Explanation and the «Connect» button.
    case intro
    /// Connected, but the last run found no workout permission (iOS never says what was denied; the sync does).
    case permissionDenied
    case connected
}

/// What the first-start offer shows (port of Android `OfferScreen`; the connect steps are the normal screen).
public enum OfferScreen: Equatable {
    /// «¿Tienes un reloj inteligente?»: yes / no.
    case question
    /// The connect screen (Apple Health permission), driven by `ConnectStep`.
    case steps
    /// Connected: «¡Listo!» + «Seguir».
    case done
}

/// Which error to show in plain words (the text lives in the string catalog).
public enum ConnectErrorKind: Equatable { case noPermission, health, network, session, limit, server, rejected, other }

/// How long ago something happened, as a number and a unit (the text lives in the string catalog).
public struct Ago: Equatable {
    public enum Unit: Equatable { case now, minutes, hours, days }
    public var unit: Unit
    public var n: Int
    public init(_ unit: Unit, _ n: Int) { self.unit = unit; self.n = n }
}

/// Known apps behind a source bundle identifier; anything else is shown by its identifier.
public enum KnownApp: String {
    case garmin = "Garmin Connect"
    case apple = "Apple Health"
    case fitbit = "Fitbit"
}

/// The decisions of the connect screen, free of UIKit so the package tests cover them (port of Android `ConnectModel`).
public enum ConnectModel {
    public static func step(availability: HkAvailability, connected: Bool, lastError: String?) -> ConnectStep {
        guard availability == .available else { return .unsupported }
        guard connected else { return .intro }
        return errorKind(lastError) == .noPermission ? .permissionDenied : .connected
    }

    /// After the Health sheet: iOS only says whether the request ran, never what was granted, so connect when it ran
    /// (a denied workout permission shows up as `permissionDenied` after the first run).
    public static func shouldConnect(requested: Bool) -> Bool { requested }

    /// The first-start offer: once ever, only when there is something to connect and the person has not already.
    public static func shouldOffer(offered: Bool, connected: Bool, availability: HkAvailability) -> Bool {
        !offered && !connected && availability != .unavailable
    }

    /// The watch offer opens only on the web screen, and never while the system alerts dialog is up.
    public static func canOfferWatch(web: Bool, alertsScreen: Bool, alertsDialogOpen: Bool) -> Bool {
        web && !alertsScreen && !alertsDialogOpen
    }

    /// First-start offer: the question first; «yes» shows the connect steps; once connected, the done screen.
    public static func offerScreen(step: ConnectStep, wantsConnect: Bool) -> OfferScreen {
        if step == .connected { return .done }
        return wantsConnect ? .steps : .question
    }

    /// After the Health sheet: a request that did not run goes back to the question.
    public static func wantsConnectAfter(requested: Bool, before: Bool) -> Bool { shouldConnect(requested: requested) ? before : false }

    /// «No tengo»: the offer stays marked as shown and the screen closes (returns true = finish).
    public static func noWatch(store: SyncStore) -> Bool {
        store.offered = true
        return true
    }

    public static func ago(now: Date, then: Date) -> Ago {
        let m = Int(now.timeIntervalSince(then) / 60)
        switch m {
        case ..<2: return Ago(.now, 0)
        case ..<120: return Ago(.minutes, m)
        case ..<(48 * 60): return Ago(.hours, m / 60)
        default: return Ago(.days, m / (24 * 60))
        }
    }

    /// Maps the error codes of `SourceSync` and the uploader to something a person understands. Nil/blank = no error.
    public static func errorKind(_ code: String?) -> ConnectErrorKind? {
        guard let code, !code.trimmingCharacters(in: .whitespaces).isEmpty else { return nil }
        switch code {
        case "no_permission", "security": return .noPermission
        case "hk_unavailable": return .health
        case "red", "io": return .network
        case "sesion": return .session
        case "limite": return .limit
        case "respuesta": return .server
        default:
            if code.hasPrefix("http_5") { return .server }
            if code.hasPrefix("http_4") { return .rejected }
            return .other
        }
    }

    public static func knownApp(_ bundle: String) -> KnownApp? {
        if bundle.hasPrefix("com.garmin") { return .garmin }
        if bundle.hasPrefix("com.apple.health") { return .apple }
        if bundle.hasPrefix("com.fitbit") { return .fitbit }
        return nil
    }

    /// The name to show for a source: the known app's, or the identifier itself.
    public static func appLabel(_ bundle: String) -> String { knownApp(bundle)?.rawValue ?? bundle }
}
