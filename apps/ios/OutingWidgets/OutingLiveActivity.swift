import ActivityKit
import SwiftUI
import WidgetKit

@main
struct OutingWidgetsBundle: WidgetBundle {
    var body: some Widget { OutingLiveActivity() }
}

private let brand = Color(red: 0.98, green: 0.76, blue: 0.20)

private func clock(_ s: Int) -> String {
    s >= 3600 ? String(format: "%d:%02d:%02d", s / 3600, (s % 3600) / 60, s % 60) : String(format: "%02d:%02d", s / 60, s % 60)
}

/// The elapsed time: a system timer while running (ticks without app updates), a still number while paused.
private struct ElapsedText: View {
    let state: OutingActivityAttributes.ContentState
    var body: some View {
        if let s = state.pausedActiveS {
            Text(clock(s)).monospacedDigit()
        } else {
            Text(state.timerStart, style: .timer).monospacedDigit()
        }
    }
}

struct OutingLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: OutingActivityAttributes.self) { context in
            HStack(spacing: 16) {
                Image(systemName: context.state.isPaused ? "pause.circle.fill" : "figure.run").font(.title2).foregroundStyle(brand)
                ElapsedText(state: context.state).font(.title.weight(.semibold)).frame(maxWidth: .infinity, alignment: .leading)
                Text(context.state.distanceKm + " km").font(.title2.weight(.semibold)).monospacedDigit()
            }
            .padding(.horizontal, 20).padding(.vertical, 14)
            .activityBackgroundTint(Color.black.opacity(0.85))
            .activitySystemActionForegroundColor(brand)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) { ElapsedText(state: context.state).font(.title2.weight(.semibold)) }
                DynamicIslandExpandedRegion(.trailing) { Text(context.state.distanceKm + " km").font(.title2.weight(.semibold)).monospacedDigit() }
            } compactLeading: {
                Image(systemName: context.state.isPaused ? "pause.fill" : "figure.run").foregroundStyle(brand)
            } compactTrailing: {
                Text(context.state.distanceKm).monospacedDigit()
            } minimal: {
                Image(systemName: "figure.run").foregroundStyle(brand)
            }
        }
    }
}
