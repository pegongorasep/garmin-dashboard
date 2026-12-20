import SwiftUI
import ActivityKit
import AhiCore

/// What the "outing in progress" strip over the web shows, fed by `OutingController` (Android `SalidaCurso`).
/// `activeMs` is the active time at `at`; while running the strip adds the time since `at`.
@MainActor
final class OutingLive: ObservableObject {
    static let shared = OutingLive()
    @Published private(set) var active = false
    @Published private(set) var paused = false
    @Published private(set) var activeMs: Int64 = 0
    @Published private(set) var distanceM: Double = 0
    @Published private(set) var at = Date()

    func set(active: Bool, paused: Bool = false, activeMs: Int64 = 0, distanceM: Double = 0) {
        if self.active != active { self.active = active }
        if self.paused != paused { self.paused = paused }
        if !active { return }
        self.activeMs = activeMs
        self.distanceM = distanceM
        at = Date()
    }

    func shownActiveMs(_ now: Date) -> Int64 {
        paused ? activeMs : activeMs + Int64(max(0, now.timeIntervalSince(at)) * 1000)
    }
}

/// The Live Activity (lock screen and Dynamic Island) of the running outing. Started and updated locally (no push server);
/// the app stays alive in the background through the location mode. Without permission it is a no-op and the blue location
/// indicator remains.
@MainActor
enum OutingLiveActivity {
    private static var activity: Activity<OutingActivityAttributes>?
    private static var lastDistanceM: Double?
    private static var lastPaused: Bool?

    static func update(activeMs: Int64, distanceM: Double, paused: Bool) {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else { return }
        guard OutingStrip.shouldUpdate(lastDistanceM: lastDistanceM, distanceM: distanceM, lastPaused: lastPaused, paused: paused) else { return }
        lastDistanceM = distanceM; lastPaused = paused
        let state = OutingActivityAttributes.ContentState(
            timerStart: Date().addingTimeInterval(-Double(activeMs) / 1000),
            pausedActiveS: paused ? Int(activeMs / 1000) : nil,
            distanceKm: OutingStrip.km(distanceM: distanceM))
        let content = ActivityContent(state: state, staleDate: nil)
        if let a = activity ?? Activity<OutingActivityAttributes>.activities.first {
            activity = a
            Task { await a.update(content) }
        } else {
            activity = try? Activity.request(attributes: OutingActivityAttributes(), content: content)
        }
    }

    static func end() {
        lastDistanceM = nil; lastPaused = nil
        let all = Activity<OutingActivityAttributes>.activities
        activity = nil
        for a in all { Task { await a.end(nil, dismissalPolicy: .immediate) } }
    }
}

/// The strip shown over the web view while an outing runs (or waits unfinished): time, km, tap to go back to it.
struct OutingStripView: View {
    @ObservedObject private var live = OutingLive.shared
    @ObservedObject private var settings = AppSettings.shared
    let open: () -> Void

    var body: some View {
        let p = UIPalette(settings.palette)
        TimelineView(.periodic(from: .now, by: 1)) { context in
            let time = OutingStrip.time(activeMs: live.shownActiveMs(context.date))
            let km = OutingStrip.km(distanceM: live.distanceM)
            Button(action: open) {
                Text(String(format: settings.tr("outing.strip"), time, km))
                    .font(.system(size: 14, weight: .semibold)).foregroundStyle(p.accent)
                    .lineLimit(1).truncationMode(.tail)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 16)
                    .frame(height: OutingStrip.height).background(p.surface)
            }
            .buttonStyle(.plain)
        }
    }
}
