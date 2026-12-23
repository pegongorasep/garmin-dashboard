import SwiftUI
import AhiCore

/// Checks for a newer build (launch, return to foreground, at most every 10 minutes) and shows the prompt over everything.
/// Network failures show nothing: the app is never blocked offline.
@MainActor
final class UpdateChecker: ObservableObject {
    @Published private(set) var shown: UpdateAction = .none
    private var info: UpdateInfo?
    private var lastCheck: Date?
    private static let dismissedKey = "update.dismissedBuild"

    private var build: Int { Int(Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "") ?? 0 }
    private var isTestFlight: Bool { Bundle.main.appStoreReceiptURL?.lastPathComponent == "sandboxReceipt" }

    func check() async {
        guard UpdatePrompt.shouldCheck(now: Date(), last: lastCheck) else { return }
        lastCheck = Date()
        let api = UpdatePrompt.request(base: AppConfig.baseURL, build: build)
        let transport = URLSessionTransport(userAgent: AppURLs.applicationName(version: AppConfig.version))
        guard let response = try? await transport.send(api) else { return }
        info = UpdatePrompt.parse(response)
        refresh()
        await Sources.obeyVersionRescan(response.body)
    }

    private func refresh() {
        shown = UpdatePrompt.visible(info, dismissedBuild: UserDefaults.standard.integer(forKey: Self.dismissedKey))
    }

    func dismiss() {
        if let info { UserDefaults.standard.set(info.build, forKey: Self.dismissedKey) }
        refresh()
    }

    func openStore() {
        guard let info, let url = URL(string: UpdatePrompt.destination(info, isTestFlight: isTestFlight)) else { return }
        UIApplication.shared.open(url)
    }
}

private struct UpdateGate: ViewModifier {
    @StateObject private var checker = UpdateChecker()
    @ObservedObject private var settings = AppSettings.shared
    @Environment(\.scenePhase) private var scenePhase

    func body(content: Content) -> some View {
        let p = UIPalette(settings.palette)
        content
            .overlay(alignment: .top) {
                if checker.shown == .optional {
                    HStack(spacing: 12) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(settings.tr("update.optional.title")).font(.subheadline.bold()).foregroundColor(p.ink)
                        }
                        Spacer()
                        Button(settings.tr("update.later")) { checker.dismiss() }.foregroundColor(p.ink2)
                        Button(settings.tr("update.action")) { checker.openStore() }.buttonStyle(.borderedProminent).tint(p.accent)
                    }
                    .padding(12).background(p.surface).cornerRadius(12).shadow(radius: 6).padding(.horizontal, 12)
                    .transition(.move(edge: .top).combined(with: .opacity))
                }
            }
            .overlay {
                if checker.shown == .forced {
                    VStack(spacing: 16) {
                        Text(settings.tr("update.forced.title")).font(.title2.bold()).foregroundColor(p.ink).multilineTextAlignment(.center)
                        Text(settings.tr("update.forced.body")).foregroundColor(p.ink2).multilineTextAlignment(.center)
                        Button(settings.tr("update.action")) { checker.openStore() }.buttonStyle(.borderedProminent).tint(p.accent)
                    }
                    .padding(32).frame(maxWidth: .infinity, maxHeight: .infinity).background(p.background.ignoresSafeArea())
                }
            }
            .animation(.default, value: checker.shown)
            .task { await checker.check() }
            .onChange(of: scenePhase) { _, phase in if phase == .active { Task { await checker.check() } } }
    }
}

extension View {
    /// Update prompt over the whole app (optional banner or forced blocking screen).
    func updateGate() -> some View { modifier(UpdateGate()) }
}
