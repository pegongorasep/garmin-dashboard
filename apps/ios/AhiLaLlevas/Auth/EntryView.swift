import SwiftUI
import OSLog
import AhiCore

private let entryLog = Logger(subsystem: "com.ahilallevas.app", category: "check")

// Colors from diseno/tokens.json (dark theme), same as Android.
private enum Palette {
    static let background = Color(red: 0x11 / 255, green: 0x1a / 255, blue: 0x24 / 255)
    static let surface = Color(red: 0x1a / 255, green: 0x25 / 255, blue: 0x32 / 255)
    static let ink = Color(red: 0xe9 / 255, green: 0xee / 255, blue: 0xf4 / 255)
    static let ink2 = Color(red: 0xc0 / 255, green: 0xcb / 255, blue: 0xd8 / 255)
    static let accent = Color(red: 0x52 / 255, green: 0xcf / 255, blue: 0xc2 / 255)
    static let error = Color(red: 1, green: 0x8a / 255, blue: 0x80 / 255)
}

private func tr(_ key: String) -> String { NSLocalizedString(key, comment: "") }

/// Language sent with the code request so the email arrives in it (I4 replaces this with `AppLanguage`).
private var emailLanguage: String { Locale.preferredLanguages.first?.hasPrefix("en") == true ? "en" : "es" }

/// Native entry screen: Google or email -> code (port of Android `Entrada`).
struct EntryView: View {
    @State private var state = EntryState()
    @FocusState private var focus: Bool
    private let api = AppAPI(base: AppConfig.baseURL, transport: URLSessionTransport(
        userAgent: AppURLs.applicationName(version: AppConfig.version)))

    var body: some View {
        ZStack {
            Palette.background.ignoresSafeArea()
            ScrollView {
                VStack(spacing: 0) {
                    Logo().frame(width: 88, height: 88).padding(.top, 32)
                    Text("Ahí la Llevas").font(.system(size: 28, weight: .bold)).foregroundStyle(Palette.ink).padding(.top, 12)
                        .accessibilityIdentifier("entry.title")
                    Spacer().frame(height: 32)
                    switch state.step {
                    case .start: start
                    case .email: emailStep
                    case .code: codeStep
                    }
                    if let f = state.failure {
                        Text(message(f)).font(.system(size: 14)).foregroundStyle(Palette.error)
                            .multilineTextAlignment(.center).padding(.top, 12)
                            .accessibilityIdentifier("entry.error.\(String(describing: f))")
                    }
                    Spacer().frame(height: 32)
                }
                .padding(.horizontal, 28)
                .frame(maxWidth: .infinity)
            }
            .scrollBounceBehavior(.basedOnSize)
            .accessibilityIdentifier("entry.screen")
        }
        .onChange(of: state) { log($0) }
        .onAppear { log(state); autoDriveForSelfCheck() }
    }

    // MARK: steps

    @ViewBuilder private var start: some View {
        if GoogleLogin.isAvailable {
            filled("entry.google", id: "entry.google") { signInWithGoogle() }
            Spacer().frame(height: 12)
            bordered("entry.email", id: "entry.email") { state.showEmail() }
        } else {
            filled("entry.email", id: "entry.email") { state.showEmail() }
        }
    }

    @ViewBuilder private var emailStep: some View {
        heading("entry.email.title")
        Spacer().frame(height: 16)
        field(text: Binding(get: { state.email }, set: { state.setEmail($0) }), label: "entry.email.field",
              keyboard: .emailAddress, center: false, id: "entry.email.field")
        Spacer().frame(height: 16)
        filled("entry.send_code", id: "entry.send_code") { askCode(resend: false) }
        plain("entry.back", color: Palette.ink2, id: "entry.back") { state.back() }
    }

    @ViewBuilder private var codeStep: some View {
        heading("entry.code.title")
        Text(String(format: tr("entry.code.notice"), state.trimmedEmail)).font(.system(size: 14))
            .foregroundStyle(Palette.ink2).multilineTextAlignment(.center).padding(.top, 8)
            .accessibilityIdentifier("entry.code.notice")
        Spacer().frame(height: 16)
        field(text: Binding(get: { state.code }, set: { state.setCode($0) }), label: "entry.code.field",
              keyboard: .numberPad, center: true, id: "entry.code.field")
        Spacer().frame(height: 16)
        filled("entry.enter", id: "entry.enter") { enter() }
        plain(state.resent ? "entry.resent" : "entry.resend", color: Palette.accent, id: "entry.resend") { askCode(resend: true) }
            .disabled(state.busy)
        plain("entry.change_email", color: Palette.ink2, id: "entry.change_email") { state.changeEmail() }
    }

    // MARK: actions

    private func askCode(resend: Bool) {
        guard state.emailIsAskable(), state.begin() else { return }
        let email = state.trimmedEmail
        Task {
            let r = await api.requestCode(email: email, language: emailLanguage)
            state.codeRequested(r, fromCodeStep: resend)
        }
    }

