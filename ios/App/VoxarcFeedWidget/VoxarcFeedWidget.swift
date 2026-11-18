import WidgetKit
import SwiftUI

struct BriefingEntry: TimelineEntry {
    let date: Date
    let briefings: [WidgetBriefing]
}

struct BriefingProvider: TimelineProvider {
    private static let itemCount = 3
    private static let refreshAfterSuccess: TimeInterval = 4 * 60 * 60
    private static let retryAfterFailure: TimeInterval = 2 * 60 * 60

    func placeholder(in context: Context) -> BriefingEntry {
        BriefingEntry(date: Date(), briefings: WidgetFeedStore.shared.offlineBriefings(limit: BriefingProvider.itemCount))
    }

    func getSnapshot(in context: Context, completion: @escaping (BriefingEntry) -> Void) {
        // Snapshots must be fast, so use what is on the device.
        completion(BriefingEntry(date: Date(), briefings: WidgetFeedStore.shared.offlineBriefings(limit: BriefingProvider.itemCount)))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<BriefingEntry>) -> Void) {
        WidgetFeedStore.shared.fetchLatest(limit: BriefingProvider.itemCount) { fetched in
            let now = Date()
            let briefings = fetched ?? WidgetFeedStore.shared.offlineBriefings(limit: BriefingProvider.itemCount)
            let wait = fetched == nil ? BriefingProvider.retryAfterFailure : BriefingProvider.refreshAfterSuccess
            let entry = BriefingEntry(date: now, briefings: briefings)
            completion(Timeline(entries: [entry], policy: .after(now.addingTimeInterval(wait))))
        }
    }
}

struct VoxarcFeedWidget: Widget {
    let kind: String = "VoxarcFeedWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: BriefingProvider()) { entry in
            VoxarcWidgetView(entry: entry)
        }
        .configurationDisplayName("Voxarc Feed")
        .description("The latest Voxarc Lab briefings.")
        .supportedFamilies(VoxarcFeedWidget.families)
    }

    private static var families: [WidgetFamily] {
        if #available(iOS 16.0, *) {
            return [.systemSmall, .systemMedium, .accessoryRectangular]
        }
        return [.systemSmall, .systemMedium]
    }
}

@main
struct VoxarcWidgetBundle: WidgetBundle {
    var body: some Widget {
        VoxarcFeedWidget()
        if #available(iOS 16.2, *) {
            VoxarcDeadlineActivity()
        }
    }
}
