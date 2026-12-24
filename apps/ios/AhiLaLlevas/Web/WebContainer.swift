import SwiftUI
import WebKit
import OSLog
import Combine
import AhiCore

private let checkLog = Logger(subsystem: "com.ahilallevas.app", category: "check")

/// SwiftUI host. The brand background fills everything; the web view itself is pinned by Auto Layout
/// (see `WebViewController`), never left to intrinsic size (the recurring 0-height bug).
struct WebContainer: View {
    let session: String
    @ObservedObject private var settings = AppSettings.shared

    var body: some View {
        ZStack {
            Color(settings.palette.background).ignoresSafeArea()
            WebControllerHost(session: session, isLight: settings.isLight).ignoresSafeArea()   // the controller applies the safe area and keyboard itself
        }
        .preferredColorScheme(settings.colorScheme)
    }
}

private struct WebControllerHost: UIViewControllerRepresentable {
    let session: String
    let isLight: Bool
    func makeUIViewController(context: Context) -> WebViewController { WebViewController(session: session) }
    func updateUIViewController(_ vc: WebViewController, context: Context) { vc.applyTheme(isLight: isLight) }
}

/// Owns the single `WKWebView`: UA, cookie, bridge, links, downloads, back gesture.
final class WebViewController: UIViewController {
    private let base = AppConfig.baseURL
    private var webView: WKWebView!
    private var bridge: BridgeHandler!
    private var downloadFile: URL?
    private let session: String
    private var stripHeight: NSLayoutConstraint!
    private var liveWatch: AnyCancellable?

