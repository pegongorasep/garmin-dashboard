import Foundation

public enum EntryStep: Equatable { case start, email, code }

public enum EntryFailure: Equatable { case network, code, limit, email, google }

/// Pure state of the native entry screen (port of the Android `Entrada` state: INICIO -> CORREO -> CODIGO).
public struct EntryState: Equatable {
    public var step: EntryStep = .start
    public var email = ""
    public var code = ""
    public var failure: EntryFailure?
    public var busy = false
    public var resent = false

    public init() {}

    public var trimmedEmail: String { email.trimmingCharacters(in: .whitespacesAndNewlines) }

    public mutating func showEmail() { step = .email; failure = nil }
    public mutating func back() { step = .start; failure = nil }
    public mutating func changeEmail() { step = .email; failure = nil }
    public mutating func setEmail(_ text: String) { email = text; failure = nil }
    public mutating func setCode(_ text: String) { code = Startup.codeOnly(text); failure = nil }

    /// Starts a request; false (and nothing changes) while another one runs.
    public mutating func begin() -> Bool {
        if busy { return false }
        busy = true; failure = nil
        return true
    }

    /// Checks the email before asking for a code; sets `.email` and returns false if it is not valid.
    public mutating func emailIsAskable() -> Bool {
        if Startup.isValidEmail(email) { return true }
        failure = .email
        return false
    }

    /// Checks the 6 digits before signing in; sets `.code` and returns false otherwise.
    public mutating func codeIsComplete() -> Bool {
        if code.count == 6 { return true }
        failure = .code
        return false
    }

    /// Result of asking for a code. `fromCodeStep` = a resend: stay on the code screen and mark it.
    public mutating func codeRequested(_ result: ApiResult<Bool>, fromCodeStep: Bool) {
        busy = false
        switch result {
        case .ok:
            if fromCodeStep { resent = true } else { step = .code; code = ""; resent = false }
        case .limit: failure = .limit
        default: failure = .network
        }
    }

    /// Result of signing in; returns the session when it worked. `bad` is what a 4xx means here (`.code` or `.google`).
    public mutating func signedIn(_ result: ApiResult<Session>, bad: EntryFailure) -> Session? {
        busy = false
        switch result {
        case .ok(let s): return s
        case .invalid: failure = bad
        case .limit: failure = .limit
        case .network: failure = .network
        }
        return nil
    }

    /// Google ended without a token: a cancel changes nothing; a failure shows the Google message.
    public mutating func googleEnded(cancelled: Bool) {
        busy = false
        if !cancelled { failure = .google }
    }
}
