import AppIntents
import Foundation
import UIKit

@available(iOS 16.0, *)
struct ArcticSignalsIntent: AppIntent {
    static var title: LocalizedStringResource = "Today's Arctic signals"
    static var description = IntentDescription("Reads the top Arctic signals saved in voxarc.")
    static var openAppWhenRun: Bool = false

    func perform() async throws -> some IntentResult & ProvidesDialog {
        let lines = VoxarcDeskStore.arcticLines(limit: 3)
        return .result(dialog: "Today's Arctic signals. \(lines.joined(separator: " "))")
    }
}

@available(iOS 16.0, *)
struct OpenSavedSignalsIntent: AppIntent {
    static var title: LocalizedStringResource = "Open saved signals"
    static var description = IntentDescription("Opens the saved signals in voxarc.")
    static var openAppWhenRun: Bool = true

    func perform() async throws -> some IntentResult {
        if let url = URL(string: "voxarcfeed://saved") {
            await UIApplication.shared.open(url)
        }
        return .result()
    }
}

@available(iOS 16.0, *)
struct VoxarcShortcuts: AppShortcutsProvider {
    @AppShortcutsBuilder
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: ArcticSignalsIntent(),
            phrases: [
                "What are today's Arctic signals in \(.applicationName)",
                "Today's Arctic signals in \(.applicationName)"
            ],
            shortTitle: "Arctic signals",
            systemImageName: "globe"
        )
        AppShortcut(
            intent: OpenSavedSignalsIntent(),
            phrases: [
                "Open my saved signals in \(.applicationName)",
                "Saved signals in \(.applicationName)"
            ],
            shortTitle: "Saved signals",
            systemImageName: "bookmark"
        )
    }
}