    init(session: String) {
        self.session = session
        super.init(nibName: nil, bundle: nil)
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(Palette.of(isLight: AppTheme.currentIsLight()).background)

        let config = WKWebViewConfiguration()
        config.applicationNameForUserAgent = AppURLs.applicationName(version: AppConfig.version)
        config.limitsNavigationsToAppBoundDomains = true   // required for the service worker (WKAppBoundDomains in Info.plist)
        config.allowsInlineMediaPlayback = true
        bridge = BridgeHandler(base: base, urlProvider: { [weak self] in self?.webView?.url?.absoluteString },
                               presenter: { [weak self] in self })
        config.userContentController.add(bridge, name: "AhiApp")
        config.userContentController.addUserScript(WKUserScript(
            source: BridgeCall.userScript(base: base), injectionTime: .atDocumentStart, forMainFrameOnly: true))

        let w = WKWebView(frame: .zero, configuration: config)
        w.translatesAutoresizingMaskIntoConstraints = false
        w.navigationDelegate = self
        w.uiDelegate = self
        w.allowsBackForwardNavigationGestures = true
        w.isOpaque = false
        w.backgroundColor = view.backgroundColor
        w.scrollView.backgroundColor = view.backgroundColor
        w.scrollView.contentInsetAdjustmentBehavior = .never   // the constraints below already respect the safe area
        #if DEBUG
        w.isInspectable = true
        #endif
        view.addSubview(w)
        // Fixed constraints: all four edges, below the status bar / above the home bar and the keyboard.
        // The "outing in progress" strip: height 0 (hidden) until an outing runs; the web view sits right below it.
        let strip = UIHostingController(rootView: OutingStripView(open: { [weak self] in self?.presentOuting() }))
        addChild(strip)
        strip.view.translatesAutoresizingMaskIntoConstraints = false
        strip.view.backgroundColor = .clear
        strip.view.clipsToBounds = true
        strip.safeAreaRegions = []
        view.addSubview(strip.view)
        strip.didMove(toParent: self)
        stripHeight = strip.view.heightAnchor.constraint(equalToConstant: OutingLive.shared.active ? OutingStrip.height : 0)
        NSLayoutConstraint.activate([
            strip.view.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            strip.view.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
            strip.view.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
            stripHeight,
            w.topAnchor.constraint(equalTo: strip.view.bottomAnchor),
            w.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
            w.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
            w.bottomAnchor.constraint(equalTo: view.keyboardLayoutGuide.topAnchor),
        ])
        webView = w
        liveWatch = OutingLive.shared.$active.receive(on: DispatchQueue.main).sink { [weak self] on in
            self?.stripHeight.constant = on ? OutingStrip.height : 0
        }
        w.accessibilityIdentifier = "web.view"

        // Pull-to-refresh: UIRefreshControl only fires with the page scrolled to the very top; release reloads like a browser.
        let refresh = UIRefreshControl()
        refresh.tintColor = UIColor(Palette.of(isLight: AppTheme.currentIsLight()).accent)
        refresh.addTarget(self, action: #selector(reloadPage), for: .valueChanged)
        w.scrollView.refreshControl = refresh
        w.scrollView.bounces = true

        // The app marker cookie goes in before the first load, on every start (contract section 1).
        setAppCookie { [weak self] in
            guard let self, let url = PushManager.takePending() ?? URL(string: self.base + (AppConfig.startPath ?? "")) else { return }
            self.webView.load(URLRequest(url: url))
        }
        NotificationCenter.default.addObserver(forName: PushManager.alertsAnswered, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.offerWatchIfNeeded() }
        }
        NotificationCenter.default.addObserver(forName: PushManager.opened, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self, let url = PushManager.takePending() else { return }
                self.webView.load(URLRequest(url: url))
            }
        }
    }

    // A native sync that changed data while the page is showing: the page re-fetches data.json quietly (no bar, no reload).
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        DataRefresh.shared.listener = { [weak self] in
            DispatchQueue.main.async { self?.webView?.evaluateJavaScript("window.AhiDatos && AhiDatos.refrescar()", completionHandler: nil) }
        }
        guard presentedViewController == nil else { return }
        offerWatchIfNeeded()
        // An outing that went up while the native screen covered the page: the page re-fetches its data.
        if OutingUploadSignal.uploaded { OutingUploadSignal.uploaded = false; DataRefresh.shared.listener?() }
        // Uploads that did not go up (no network, expired session) try again whenever the page shows.
        Task { @MainActor in if await OutingSync.uploadPending() { DataRefresh.shared.listener?() } }
        // Outing left unfinished (the app was closed): the screen opens on it, as on Android.
        if !openedPendingOuting {
            openedPendingOuting = true
            if OutingSync.hasPending() { presentOuting() }
        }
        OutingSync.refreshRules()
        OutingSync.syncMonito()
    }

    /// First start: offer «Connect your watch» once, after the system alerts dialog was answered (never over it).
    func offerWatchIfNeeded() {
        guard presentedViewController == nil, AppModel.shared.screen == .web,
              ConnectModel.canOfferWatch(web: true, alertsScreen: false, alertsDialogOpen: PushManager.alertsDialogOpen),
              ConnectModel.shouldOffer(offered: Sources.isOffered, connected: Sources.isConnected,
                                       availability: HkAvailability.of(healthDataAvailable: Sources.status() == .available)) else { return }
        Sources.markOffered()   // never twice, whatever the person does
        let screen = UIHostingController(rootView: ConnectView(offer: true, close: { [weak self] in self?.dismiss(animated: true) }))
        screen.modalPresentationStyle = .fullScreen
        present(screen, animated: true)
    }

    private var openedPendingOuting = false
    private var lastURL: URL?

    /// Pull to refresh: the web re-fetches its data in place (`AhiDatos.actualizar()`); a missing function, a `false` or no
    /// answer in `PullRefresh.timeout` seconds falls back to the full reload.
    @objc private func reloadPage() {
        refreshToken += 1
        let token = refreshToken
        let finish: (Any?) -> Void = { [weak self] result in
            guard let self, self.refreshToken == token else { return }
            self.refreshToken += 1   // answered: the timeout below must not fire
            if PullRefresh.needsReload(after: result) { self.reloadFully() } else { self.endRefreshing() }
        }
        webView.callAsyncJavaScript(PullRefresh.script, arguments: [:], in: nil, in: .page) { outcome in
            if case .success(let value) = outcome { finish(value) } else { finish(nil) }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + PullRefresh.timeout) { finish(nil) }
    }

    private var refreshToken = 0

    private func reloadFully() {
        if webView.url != nil, webView.url?.absoluteString != "about:blank" {
            webView.reload()
        } else if let target = PullRefresh.reloadTarget(current: nil, last: lastURL, base: base) {
            webView.load(URLRequest(url: target))
        }
    }

    private func endRefreshing() { webView?.scrollView.refreshControl?.endRefreshing() }

    /// The native outing screen, full screen over the page (`AhiApp.salir()`).
    func presentOuting() {
        guard presentedViewController == nil else { return }
        let host = UIHostingController(rootView: OutingView(close: { [weak self] in self?.dismiss(animated: true) }))
        host.modalPresentationStyle = .fullScreen
        host.view.backgroundColor = UIColor(Palette.of(isLight: AppTheme.currentIsLight()).background)
        present(host, animated: true)
    }

    override func viewWillDisappear(_ animated: Bool) {
        DataRefresh.shared.listener = nil
        super.viewWillDisappear(animated)
    }

    /// Native chrome follows the web's theme (the page itself is painted by the web).
    func applyTheme(isLight: Bool) {
        let bg = UIColor(Palette.of(isLight: isLight).background)
        overrideUserInterfaceStyle = isLight ? .light : .dark
        view.backgroundColor = bg
        webView?.backgroundColor = bg
        webView?.scrollView.backgroundColor = bg
    }

    private func setAppCookie(done: @escaping () -> Void) {
        guard let url = URL(string: base) else { return done() }
        // The app marker and the saved session (same value the web would have set) go in before the first load.
        let headers = [Startup.appCookie(version: AppConfig.version, base: base), Startup.sessionCookie(session, base: base)]
        let cookies = headers.flatMap { HTTPCookie.cookies(withResponseHeaderFields: ["Set-Cookie": $0], for: url) }
        let store = webView.configuration.websiteDataStore.httpCookieStore
        let group = DispatchGroup()
        for c in cookies { group.enter(); store.setCookie(c) { group.leave() } }
        group.notify(queue: .main, execute: done)
    }

    private var probeStarted = false

    /// DEBUG only (`-AHI_PROBE_JS`): waits for the first paint, then re-evaluates the script every 250 ms into `#ahi-probe`
    /// (`role=img`, `aria-label="probe:<result>"`). The element lives in the page: a reload removes it, a refresh in place keeps it.
    private func runProbe() {
        guard let script = AppConfig.probeScript, !probeStarted else { return }
        probeStarted = true
        let body = """
        for (let i = 0; i < 200 && (!document.body || document.body.classList.contains('cargando-app')); i++) {
          await new Promise((r) => setTimeout(r, 100));
        }
        const read = async () => { try { return String(await (async () => { \(script) })()); } catch (e) { return 'error:' + e.message; } };
        const mark = document.createElement('div');
        mark.id = 'ahi-probe';
        mark.setAttribute('role', 'img');
        mark.style.cssText = 'position:fixed;right:2px;top:120px;width:12px;height:12px;z-index:2147483647;background:#f0f';
        document.body.append(mark);
        const tick = async () => { mark.setAttribute('aria-label', 'probe:' + await read()); };
        await tick();
        setInterval(tick, 250);
        return 'started';
        """
        webView.callAsyncJavaScript(body, arguments: [:], in: nil, in: .page) { _ in }
    }

    /// DEBUG self-check: written to the unified log (category `check`), read with `simctl spawn booted log show`.
    private func runSelfCheck(after url: URL?) {
        guard AppConfig.selfCheck else { return }
        let js = "JSON.stringify({w: innerWidth, h: innerHeight, puente: !!window.AhiApp, path: location.pathname, app: !!document.querySelector('[data-app], .app-mode')})"
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) { [weak self] in
            guard let self else { return }
            self.webView.configuration.websiteDataStore.httpCookieStore.getAllCookies { cookies in
                let marks = cookies.filter { $0.name == "ahi_app" }.map { "\($0.name)=\($0.value) httpOnly=\($0.isHTTPOnly) secure=\($0.isSecure)" }
                checkLog.notice("selfcheck cookies=\(marks, privacy: .public)")
            }
            self.webView.evaluateJavaScript(js) { result, error in
                let screen = UIScreen.main.bounds.size
                let frame = self.webView.frame.size
                checkLog.notice("selfcheck url=\(url?.absoluteString ?? "-", privacy: .public) js=\(String(describing: result), privacy: .public) error=\(String(describing: error), privacy: .public) webview=\(Int(frame.width))x\(Int(frame.height)) screen=\(Int(screen.width))x\(Int(screen.height)) ua=\(self.webView.value(forKey: "userAgent") as? String ?? "-", privacy: .public)")
            }
        }
    }
}

