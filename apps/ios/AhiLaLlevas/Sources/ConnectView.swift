import SwiftUI
import AhiCore

/// State of the «Connect your watch» screen, read from the stored sync state (port of Android `ConnectActivity`).
@MainActor
final class ConnectViewModel: ObservableObject {
    @Published var availability: HkAvailability = .unavailable
    @Published var connected = false
    @Published var connectedAt: Date?
    @Published var lastSuccess: Date?
    @Published var lastError: String?
    @Published var origins: [String] = []
    @Published var busy = false
    /// The system has not asked about sleep and HRV yet (people who connected with an older version).
    @Published var askSleep = false
    /// First-start offer: the person said «yes, connect it» (false = the question is showing).
    @Published var wantsConnect = false
    /// The last connect attempt did not go through (denied, offline or signed out).
    @Published var connectFailed = false

    var step: ConnectStep { ConnectModel.step(availability: availability, connected: connected, lastError: lastError) }

    func refresh() {
        availability = HkAvailability.of(healthDataAvailable: Sources.status() == .available)
        connected = Sources.isConnected
        connectedAt = Sources.connectedAt
        lastSuccess = Sources.lastSuccess
        lastError = Sources.lastError
        origins = Sources.origins
        Task { askSleep = await Sources.shouldAskSleep() }
    }

    func allowSleep() {
        guard !busy else { return }
        busy = true
        Task {
            await Sources.requestSleepAccess()
            busy = false
            refresh()
        }
    }

    func connect(offer: Bool = false) {
        guard !busy else { return }
        busy = true
        connectFailed = false
        if offer { wantsConnect = true }
        Task {
            let requested = await Sources.requestAccess()
            var ok = false
            if ConnectModel.shouldConnect(requested: requested) { ok = Sources.isConnected ? true : await Sources.connectWithKey() }
            if !ok {   // denied, offline or signed out: back to the question
                connectFailed = true
                wantsConnect = ConnectModel.wantsConnectAfter(requested: false, before: wantsConnect)
            }
            busy = false
            refresh()
        }
    }

    func disconnect() {
        Sources.disconnect()
        refresh()
    }
}

struct ConnectView: View {
    @ObservedObject private var settings = AppSettings.shared
    @StateObject private var model = ConnectViewModel()
    @State private var helpOpen = false
    /// Opened by the first-start offer: «¿Tienes un reloj inteligente?» first, «¡Listo!» + «Seguir» at the end.
    var offer = false
    let close: () -> Void
    // The sync runs in the background: refresh the numbers while the screen is open.
    private let ticker = Timer.publish(every: 5, on: .main, in: .common).autoconnect()

    private var p: UIPalette { UIPalette(settings.palette) }
    private func tr(_ key: String) -> String { settings.tr(key) }

    private var offerScreen: OfferScreen { offer ? ConnectModel.offerScreen(step: model.step, wantsConnect: model.wantsConnect) : .steps }

