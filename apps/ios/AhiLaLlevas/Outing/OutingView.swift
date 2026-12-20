import SwiftUI
import CoreLocation
import AhiCore

// Layout D geometry (points), as on Android: the top card has a fixed height; the map frames the route in the free
// band between it and the bottom controls (76 button + 6 gap + 18 label + 40 from the bottom + 12 air).
private let cardHeight: CGFloat = 134
private let reserveTop: CGFloat = 16 + cardHeight + 12
private let reserveBottom: CGFloat = 40 + 18 + 6 + 76 + 12

/// The native outing screen, full screen over the web (port of Android `SalidaActivity`).
struct OutingView: View {
    @ObservedObject private var settings = AppSettings.shared
    @ObservedObject private var model = OutingController.shared
    @State private var now = Date()
    @State private var confirmFinish = false
    @State private var discarding: OutingSummary?
    @State private var mode: MapMode = .follow
    @State private var fitToken = 0
    @State private var pickingZone = false
    @State private var zone: String? = OutingSupport.savedZone
    @State private var monitoVersion = 0
    @State private var facing = 1
    let close: () -> Void

    private var p: UIPalette { UIPalette(settings.palette) }
    private func tr(_ key: String) -> String { settings.tr(key) }
    private var floating: Color { settings.isLight ? p.surface.opacity(0.92) : p.background.opacity(0.88) }
    private let ticker = Timer.publish(every: 1, on: .main, in: .common).autoconnect()