// MARK: - Navigation, links, downloads

extension WebViewController: WKNavigationDelegate, WKDownloadDelegate {
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        // about:blank and similar in-page schemes stay; same site opens inside; everything else goes to Safari.
        if url.scheme == "about" { return decisionHandler(.allow) }
        // The web's entry page means the session expired: back to the native entry screen.
        if Startup.isEntry(url.absoluteString, base: base) {
            Task { @MainActor in AppModel.shared.signOut() }
            return decisionHandler(.cancel)
        }
        if AppURLs.isInternal(url.absoluteString, base: base) { return decisionHandler(.allow) }
        UIApplication.shared.open(url)
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let disposition = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        let attachment = disposition.lowercased().hasPrefix("attachment")
        decisionHandler(attachment || !response.canShowMIMEType ? .download : .allow)
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        lastURL = webView.url
        endRefreshing()
        runSelfCheck(after: webView.url)
        runProbe()
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        checkLog.error("navigation failed: \(error.localizedDescription, privacy: .public)")
        endRefreshing()
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        checkLog.error("provisional navigation failed: \(error.localizedDescription, privacy: .public)")
        endRefreshing()
    }

    // Downloads (e.g. "my data"): temp file, then the share sheet ("Save to Files").
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let file = dir.appendingPathComponent(suggestedFilename.isEmpty ? "download" : suggestedFilename)
        downloadFile = file
        completionHandler(file)
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let file = downloadFile else { return }
        downloadFile = nil
        present(UIActivityViewController(activityItems: [file], applicationActivities: nil), animated: true)
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        checkLog.error("download failed: \(error.localizedDescription, privacy: .public)")
    }
}