    var body: some View {
        ZStack {
            p.background.ignoresSafeArea()
            ScrollView {
                if offerScreen != .steps { offerBody } else {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        Text(tr("connect.title")).font(.system(size: 26, weight: .bold)).foregroundStyle(p.ink)
                            .accessibilityIdentifier("connect.title")
                        Spacer()
                        Button(tr("connect.close"), action: close).foregroundStyle(p.accent).accessibilityIdentifier("connect.close")
                    }
                    switch model.step {
                    case .unsupported: body2(tr("connect.unsupported"))
                    case .intro: intro
                    case .permissionDenied:
                        card {
                            Text(tr("connect.denied.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.ink)
                            body2(tr("connect.denied.text"))
                            primary(tr("connect.denied.button")) { openHealth() }
                        }
                        status
                    case .connected:
                        status
                        permissions
                    }
                    if model.step != .unsupported { help }
                }
                .padding(.horizontal, 24).padding(.vertical, 16)
                .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .preferredColorScheme(settings.colorScheme)
        .onAppear { model.refresh() }
        .onReceive(ticker) { _ in model.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in model.refresh() }
    }

    /// The first-start offer: the question, or «¡Listo!» once connected.
    @ViewBuilder private var offerBody: some View {
        VStack(alignment: .leading, spacing: 16) {
            Spacer().frame(height: 24)
            if offerScreen == .done {
                Text(tr("connect.done.title")).font(.system(size: 28, weight: .bold)).foregroundStyle(p.ink)
                body2(tr("connect.done.text"))
                primary(tr("connect.next"), action: close).accessibilityIdentifier("connect.next")
            } else {
                Text(tr("connect.question.title")).font(.system(size: 28, weight: .bold)).foregroundStyle(p.ink)
                body2(tr("connect.question.text"))
                if model.connectFailed { Text(tr("connect.fail")).font(.system(size: 15)).foregroundStyle(p.error) }
                if model.busy { body2(tr("connect.connecting")) }
                primary(tr("connect.yes")) { model.connect(offer: true) }.disabled(model.busy).accessibilityIdentifier("connect.yes")
                Button { if Sources.noWatch() { close() } } label: {
                    Text(tr("connect.no")).font(.system(size: 16)).foregroundStyle(p.ink)
                        .frame(maxWidth: .infinity, minHeight: 52)
                        .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
                }.disabled(model.busy).accessibilityIdentifier("connect.no")
            }
        }
        .padding(.horizontal, 24).padding(.vertical, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder private var intro: some View {
        body2(tr("connect.intro"))
        card {
            Text(tr("connect.reads.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.ink)
            body2("•  " + tr("connect.reads.1"))
            body2("•  " + tr("connect.reads.2"))
            body2("•  " + tr("connect.reads.3"))
            body2("•  " + tr("connect.reads.4"))
            body2(tr("connect.reads.only"))
        }
        if model.connectFailed { Text(tr("connect.fail")).font(.system(size: 15)).foregroundStyle(p.error) }
        primary(tr("connect.connect")) { model.connect() }.disabled(model.busy).accessibilityIdentifier("connect.connect")
    }

    @ViewBuilder private var status: some View {
        card {
            Text(tr("connect.status.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.accent)
            if let at = model.connectedAt {
                body2(String(format: tr("connect.since"), at.formatted(date: .abbreviated, time: .omitted)))
            }
            body2(model.lastSuccess.map { String(format: tr("connect.last"), agoText(ConnectModel.ago(now: Date(), then: $0))) } ?? tr("connect.last.never"))
            if let kind = ConnectModel.errorKind(model.lastError) {
                Text(String(format: tr("connect.error"), errorText(kind))).font(.system(size: 15)).foregroundStyle(p.error)
            }
            body2(model.origins.isEmpty ? tr("connect.apps.none")
                  : String(format: tr("connect.apps"), model.origins.map(ConnectModel.appLabel).joined(separator: ", ")))
            Button { model.disconnect() } label: {
                Text(tr("connect.disconnect")).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                    .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.ink2, lineWidth: 1))
            }.accessibilityIdentifier("connect.disconnect")
            Text(tr("connect.disconnect.note")).font(.system(size: 13)).foregroundStyle(p.ink2)
        }
    }

    /// What can be shared, group by group. iOS never says what was granted, so there are no checkmarks.
    @ViewBuilder private var permissions: some View {
        card {
            Text(tr("connect.perms.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.ink)
            body2("•  " + tr("connect.perms.workouts"))
            body2("•  " + tr("connect.perms.heart"))
            body2("•  " + tr("connect.perms.sleep"))
            body2("•  " + tr("connect.perms.hrv"))
            body2(tr("connect.perms.all"))
            if model.askSleep {
                primary(tr("connect.perms.ask")) { model.allowSleep() }.disabled(model.busy).accessibilityIdentifier("connect.perms.ask")
            } else {
                body2(tr("connect.perms.where"))
                Button {
                    if let url = URL(string: "x-apple-health://") { UIApplication.shared.open(url) }
                } label: {
                    Text(tr("connect.perms.open")).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                        .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.ink2, lineWidth: 1))
                }.accessibilityIdentifier("connect.perms.open")
            }
        }
    }

    /// «Your workouts do not show up?»: closed by default.
    @ViewBuilder private var help: some View {
        card {
            Button { helpOpen.toggle() } label: {
                HStack {
                    Text(tr("connect.help.title")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                    Spacer()
                    Text(helpOpen ? "−" : "+").font(.system(size: 18)).foregroundStyle(p.accent)
                }
            }
            if helpOpen {
                body2(tr("connect.help.apple"))
                body2(tr("connect.help.garmin"))
            }
        }
    }

    private func agoText(_ a: Ago) -> String {
        switch a.unit {
        case .now: return tr("connect.ago.now")
        case .minutes: return String(format: tr("connect.ago.min"), a.n)
        case .hours: return String(format: tr("connect.ago.h"), a.n)
        case .days: return String(format: tr("connect.ago.d"), a.n)
        }
    }

    private func errorText(_ k: ConnectErrorKind) -> String {
        switch k {
        case .noPermission: return tr("connect.err.permission")
        case .health: return tr("connect.err.health")
        case .network: return tr("connect.err.network")
        case .session: return tr("connect.err.session")
        case .limit: return tr("connect.err.limit")
        case .server: return tr("connect.err.server")
        case .rejected: return tr("connect.err.rejected")
        case .other: return tr("connect.err.other")
        }
    }

    /// The Health app (its permissions live in Sharing > Apps); this app's settings page if the Health link is refused.
    private func openHealth() {
        guard let health = URL(string: "x-apple-health://") else { return }
        UIApplication.shared.open(health) { ok in
            if !ok, let s = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(s) }
        }
    }

    private func body2(_ text: String) -> some View { Text(text).font(.system(size: 15)).foregroundStyle(p.ink2).fixedSize(horizontal: false, vertical: true) }

    private func primary(_ text: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.onAccent)
                .frame(maxWidth: .infinity, minHeight: 52).background(p.accent, in: RoundedRectangle(cornerRadius: 12))
        }
    }

    private func card<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10, content: content)
            .padding(16).frame(maxWidth: .infinity, alignment: .leading)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 14))
    }
}
