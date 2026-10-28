import Foundation

/// One briefing as shown in the widget.
struct WidgetBriefing: Codable, Hashable, Identifiable {
    let id: String
    let title: String
    let topic: String
    let figure: String?
    let published: Date?

    /// Opens this briefing in the app (handled by VoxarcRouter in the app target).
    var deepLink: URL { id.isEmpty ? VoxarcDeepLink.latest : VoxarcDeepLink.briefing(id: id) }
}

/// URLs the widget hands to the app. The app parses the same format in VoxarcRouter.handle(url:).
enum VoxarcDeepLink {
    static let scheme = "voxarcfeed"

    static func briefing(id: String) -> URL {
        var components = URLComponents()
        components.scheme = scheme
        components.host = "open"
        components.queryItems = [URLQueryItem(name: "id", value: id)]
        return components.url ?? latest
    }

    static let latest: URL = URL(string: "voxarcfeed://latest") ?? URL(fileURLWithPath: "/")
}

/// Decodes the public feed (the same feed.json the app reads). Every field except id and
/// title is optional, and a malformed item is skipped instead of failing the whole feed.
enum WidgetFeedParser {
    static let topicLabels: [String: String] = [
        "arctic": "Arctic",
        "ai": "AI policy",
        "minerals": "Critical minerals",
        "geo": "Geoeconomics"
    ]
    private static let categories = ["ai", "arctic", "minerals", "geo"]

    static func parse(_ data: Data, limit: Int = 3) -> [WidgetBriefing] {
        guard let envelope = try? JSONDecoder().decode(FeedEnvelope.self, from: data) else { return [] }
        let briefings = envelope.items.map { entry -> WidgetBriefing in
            WidgetBriefing(id: entry.id,
                           title: entry.title,
                           topic: topicLabel(primary: entry.primary, topics: entry.topics),
                           figure: entry.figure,
                           published: entry.published.flatMap(parseDate))
        }
        let sorted = briefings.sorted { lhs, rhs in
            (lhs.published ?? .distantPast) > (rhs.published ?? .distantPast)
        }
        return Array(sorted.prefix(max(0, limit)))
    }

    /// Same rule as the app's category(): primary if known, else the first known topic, else AI policy.
    static func topicLabel(primary: String?, topics: [String]) -> String {
        if let primary = primary, categories.contains(primary), let label = topicLabels[primary] {
            return label
        }
        for topic in topics {
            if categories.contains(topic), let label = topicLabels[topic] {
                return label
            }
        }
        return topicLabels["ai"] ?? "AI policy"
    }

    static func parseDate(_ string: String) -> Date? {
        let withFraction = ISO8601DateFormatter()
        withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFraction.date(from: string) {
            return date
        }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: string)
    }
}

private struct FeedEnvelope: Decodable {
    let items: [FeedEntry]

    private enum CodingKeys: String, CodingKey { case items }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        var list = try container.nestedUnkeyedContainer(forKey: .items)
        var entries: [FeedEntry] = []
        while !list.isAtEnd {
            if let entry = try? list.decode(FeedEntry.self) {
                entries.append(entry)
            } else if (try? list.decode(SkippedValue.self)) == nil {
                break
            }
        }
        items = entries
    }
}

/// Consumes one array element of any shape.
private struct SkippedValue: Decodable {
    init(from decoder: Decoder) throws {}
}

private struct FeedEntry: Decodable {
    let id: String
    let title: String
    let published: String?
    let primary: String?
    let topics: [String]
    let figure: String?

    private enum CodingKeys: String, CodingKey { case id, title, published, primary, topics, stat }
    private struct Stat: Decodable { let value: String? }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        let id = try container.decode(String.self, forKey: .id).trimmingCharacters(in: .whitespacesAndNewlines)
        let title = try container.decode(String.self, forKey: .title).trimmingCharacters(in: .whitespacesAndNewlines)
        guard !id.isEmpty, !title.isEmpty else {
            throw DecodingError.dataCorruptedError(forKey: .id, in: container, debugDescription: "empty id or title")
        }
        self.id = id
        self.title = title
        published = (try? container.decodeIfPresent(String.self, forKey: .published)) ?? nil
        primary = (try? container.decodeIfPresent(String.self, forKey: .primary)) ?? nil
        topics = ((try? container.decodeIfPresent([String].self, forKey: .topics)) ?? nil) ?? []
        let stat = (try? container.decodeIfPresent(Stat.self, forKey: .stat)) ?? nil
        let value = stat?.value?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        figure = value.isEmpty ? nil : String(value.prefix(16))
    }
}

/// Where briefings come from: the live feed, then the widget's own last good copy,
/// then the snapshot bundled with the widget, then a built-in entry. Never empty.
final class WidgetFeedStore {
    static let shared = WidgetFeedStore()
    static let feedURL = URL(string: "https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json")

    private let cacheFileName = "voxarc-widget-feed.json"

    /// Shown only if both the cache and the bundled snapshot are unreadable.
    static let fallbackBriefing = WidgetBriefing(id: "", title: "Open Voxarc Feed for the latest briefings", topic: "Voxarc Lab", figure: nil, published: nil)
    static let builtIn: [WidgetBriefing] = [fallbackBriefing]

    func fetchLatest(limit: Int, completion: @escaping ([WidgetBriefing]?) -> Void) {
        guard let url = WidgetFeedStore.feedURL else {
            completion(nil)
            return
        }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        request.httpMethod = "GET"
        let task = URLSession.shared.dataTask(with: request) { [weak self] data, response, error in
            guard error == nil,
                  let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode),
                  let data = data else {
                completion(nil)
                return
            }
            let briefings = WidgetFeedParser.parse(data, limit: limit)
            guard !briefings.isEmpty else {
                completion(nil)
                return
            }
            self?.saveCache(briefings)
            completion(briefings)
        }
        task.resume()
    }

    /// Best offline answer: the last good fetch, else the bundled snapshot, else the built-in entry.
    func offlineBriefings(limit: Int) -> [WidgetBriefing] {
        let cached = loadCache()
        if !cached.isEmpty {
            return Array(cached.prefix(max(1, limit)))
        }
        let bundled = bundledBriefings(limit: limit)
        if !bundled.isEmpty {
            return bundled
        }
        return WidgetFeedStore.builtIn
    }

    func bundledBriefings(limit: Int) -> [WidgetBriefing] {
        guard let url = Bundle.main.url(forResource: "fallback_feed", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return [] }
        return WidgetFeedParser.parse(data, limit: limit)
    }

    private var cacheURL: URL? {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first?.appendingPathComponent(cacheFileName)
    }

    private func saveCache(_ briefings: [WidgetBriefing]) {
        guard let url = cacheURL, let data = try? JSONEncoder().encode(briefings) else { return }
        try? data.write(to: url, options: .atomic)
    }

    private func loadCache() -> [WidgetBriefing] {
        guard let url = cacheURL, let data = try? Data(contentsOf: url),
              let briefings = try? JSONDecoder().decode([WidgetBriefing].self, from: data) else { return [] }
        return briefings.filter { !$0.id.isEmpty && !$0.title.isEmpty }
    }
}
