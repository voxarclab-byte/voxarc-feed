import WidgetKit
import SwiftUI

enum VoxarcColors {
    /// #F4F5F7, the light app background.
    static let background = Color(red: 244.0 / 255.0, green: 245.0 / 255.0, blue: 247.0 / 255.0)
    /// #E0541A, the app accent.
    static let accent = Color(red: 224.0 / 255.0, green: 84.0 / 255.0, blue: 26.0 / 255.0)
    static let text = Color(red: 20.0 / 255.0, green: 18.0 / 255.0, blue: 16.0 / 255.0)
    static let secondaryText = Color(white: 0.42)
}

struct VoxarcWidgetView: View {
    let entry: BriefingEntry
    @Environment(\.widgetFamily) private var family

    var body: some View {
        if isLockScreen {
            RectangularBriefingView(briefing: firstBriefing)
                .widgetURL(firstBriefing.deepLink)
                .voxarcWidgetBackground(VoxarcWidgetBackgroundStyle.clear)
        } else if family == .systemMedium {
            MediumBriefingsView(briefings: entry.briefings)
                .widgetURL(VoxarcDeepLink.latest)
                .voxarcWidgetBackground(VoxarcWidgetBackgroundStyle.brand)
        } else {
            SmallBriefingView(briefing: firstBriefing)
                .widgetURL(firstBriefing.deepLink)
                .voxarcWidgetBackground(VoxarcWidgetBackgroundStyle.brand)
        }
    }

    private var firstBriefing: WidgetBriefing {
        entry.briefings.first ?? WidgetFeedStore.fallbackBriefing
    }

    private var isLockScreen: Bool {
        if #available(iOS 16.0, *) {
            return family == .accessoryRectangular
        }
        return false
    }
}

struct BrandMark: View {
    var body: some View {
        Text("VOXARC")
            .font(.system(size: 11, weight: .heavy))
            .foregroundColor(VoxarcColors.accent)
    }
}

struct SmallBriefingView: View {
    let briefing: WidgetBriefing

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            BrandMark()
            Text(briefing.topic)
                .font(.system(size: 11, weight: .semibold))
                .foregroundColor(VoxarcColors.secondaryText)
                .lineLimit(1)
            Spacer(minLength: 0)
            if let figure = briefing.figure {
                Text(figure)
                    .font(.system(size: 26, weight: .bold))
                    .foregroundColor(VoxarcColors.accent)
                    .lineLimit(1)
                    .minimumScaleFactor(0.5)
            }
            Text(briefing.title)
                .font(.system(size: 14, weight: .semibold))
                .foregroundColor(VoxarcColors.text)
                .lineLimit(briefing.figure == nil ? 4 : 3)
                .minimumScaleFactor(0.85)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    }
}

struct MediumBriefingsView: View {
    let briefings: [WidgetBriefing]

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                BrandMark()
                Text("Latest briefings")
                    .font(.system(size: 11, weight: .semibold))
                    .foregroundColor(VoxarcColors.secondaryText)
                    .lineLimit(1)
                Spacer(minLength: 0)
            }
            ForEach(Array(briefings.prefix(3))) { briefing in
                Link(destination: briefing.deepLink) {
                    MediumRow(briefing: briefing)
                }
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }
}

struct MediumRow: View {
    let briefing: WidgetBriefing

    var body: some View {
        HStack(alignment: .center, spacing: 8) {
            Rectangle()
                .fill(VoxarcColors.accent)
                .frame(width: 3, height: 28)
            VStack(alignment: .leading, spacing: 1) {
                Text(briefing.topic)
                    .font(.system(size: 10, weight: .semibold))
                    .foregroundColor(VoxarcColors.accent)
                    .lineLimit(1)
                Text(briefing.title)
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundColor(VoxarcColors.text)
                    .lineLimit(1)
            }
            Spacer(minLength: 0)
            if let figure = briefing.figure {
                Text(figure)
                    .font(.system(size: 14, weight: .bold))
                    .foregroundColor(VoxarcColors.accent)
                    .lineLimit(1)
                    .minimumScaleFactor(0.6)
            }
        }
    }
}

struct RectangularBriefingView: View {
    let briefing: WidgetBriefing

    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(briefing.figure.map { "\(briefing.topic) · \($0)" } ?? briefing.topic)
                .font(.system(size: 12, weight: .bold))
                .lineLimit(1)
            Text(briefing.title)
                .font(.system(size: 13))
                .lineLimit(2)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

enum VoxarcWidgetBackgroundStyle {
    case brand
    case clear
}

extension View {
    /// iOS 17 and later require containerBackground (it also supplies the system margins);
    /// earlier versions get the same look with padding and a plain background.
    @ViewBuilder
    func voxarcWidgetBackground(_ style: VoxarcWidgetBackgroundStyle) -> some View {
        let color = style == .brand ? VoxarcColors.background : Color.clear
        if #available(iOS 17.0, *) {
            self.containerBackground(for: .widget) { color }
        } else if style == .brand {
            self.padding(14).background(color)
        } else {
            self
        }
    }
}