    private func enter() {
        guard state.codeIsComplete(), state.begin() else { return }
        let (email, code) = (state.trimmedEmail, state.code)
        Task {
            let r = await api.enter(email: email, code: code)
            if let s = state.signedIn(r, bad: .code) { AppModel.shared.signIn(s) }
        }
    }

    private func signInWithGoogle() {
        guard state.begin() else { return }
        Task {
            switch await api.nonce() {
            case .ok(let nonce):
                switch await GoogleLogin.requestToken(nonce: nonce) {
                case .token(let t):
                    if let s = state.signedIn(await api.google(idToken: t, nonce: nonce), bad: .google) {
                        AppModel.shared.signIn(s)
                    }
                case .cancelled: state.googleEnded(cancelled: true)
                case .failed: state.googleEnded(cancelled: false)
                }
            case .limit: _ = state.signedIn(.limit, bad: .google)
            default: _ = state.signedIn(.network, bad: .google)
            }
        }
    }

    private func message(_ f: EntryFailure) -> String {
        switch f {
        case .network: return tr("entry.error.network")
        case .code: return tr("entry.error.code")
        case .limit: return tr("entry.error.limit")
        case .email: return tr("entry.error.email")
        case .google: return tr("entry.error.google")
        }
    }

    // MARK: debug self-check

    private func log(_ s: EntryState) {
        guard AppConfig.selfCheck else { return }
        entryLog.notice("selfcheck entry step=\(String(describing: s.step), privacy: .public) failure=\(String(describing: s.failure), privacy: .public) busy=\(s.busy) google=\(GoogleLogin.isAvailable) email=\(s.trimmedEmail, privacy: .public)")
    }

    /// DEBUG: `-AHI_AUTO_EMAIL a@b.test` types the email and asks for the code, to check the flow without a UI test.
    private func autoDriveForSelfCheck() {
        #if DEBUG
        let args = CommandLine.arguments
        guard AppConfig.selfCheck, let i = args.firstIndex(of: "-AHI_AUTO_EMAIL"), i + 1 < args.count, state.step == .start else { return }
        state.showEmail(); state.setEmail(args[i + 1]); askCode(resend: false)
        #endif
    }

    // MARK: pieces

    private func heading(_ key: String) -> some View {
        Text(tr(key)).font(.system(size: 20, weight: .semibold)).foregroundStyle(Palette.ink)
    }

    private func filled(_ key: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(tr(key)).font(.system(size: 16, weight: .semibold)).frame(maxWidth: .infinity, minHeight: 52)
        }
        .buttonStyle(.plain)
        .foregroundStyle(state.busy ? Palette.ink2 : Palette.background)
        .background(state.busy ? Palette.surface : Palette.accent, in: RoundedRectangle(cornerRadius: 26))
        .disabled(state.busy)
        .accessibilityIdentifier(id)
    }

    private func bordered(_ key: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(tr(key)).font(.system(size: 16)).frame(maxWidth: .infinity, minHeight: 52)
        }
        .buttonStyle(.plain)
        .foregroundStyle(Palette.ink)
        .overlay(RoundedRectangle(cornerRadius: 26).stroke(Palette.ink2, lineWidth: 1))
        .disabled(state.busy)
        .accessibilityIdentifier(id)
    }

    private func plain(_ key: String, color: Color, id: String, action: @escaping () -> Void) -> some View {
        Button(tr(key), action: action).foregroundStyle(color).frame(minHeight: 44).accessibilityIdentifier(id)
    }

    private func field(text: Binding<String>, label: String, keyboard: UIKeyboardType, center: Bool, id: String) -> some View {
        TextField("", text: text, prompt: Text(tr(label)).foregroundStyle(Palette.ink2))
            .keyboardType(keyboard)
            .textContentType(keyboard == .emailAddress ? .emailAddress : .oneTimeCode)
            .textInputAutocapitalization(.never).autocorrectionDisabled()
            .multilineTextAlignment(center ? .center : .leading)
            .font(.system(size: 20)).tracking(center ? 6 : 0)
            .foregroundStyle(Palette.ink).tint(Palette.accent)
            .focused($focus)
            .padding(.horizontal, 14).frame(minHeight: 56)
            .background(Palette.surface, in: RoundedRectangle(cornerRadius: 4))
            .overlay(RoundedRectangle(cornerRadius: 4).stroke(focus ? Palette.accent : Palette.ink2, lineWidth: 1))
            .accessibilityLabel(tr(label))
            .accessibilityIdentifier(id)
    }
}

/// The 5-bar logo (same bars as Android's `Logo`, viewport 108).
private struct Logo: View {
    var body: some View {
        Canvas { ctx, size in
            let k = size.width / 108
            // x, y, height of each bar (width 8), offset -4,-2 like the icon.
            for (x, y, h) in [(30.0, 60.0, 18.0), (42, 52, 26), (54, 40, 38), (66, 48, 30), (78, 56, 22)] {
                ctx.fill(Path(CGRect(x: (x - 4) * k, y: (y - 2) * k, width: 8 * k, height: h * k)), with: .color(Palette.accent))
            }
        }
    }
}
