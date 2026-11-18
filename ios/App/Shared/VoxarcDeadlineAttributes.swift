import Foundation
import ActivityKit

/// Shared by the app and the widget extension. Both targets compile this file so the
/// lock-screen countdown and the Dynamic Island use the same activity.
@available(iOS 16.1, *)
public struct VoxarcDeadlineAttributes: ActivityAttributes {
    public struct ContentState: Codable, Hashable {
        public var endsAt: Date
        public var title: String
        public init(endsAt: Date, title: String) {
            self.endsAt = endsAt
            self.title = title
        }
    }

    public var signalId: String
    public var topic: String

    public init(signalId: String, topic: String) {
        self.signalId = signalId
        self.topic = topic
    }
}
