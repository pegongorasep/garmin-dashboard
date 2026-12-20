import Foundation

public enum EntryStep: Equatable { case start, email, code }

public enum EntryFailure: Equatable { case offline, timeout, server, code, limit, email, google, apple }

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
        case .ok(true):
            if fromCodeStep { resent = true } else { step = .code; code = ""; resent = false }
        case .ok(false): failure = .server
        default: failure = Self.failure(of: result, bad: .server)
        }
    }

    /// Failure to show for a result that is not a success; `bad` is what a 4xx means here.
    public static func failure<T: Equatable>(of result: ApiResult<T>, bad: EntryFailure) -> EntryFailure {
        switch result {
        case .ok, .invalid: return bad
        case .limit: return .limit
        case .offline: return .offline
        case .timeout: return .timeout
        case .server, .network: return .server
        }
    }

    /// Result of signing in; returns the outcome (a session, or «ask first» for a new account) when it worked. `bad` is what a 4xx means here (`.code` or `.google`).
    public mutating func signedIn(_ result: ApiResult<EntryOutcome>, bad: EntryFailure) -> EntryOutcome? {
        busy = false
        switch result {
        case .ok(let s): return s
        default: failure = Self.failure(of: result, bad: bad)
        }
        return nil
    }

    /// Apple ended without a token: a cancel changes nothing; a failure shows the Apple message.
    public mutating func appleEnded(cancelled: Bool) {
        busy = false
        if !cancelled { failure = .apple }
    }

    /// A step before the real call failed (e.g. the nonce): stop busy and show why.
    public mutating func failed<T: Equatable>(_ result: ApiResult<T>, bad: EntryFailure) {
        busy = false
        failure = Self.failure(of: result, bad: bad)
    }

    /// Google ended without a token: a cancel changes nothing; a failure shows the Google message.
    public mutating func googleEnded(cancelled: Bool) {
        busy = false
        if !cancelled { failure = .google }
    }
}
