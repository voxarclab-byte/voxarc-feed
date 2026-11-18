import ActivityKit
import SwiftUI
import WidgetKit

@available(iOS 16.2, *)
struct VoxarcDeadlineActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: VoxarcDeadlineAttributes.self) { context in
            VoxarcLockScreenCountdown(state: context.state, topic: context.attributes.topic)
                .activityBackgroundTint(Color.black)
                .activitySystemActionForegroundColor(Color.orange)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    Text("voxarc")
                        .font(.caption.weight(.bold))
                        .foregroundStyle(Color.orange)
                }
                DynamicIslandExpandedRegion(.trailing) {
                    Text(context.state.endsAt, style: .timer)
                        .monospacedDigit()
                        .foregroundStyle(Color.orange)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    Text(context.state.title)
                        .font(.caption)
                        .lineLimit(2)
                }
            } compactLeading: {
                Text("VA").font(.caption.weight(.bold)).foregroundStyle(Color.orange)
            } compactTrailing: {
                Text(context.state.endsAt, style: .timer)
                    .monospacedDigit()
                    .foregroundStyle(Color.orange)
                    .frame(maxWidth: 64)
            } minimal: {
                Text(context.state.endsAt, style: .timer)
                    .monospacedDigit()
                    .foregroundStyle(Color.orange)
            }
        }
    }
}

@available(iOS 16.2, *)
private struct VoxarcLockScreenCountdown: View {
    let state: VoxarcDeadlineAttributes.ContentState
    let topic: String

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text("voxarc  ·  \(topic)")
                    .font(.caption2.weight(.semibold))
                    .foregroundStyle(Color.orange)
                Text(state.title)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.white)
                    .lineLimit(2)
            }
            Spacer(minLength: 8)
            Text(state.endsAt, style: .timer)
                .font(.title2.monospacedDigit().weight(.bold))
                .foregroundStyle(Color.orange)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
    }
}