extension WebViewController: WKUIDelegate {
    // target=_blank and window.open: same site loads in place, others go to Safari.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard let url = action.request.url else { return nil }
        if AppURLs.isInternal(url.absoluteString, base: base) { webView.load(action.request) } else { UIApplication.shared.open(url) }
        return nil
    }
    // The photo picker for <input type=file> is native to WKWebView (NSCameraUsageDescription covers the camera option).
}

// MARK: - JS bridge

/// Receives `window.AhiApp.*` calls. Only the base site may use it (checked on every message, like `Urls.puedeUsarPuente`).
final class BridgeHandler: NSObject, WKScriptMessageHandler {
    private let base: String
    private let urlProvider: () -> String?
    private let presenter: () -> UIViewController?

    init(base: String, urlProvider: @escaping () -> String?, presenter: @escaping () -> UIViewController?) {
        self.base = base; self.urlProvider = urlProvider; self.presenter = presenter
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        let sender = message.frameInfo.request.url?.absoluteString ?? urlProvider()
        guard AppURLs.canUseBridge(sender, base: base), let call = BridgeCall.parse(message.body) else { return }
        switch call {
        case .share(let text, let url):
            guard let content = BridgeCall.shareContent(text: text, url: url) else { return }
            presenter()?.present(UIActivityViewController(activityItems: [content], applicationActivities: nil), animated: true)
        case .haptic(let kind):
            Task { @MainActor in Haptics.play(kind) }
        case .connectWatch:
            Task { @MainActor in
                guard let host = self.presenter() else { return }
                let screen = UIHostingController(rootView: ConnectView(close: { [weak host] in host?.dismiss(animated: true) }))
                host.present(screen, animated: true)
            }
        case .outing:
            Task { @MainActor in (self.presenter() as? WebViewController)?.presentOuting() }
        case .sessionClosed:
            Task { @MainActor in AppModel.shared.signOut() }
        case .language(let code):
            Task { @MainActor in AppSettings.shared.setLanguage(code) }
        case .theme(let theme):
            Task { @MainActor in AppSettings.shared.setTheme(theme) }
        }
    }
}

/// Plays the pulses of `AhiApp.vibra` with UIKit's feedback generators (the system's haptics setting applies by itself).
@MainActor
enum Haptics {
    static func play(_ kind: HapticKind) {
        for step in kind.pulses {
            DispatchQueue.main.asyncAfter(deadline: .now() + step.delay) {
                switch step.pulse {
                case .lightImpact: UIImpactFeedbackGenerator(style: .light).impactOccurred()
                case .mediumImpact: UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                case .success: UINotificationFeedbackGenerator().notificationOccurred(.success)
                }
            }
        }
    }
}