    var body: some View {
        ZStack {
            p.background.ignoresSafeArea()
            switch model.phase {
            case .ready: live(running: false)
            case .running: live(running: true)
            case .recover(let f, let s): recover(f, s)
            case .summary(let sum): summary(sum, uploading: false)
            case .upload(let sum): summary(sum, uploading: true)
            }
        }
        .preferredColorScheme(settings.colorScheme)
        .onReceive(ticker) { now = $0; model.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: OutingSync.monitoInstalled)) { _ in monitoVersion += 1 }
        .onAppear { model.viewAppeared(); OutingSync.refreshRules(); OutingSync.syncMonito() }
        .onDisappear { model.viewDisappeared() }
        .confirmationDialog(tr("outing.confirm.title"), isPresented: $confirmFinish, titleVisibility: .visible) {
            Button(tr("outing.finish")) { model.finish() }
            Button(tr("outing.cancel"), role: .cancel) {}
        }
        .alert(tr("outing.discard.title"), isPresented: Binding(get: { discarding != nil }, set: { if !$0 { discarding = nil } }), presenting: discarding) { sum in
            Button(tr("outing.discard"), role: .destructive) { model.discard(sum) }
            Button(tr("outing.cancel"), role: .cancel) {}
        } message: { _ in Text(tr("outing.discard.text")) }
    }

    // MARK: Ready and running (layout D: the map fills the screen, the cards float over it)

    private var monitoFolder: MonitoFolder { OutingSupport.monito }
    private var monitoData: MonitoData? { monitoFolder.isReady() ? monitoFolder.data() : nil }

    /// Tapping the monito lists the package zones (only with two or more).
    private var tapMonito: (() -> Void)? {
        guard let d = monitoData, MonitoRules.shouldPick(d) else { return nil }
        return { pickingZone = true }
    }

    private func monitoState(_ gait: Gait) -> MonitoState? {
        guard let d = monitoData else { return nil }
        let points = model.trail
        let side = MonitoRules.facing(points, previous: facing)
        return MonitoState(zone: MonitoRules.chosenZone(saved: zone, d), pose: MonitoRules.pose(gait), side: MonitoRules.side(side))
    }

    @ViewBuilder
    private func live(running: Bool) -> some View {
        let snap = model.snapshot
        let paused = running && model.isPaused
        let trail: [GpsPoint] = running ? model.trail : (model.readyFix.map { [$0.point] } ?? [])
        let gpsLight: GpsStatus = running
            ? (snap?.gpsStatus ?? .none)
            : OutingEngine.gpsStatus(accuracyM: model.readyFix?.point.accuracy,
                                     ageMs: model.readyFix.map { OutingController.nowMs() - $0.receivedMs }, rules: OutingSupport.currentRules())
        let gait = running ? (snap?.gait ?? .still) : .still
        ZStack(alignment: .top) {
            RouteMapView(trail: trail, gaps: running ? model.gaps : [], version: running ? model.routeVersion : trail.count,
                         live: true, isLight: settings.isLight, insetTop: reserveTop, insetBottom: reserveBottom, mode: $mode, fitToken: fitToken, fitFirst: false,
                         monito: monitoState(gait), monitoFolder: monitoFolder, monitoVersion: monitoVersion,
                         onTapMonito: tapMonito)
                .ignoresSafeArea()
            VStack(spacing: 10) {
                card(running: running, paused: paused, snap: snap, gps: gpsLight, gait: gait)
                HStack {
                    Spacer()
                    mapButtons(running: running)
                }
                .padding(.horizontal, 12)
                Spacer()
            }
            VStack { Spacer(); controls(running: running, paused: paused) }
        }
        .confirmationDialog(tr("outing.zone.title"), isPresented: $pickingZone, titleVisibility: .visible) {
            ForEach(monitoData?.zones ?? [], id: \.id) { z in
                Button((monitoData.map { z.id == MonitoRules.chosenZone(saved: zone, $0) } == true ? "✓ " : "") + z.name) {
                    zone = z.id; OutingSupport.savedZone = z.id
                }
            }
            Button(tr("outing.close"), role: .cancel) {}
        }
        .onChange(of: model.routeVersion) { _, _ in facing = MonitoRules.facing(model.trail, previous: facing) }
        .overlay(alignment: .topLeading) { backButton(running: running) }
    }

    /// While running it only goes back to the app: the outing keeps measuring and the strip over the web brings the screen back.
    private func backButton(running: Bool) -> some View {
        Button(action: close) {
            Image(systemName: "chevron.left").font(.system(size: 14, weight: .bold)).foregroundStyle(p.ink2)
                .frame(width: 36, height: 36).background(floating, in: Circle())
        }
        .padding(.leading, 12)
        .padding(.top, reserveTop + 6)
        .accessibilityLabel(tr(running ? "outing.go_app" : "outing.close"))
    }

    private func gpsColor(_ s: GpsStatus) -> Color {
        switch s { case .good: return Color(red: 0.05, green: 0.64, blue: 0.05); case .weak: return Color(red: 0.98, green: 0.70, blue: 0.10); case .none: return Color(red: 0.82, green: 0.23, blue: 0.23) }
    }

    private func gpsText(_ s: GpsStatus) -> String {
        switch s { case .good: return tr("outing.gps.good"); case .weak: return tr("outing.gps.weak"); case .none: return tr("outing.gps.none") }
    }

    private func card(running: Bool, paused: Bool, snap: OutingSnapshot?, gps: GpsStatus, gait: Gait) -> some View {
        let searching = !running && model.canMeasure && gps != .good
        let status = paused ? tr("outing.paused") : (searching ? tr("outing.gps.searching") : gpsText(gps))
        let isRun = gait == .run
        let time = running ? OutingFormat.time(model.activeMs) : OutingFormat.time(0)
        let distance = running ? OutingFormat.distance(snap?.distanceM ?? 0) : OutingFormat.distance(0)
        let pace = OutingFormat.paceOrDash(running ? snap?.currentPaceSKm : nil)
        return VStack(spacing: 8) {
            HStack(spacing: 6) {
                Circle().fill(gpsColor(gps)).frame(width: 8, height: 8)
                Text(status).font(.system(size: 13, weight: .medium)).foregroundStyle(p.ink2).lineLimit(1)
                Spacer()
                Text(tr(isRun ? "outing.type.run" : "outing.type.walk")).font(.system(size: 13)).foregroundStyle(p.ink2).lineLimit(1)
            }.frame(height: 20)
            HStack(spacing: 8) {
                figure(tr("outing.label.time"), time, "", .leading)
                figure(tr("outing.label.distance"), distance, OutingFormat.distanceUnit(), .center)
                figure(tr("outing.label.pace"), pace, OutingFormat.paceUnit(), .trailing)
            }.frame(height: 54)
            HStack {
                if running {
                    Text(String(format: tr("outing.average"), OutingFormat.paceOrDash(snap?.avgPaceSKm), OutingFormat.paceUnit()))
                        .font(.system(size: 14)).foregroundStyle(p.ink2).lineLimit(1)
                    Spacer()
                    if let km = model.kmNotice {
                        Text(String(format: tr("outing.km_row"), km.number, OutingFormat.splitTime(km.ms)))
                            .font(.system(size: 14, weight: .semibold)).foregroundStyle(p.accent).lineLimit(1)
                    }
                } else if !model.hasPermission {
                    Text(tr("outing.no_permission")).font(.system(size: 14)).foregroundStyle(p.error).lineLimit(1)
                } else if model.reducedAccuracy {
                    Text(tr("outing.reduced")).font(.system(size: 12)).foregroundStyle(p.error).lineLimit(1)
                } else if gps != .good {
                    Text(tr("outing.wait_green")).font(.system(size: 14)).foregroundStyle(p.ink2).lineLimit(1)
                }
                if !running { Spacer(minLength: 0) }
            }.frame(height: 20)
        }
        .padding(.horizontal, 14).padding(.vertical, 12)
        .frame(height: cardHeight)
        .background(floating, in: RoundedRectangle(cornerRadius: 18))
        .shadow(color: .black.opacity(0.2), radius: 6, y: 2)
        .padding(.horizontal, 12).padding(.top, 16)
    }

    /// One number of the card: 12 pt label over a fixed value row; the value shrinks (never wraps) when it is long.
    private func figure(_ label: String, _ value: String, _ unit: String, _ align: Alignment) -> some View {
        let size: CGFloat = value.count <= 6 ? 30 : 24
        return VStack(alignment: align == .leading ? .leading : (align == .trailing ? .trailing : .center), spacing: 2) {
            Text(label).font(.system(size: 12)).foregroundStyle(p.ink2).lineLimit(1).frame(height: 16)
            HStack(alignment: .lastTextBaseline, spacing: 3) {
                Text(value).font(.system(size: size, weight: .bold).monospacedDigit()).foregroundStyle(p.ink).lineLimit(1).minimumScaleFactor(0.7)
                if !unit.isEmpty { Text(unit).font(.system(size: 14)).foregroundStyle(p.ink2).lineLimit(1) }
            }.frame(height: 36)
        }.frame(maxWidth: .infinity, alignment: align)
    }

    @ViewBuilder
    private func mapButtons(running: Bool) -> some View {
        HStack(spacing: 8) {
            if !model.canMeasure && !running {
                Button(action: model.requestPermission) {
                    Text(tr(model.permissionDenied || model.reducedAccuracy ? "outing.open_settings" : "outing.give_permission"))
                        .font(.system(size: 13, weight: .semibold)).foregroundStyle(p.accent).padding(.horizontal, 14).frame(height: 36)
                        .background(floating, in: Capsule())
                }
            }
            if mode != .follow {
                roundButton("scope", tr("outing.center")) { mode = .follow }
            }
            if running && model.trail.count >= 2 {
                roundButton("arrow.up.left.and.arrow.down.right", tr("outing.fit")) { mode = .fit; fitToken += 1 }
            }
        }
    }

    private func roundButton(_ symbol: String, _ label: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 15, weight: .semibold)).foregroundStyle(p.ink2)
                .frame(width: 36, height: 36).background(floating, in: Circle())
        }.accessibilityLabel(label)
    }

    /// Bottom controls: a 76 pt accent round button with a pill label under it. Ready: Start. Live: Pause; while paused,
    /// Resume with a 60 pt Finish button to its left (a spacer on the right keeps Resume centered).
    private func controls(running: Bool, paused: Bool) -> some View {
        HStack(alignment: .top, spacing: 28) {
            if paused { roundControl(60, tr("outing.finish"), "stop.fill", accent: false) { confirmFinish = true } }
            roundControl(76, running ? (paused ? tr("outing.resume") : tr("outing.pause")) : tr("outing.start"),
                         running && !paused ? "pause.fill" : "play.fill", accent: true) {
                if running { model.pauseOrResume() } else { model.start() }
            }
            if paused { Color.clear.frame(width: 60, height: 1) }
        }
        .padding(.bottom, 40)
    }

    private func roundControl(_ size: CGFloat, _ label: String, _ symbol: String, accent: Bool, _ action: @escaping () -> Void) -> some View {
        VStack(spacing: 6) {
            Button(action: action) {
                Image(systemName: symbol).font(.system(size: size * 0.4, weight: .bold)).foregroundStyle(accent ? p.onAccent : p.ink)
                    .frame(width: size, height: size).background(accent ? p.accent : floating, in: Circle())
                    .shadow(color: .black.opacity(0.25), radius: 6, y: 2)
            }
            .padding(.vertical, (76 - size) / 2)
            .accessibilityLabel(label)
            Text(label).font(.system(size: 13, weight: .semibold)).foregroundStyle(p.ink).lineLimit(1)
                .padding(.horizontal, 8).frame(height: 18).background(floating, in: Capsule())
        }
    }

    // MARK: Recover, summary and upload

    private func recover(_ f: OutingFolder, _ s: OutingState) -> some View {
        VStack(spacing: 12) {
            Spacer()
            Text(tr("outing.recover.title")).font(.system(size: 24, weight: .bold)).foregroundStyle(p.ink).multilineTextAlignment(.center)
            Text(tr("outing.recover.text")).font(.system(size: 15)).foregroundStyle(p.ink2).multilineTextAlignment(.center)
            bigButton(tr("outing.recover.resume"), filled: true) { model.resumeRecovered(f, s) }.padding(.top, 12)
            bigButton(tr("outing.finish"), filled: false) { model.finishRecovered(f, s) }
            Spacer()
        }.padding(.horizontal, 24)
    }

    private func bigButton(_ title: String, filled: Bool, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title).font(.system(size: 16, weight: .semibold)).foregroundStyle(filled ? p.onAccent : p.ink)
                .frame(maxWidth: .infinity, minHeight: 50)
                .background(filled ? p.accent : Color.clear, in: RoundedRectangle(cornerRadius: 14))
                .overlay(RoundedRectangle(cornerRadius: 14).stroke(p.ink2.opacity(filled ? 0 : 0.5), lineWidth: 1))
        }
    }

    private func summary(_ sum: OutingSummary, uploading: Bool) -> some View {
        let server = model.serverResult
        let distance = server?.distanceM ?? sum.distanceM
        let duration: Int64 = server.map { r in Int64((r.movingS > 0 ? r.movingS : r.durationS) * 1000) } ?? sum.durationMs
        let pace = server != nil ? server?.paceSKm : sum.avgPaceSKm
        let type = server?.type
        return VStack(spacing: 0) {
            HStack {
                Button(action: close) { Text("← " + tr("outing.close")).font(.system(size: 14)).foregroundStyle(p.ink2) }
                Spacer()
            }.padding(.top, 8)
            Text(tr("outing.summary.title")).font(.system(size: 24, weight: .bold)).foregroundStyle(p.ink).padding(.top, 16)
            VStack(spacing: 8) {
                HStack(spacing: 8) {
                    figure(tr("outing.label.time"), OutingFormat.time(duration), "", .leading)
                    figure(tr("outing.label.distance"), OutingFormat.distance(distance), OutingFormat.distanceUnit(), .center)
                    figure(tr("outing.label.pace"), OutingFormat.paceOrDash(pace), OutingFormat.paceUnit(), .trailing)
                }.frame(height: 54)
                HStack {
                    Text(String(format: tr("outing.average"), OutingFormat.paceOrDash(pace), OutingFormat.paceUnit()))
                        .font(.system(size: 14)).foregroundStyle(p.ink2).lineLimit(1)
                    Spacer()
                    if let km = sum.lastSplit {
                        Text(String(format: tr("outing.km_row"), km.number, OutingFormat.splitTime(km.ms)))
                            .font(.system(size: 14, weight: .semibold)).foregroundStyle(p.accent).lineLimit(1)
                    }
                }.frame(height: 20)
            }.padding(.horizontal, 26).padding(.top, 12)
            // The type slot has a fixed height so nothing jumps when the server answers.
            HStack {
                if uploading, let type {
                    Text(tr(type == "correr" ? "outing.type.run" : "outing.type.walk")).font(.system(size: 20, weight: .semibold)).foregroundStyle(p.ink)
                    Button(tr("outing.change")) { model.changeType(to: type == "correr" ? "caminar" : "correr", id: sum.id) }
                        .font(.system(size: 13)).foregroundStyle(p.ink2)
                } else if uploading {
                    Text(tr("outing.pending_upload")).font(.system(size: 14)).foregroundStyle(p.accent)
                }
            }.frame(height: 40)
            if model.changeFailed { Text(tr("outing.change.error")).font(.system(size: 13)).foregroundStyle(p.error) }
            RouteMapView(trail: sum.trail, gaps: sum.gaps, version: sum.trail.count, live: false, isLight: settings.isLight,
                         insetTop: 0, insetBottom: 0, mode: .constant(.free), fitToken: 0, fitFirst: true, monito: nil,
                         monitoFolder: monitoFolder, monitoVersion: 0, onTapMonito: nil)
                .clipShape(RoundedRectangle(cornerRadius: 14))
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .padding(.vertical, 8)
            legend
            if uploading {
                bigButton(tr("outing.close"), filled: true, close).padding(.vertical, 12)
            } else {
                HStack(spacing: 12) {
                    bigButton(tr("outing.discard"), filled: false) { discarding = sum }
                    bigButton(tr("outing.save"), filled: true) { model.save(sum) }
                }.padding(.vertical, 12)
            }
        }.padding(.horizontal, 24)
    }

    /// Small «slow -> fast» legend for the pace-colored route (fixed height).
    private var legend: some View {
        func c(_ v: UInt32) -> Color { Color(red: Double((v >> 16) & 0xFF) / 255, green: Double((v >> 8) & 0xFF) / 255, blue: Double(v & 0xFF) / 255) }
        return HStack(spacing: 8) {
            Text(tr("outing.legend.slow")).font(.system(size: 12)).foregroundStyle(p.ink2)
            LinearGradient(colors: [c(OutingMap.colorSlow), c(OutingMap.colorMid), c(OutingMap.colorFast)], startPoint: .leading, endPoint: .trailing)
                .frame(width: 96, height: 6).clipShape(Capsule())
            Text(tr("outing.legend.fast")).font(.system(size: 12)).foregroundStyle(p.ink2)
        }.frame(height: 24)
    }
}
