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
    /// The checklist rows the system already asked about, and what the test read found (nil = still reading).
    @Published var asked: Set<PermissionRow> = []
    @Published var read: TestRead?
    /// First-start offer: the checklist stays on screen until «Done».
    @Published var reviewing = false
    private var readNumber = 0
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
    }

    /// Which rows were asked and what arrives for them. Runs on open, on return to the app and after a grant.
    func testRead() {
        readNumber += 1
        let number = readNumber
        Task {
            let rows = await Sources.askedRows()
            guard number == readNumber else { return }   // a newer read is on the way
            asked = rows
            let found = await Sources.testRead(rows)
            if number == readNumber { read = found }
        }
    }

    /// Asks for these rows (none = only connect); whatever was granted works.
    func grant(_ rows: Set<PermissionRow>, offer: Bool) {
        guard !busy else { return }
        if offer { reviewing = true }
        busy = true
        connectFailed = false
        Task {
            if !rows.subtracting(asked).isEmpty { read = nil }
            if !(await Sources.grant(rows)) { connectFailed = true }   // offline or signed out
            busy = false
            refresh()
            testRead()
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

    private var offerScreen: OfferScreen {
        offer ? ConnectModel.offerScreen(step: model.reviewing ? .intro : model.step, wantsConnect: model.wantsConnect || model.reviewing)
            : .steps
    }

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
                    if model.step == .unsupported {
                        body2(tr("connect.unsupported"))
                    } else {
                        checklist
                        if model.step != .intro { status }
                        help
                    }
                }
                .padding(.horizontal, 24).padding(.vertical, 16)
                .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .preferredColorScheme(settings.colorScheme)
        .onAppear { model.refresh(); model.testRead() }
        .onReceive(ticker) { _ in model.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in model.refresh(); model.testRead() }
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
                primary(tr("connect.yes")) { model.wantsConnect = true }.accessibilityIdentifier("connect.yes")
                Button { if Sources.noWatch() { close() } } label: {
                    Text(tr("connect.no")).font(.system(size: 16)).foregroundStyle(p.ink)
                        .frame(maxWidth: .infinity, minHeight: 52)
                        .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
                }.accessibilityIdentifier("connect.no")
            }
        }
        .padding(.horizontal, 24).padding(.vertical, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// The permission checklist: the same before and after connecting.
    @ViewBuilder private var checklist: some View {
        body2(tr("connect.lead"))
        VStack(spacing: 8) {
            allButton
            note(tr("connect.all.hint")).frame(maxWidth: .infinity)
        }
        if model.connectFailed { Text(tr("connect.fail")).font(.system(size: 15)).foregroundStyle(p.error) }
        VStack(spacing: 0) {
            ForEach(PermissionRow.allCases, id: \.self) { row in
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
                permissionRow(row)
            }
        }
        note(tr("connect.reads.only"))
        Button {
            if offer && model.step == .connected { model.reviewing = false } else { close() }
        } label: {
            Text(tr("connect.finish")).font(.system(size: 16)).foregroundStyle(p.ink)
                .frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier("connect.finish")
        note(tr("connect.foot")).frame(maxWidth: .infinity)
    }

    private var allButton: some View {
        let action = PermissionChecklist.primaryAction(asked: model.asked, connected: model.connected)
        let title = model.busy ? tr("connect.connecting")
            : tr(action == .grantAll ? "connect.all" : action == .connect ? "connect.connect" : "connect.all.done")
        let off = model.busy || action == .allGiven
        return Button { model.grant(PermissionChecklist.missing(asked: model.asked), offer: offer) } label: {
            Text(title).font(.system(size: 16, weight: .semibold)).foregroundStyle(off ? p.ink2 : p.onAccent)
                .lineLimit(1).minimumScaleFactor(0.8)
                .frame(maxWidth: .infinity, minHeight: 52).background(off ? p.surface : p.accent, in: RoundedRectangle(cornerRadius: 12))
        }.disabled(off).accessibilityIdentifier("connect.all")
    }

    /// Fixed height in every state: two lines are reserved for the explanation or the result, and the button keeps its place.
    private func permissionRow(_ row: PermissionRow) -> some View {
        let state = PermissionChecklist.rowState(row, asked: model.asked.contains(row), read: model.read)
        return HStack(spacing: 10) {
            mark(state)
            VStack(alignment: .leading, spacing: 2) {
                Text(tr("connect.perms.\(row.rawValue)")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink).lineLimit(1)
                Text(detail(row, state)).font(.system(size: 13)).foregroundStyle(state.isFound ? p.accent : p.ink2)
                    .lineLimit(2, reservesSpace: true).minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            rowButton(row, state)
        }
        .padding(.vertical, 12)
        .accessibilityIdentifier("connect.row.\(row.rawValue)")
    }

    private func mark(_ state: RowState) -> some View {
        ZStack {
            if state.isFound {
                Circle().fill(p.accent)
                Image(systemName: "checkmark").font(.system(size: 14, weight: .bold)).foregroundStyle(p.onAccent)
            } else {
                Circle().stroke(p.ink2, lineWidth: 2)
                if state == .noData || state == .notShared { Rectangle().fill(p.ink2).frame(width: 12, height: 2) }
            }
        }
        .frame(width: 28, height: 28)
    }

    /// «Give permission» while not asked, «Check in Health» when asked and nothing arrived; otherwise an empty slot.
    private func rowButton(_ row: PermissionRow, _ state: RowState) -> some View {
        let review = state == .noData || state == .notShared
        return Button {
            if review { openHealth() } else { model.grant([row], offer: offer) }
        } label: {
            Text(tr(review ? "connect.row.review" : "connect.row.give")).font(.system(size: 13, weight: .semibold))
                .foregroundStyle(p.accent).multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.85)
                .padding(.horizontal, 6).frame(width: 100, height: 44)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.accent, lineWidth: 1))
        }
        .opacity(review || state == .notAsked ? 1 : 0)
        .disabled(model.busy || !(review || state == .notAsked))
        .accessibilityHidden(!(review || state == .notAsked))
        .accessibilityIdentifier("connect.row.\(row.rawValue).button")
    }

    private func detail(_ row: PermissionRow, _ state: RowState) -> String {
        switch state {
        case .notAsked: return tr("connect.why.\(row.rawValue)")
        case .reading: return tr("connect.result.reading")
        case .noData: return tr("connect.result.none")
        case .notShared: return tr("connect.result.notshared")
        case .foundResting(let days): return counted("connect.result.resting", days)
        case .found(let n, let total):
            if let total { return String(format: tr(total == 1 ? "connect.result.heart.one" : "connect.result.heart"), n, total) }
            return counted("connect.result.\(row.rawValue)", n)
        }
    }

    private func counted(_ key: String, _ n: Int) -> String { n == 1 ? tr(key + ".one") : String(format: tr(key), n) }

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

    private func note(_ text: String) -> some View {
        Text(text).font(.system(size: 13)).foregroundStyle(p.ink2).multilineTextAlignment(.center)
            .fixedSize(horizontal: false, vertical: true)
    }

    private func card<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10, content: content)
            .padding(16).frame(maxWidth: .infinity, alignment: .leading)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 14))
    }
}
