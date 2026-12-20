import SwiftUI
import WebKit
import AhiCore

/// «¿Es tu primera vez?» (docs/CONTRATO_APP.md): the site's own page in a web view, with no session. The web side ends on
/// `/app/listo?c=<liga>`; that navigation is intercepted and the one-use `liga` is traded for the session (`POST /api/app/liga`),
/// exactly like any other sign-in. «Volver» closes it (nothing was created).
struct NewAccountView: View {
    let url: URL
    let api: AppAPI
    let palette: UIPalette
    let backTitle: String
    let close: () -> Void
    @State private var failed = false

    var body: some View {
        VStack(spacing: 0) {
            NewAccountWeb(url: url, onHandoff: { handoff in
                Task { @MainActor in
                    if case .ok(let session) = await api.handoff(liga: handoff.liga) {
                        if let next = handoff.next { PushManager.pendingURL = AppConfig.baseURL.trimmingSuffix("/") + next }
                        AppModel.shared.signIn(session)
                    } else { failed = true }
                }
            })
            .frame(maxWidth: .infinity, maxHeight: .infinity)   // fixed by the layout, never by the page's own size
            if failed { Text("⚠︎").foregroundStyle(palette.error).accessibilityIdentifier("newaccount.error") }
            Button(backTitle, action: close).foregroundStyle(palette.ink2).frame(minHeight: 44)
                .accessibilityIdentifier("newaccount.back")
        }
        .background(palette.background.ignoresSafeArea())
    }
}

private extension String {
    func trimmingSuffix(_ s: String) -> String { hasSuffix(s) ? String(dropLast(s.count)) : self }
}

private struct NewAccountWeb: UIViewRepresentable {
    let url: URL
    let onHandoff: (NewAccountHandoff) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(onHandoff: onHandoff) }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.applicationNameForUserAgent = AppURLs.applicationName(version: AppConfig.version)   // the server recognises the app by it
        let w = WKWebView(frame: .zero, configuration: config)
        w.autoresizingMask = [.flexibleWidth, .flexibleHeight]   // SwiftUI sizes it; never its intrinsic size
        w.navigationDelegate = context.coordinator
        w.isOpaque = false
        w.accessibilityIdentifier = "newaccount.web"
        // The app marker cookie (contract section 1), as in the main web view.
        let cookie = HTTPCookie(properties: [.domain: URL(string: AppConfig.baseURL)?.host ?? "", .path: "/", .name: "ahi_app",
                                             .value: "ios/\(AppConfig.version)", .secure: AppConfig.baseURL.hasPrefix("https://") ? "TRUE" : "FALSE"])
        let load: @MainActor @Sendable () -> Void = { _ = w.load(URLRequest(url: url)) }
        if let cookie { w.configuration.websiteDataStore.httpCookieStore.setCookie(cookie, completionHandler: load) } else { load() }
        return w
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}

    final class Coordinator: NSObject, WKNavigationDelegate {
        let onHandoff: (NewAccountHandoff) -> Void
        private var handled = false
        init(onHandoff: @escaping (NewAccountHandoff) -> Void) { self.onHandoff = onHandoff }

        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url else { return decisionHandler(.cancel) }
            if url.scheme == "about" { return decisionHandler(.allow) }
            if let handoff = NewAccountHandoff.parse(url.absoluteString, base: AppConfig.baseURL) {
                if !handled { handled = true; onHandoff(handoff) }
                return decisionHandler(.cancel)
            }
            // Never leave the site inside this view.
            decisionHandler(AppURLs.isInternal(url.absoluteString, base: AppConfig.baseURL) ? .allow : .cancel)
        }
    }
}
