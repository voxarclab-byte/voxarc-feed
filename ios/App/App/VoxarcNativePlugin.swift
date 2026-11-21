import Foundation
import UIKit
import Capacitor
import CoreSpotlight
import UniformTypeIdentifiers

/// Holds the screen requested by a home-screen quick action, a Spotlight result or the
/// home-screen widget until the web layer takes it. Used on the main thread only.
final class VoxarcRouter {
    static let shared = VoxarcRouter()
    static let didQueueRoute = Notification.Name("VoxarcRouterDidQueueRoute")
    /// Prefix of the UIApplicationShortcutItemType values in Info.plist.
    static let shortcutPrefix = "io.voxarc.app.shortcut."
    private static let shortcutRoutes: Set<String> = ["latest", "brief", "saved", "search"]

    private var pending: [String: String]?

    private init() {}

    func queue(route: String, id: String? = nil) {
        var request = ["route": route]
        if let id = id, !id.isEmpty {
            request["id"] = id
        }
        pending = request
        NotificationCenter.default.post(name: VoxarcRouter.didQueueRoute, object: nil)
    }

    func take() -> [String: String]? {
        let request = pending
        pending = nil
        return request
    }

    @discardableResult
    func handle(shortcutItem: UIApplicationShortcutItem) -> Bool {
        let type = shortcutItem.type
        guard type.hasPrefix(VoxarcRouter.shortcutPrefix) else { return false }
        let route = String(type.dropFirst(VoxarcRouter.shortcutPrefix.count))
        guard VoxarcRouter.shortcutRoutes.contains(route) else { return false }
        queue(route: route)
        return true
    }

    /// URL scheme used by the home-screen widget (CFBundleURLTypes in Info.plist).
    static let urlScheme = "voxarcfeed"
    private static let maxIdLength = 128

    /// voxarcfeed://open?id=<briefing id> opens a briefing; voxarcfeed://latest (or brief, saved,
    /// search) opens that screen. Anything else is left to Capacitor.
    @discardableResult
    func handle(url: URL) -> Bool {
        guard let components = URLComponents(url: url, resolvingAgainstBaseURL: false),
              components.scheme?.lowercased() == VoxarcRouter.urlScheme,
              let host = components.host?.lowercased() else { return false }
        if host == "open" {
            let id = components.queryItems?.first(where: { $0.name == "id" })?.value ?? ""
            guard VoxarcRouter.isValidBriefingId(id) else {
                queue(route: "latest")
                return true
            }
            queue(route: "open", id: id)
            return true
        }
        guard VoxarcRouter.shortcutRoutes.contains(host) else { return false }
        queue(route: host)
        return true
    }

    static func isValidBriefingId(_ id: String) -> Bool {
        guard !id.isEmpty, id.count <= maxIdLength else { return false }
        return id.unicodeScalars.allSatisfy { scalar in
            CharacterSet.alphanumerics.contains(scalar) || scalar == "-" || scalar == "_"
        }
    }

    @discardableResult
    func handle(userActivity: NSUserActivity) -> Bool {
        guard userActivity.activityType == CSSearchableItemActionType,
              let id = userActivity.userInfo?[CSSearchableItemActivityIdentifier] as? String,
              !id.isEmpty else { return false }
        queue(route: "open", id: id)
        return true
    }
}

/// Small app-local plugin: indexes briefings in Spotlight and hands quick-action
/// and Spotlight requests to the web layer.
@objc(VoxarcNativePlugin)
public class VoxarcNativePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "VoxarcNativePlugin"
    public let jsName = "VoxarcNative"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "indexBriefings", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "takePendingRoute", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "saveDesk", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "registerPush", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "startDeadline", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "endDeadline", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "speakBriefing", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "stopBriefing", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "addCalendar", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "scanDocument", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "unlockNotes", returnType: CAPPluginReturnPromise)
    ]

    private static let spotlightDomain = "io.voxarc.app.briefings"
    private static let savedDomain = "io.voxarc.app.saved"
    private static let maxItems = 200
    private var routeObserver: NSObjectProtocol?

    override public func load() {
        routeObserver = NotificationCenter.default.addObserver(forName: VoxarcRouter.didQueueRoute, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, let request = VoxarcRouter.shared.take() else { return }
            // Retained until the web layer adds its listener, so a request is never lost.
            self.notifyListeners("route", data: request, retainUntilConsumed: true)
        }
    }

    deinit {
        if let observer = routeObserver {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    @objc func takePendingRoute(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            let request: [String: Any] = VoxarcRouter.shared.take() ?? [:]
            call.resolve(request)
        }
    }

    @objc func indexBriefings(_ call: CAPPluginCall) {
        guard CSSearchableIndex.isIndexingAvailable() else {
            call.resolve(["indexed": 0])
            return
        }
        let entries = call.getArray("items", JSObject.self) ?? []
        var built: [CSSearchableItem] = []
        let expiry = Date().addingTimeInterval(365 * 24 * 60 * 60)
        for entry in entries.prefix(VoxarcNativePlugin.maxItems) {
            guard let id = entry["id"] as? String, !id.isEmpty,
                  let title = entry["title"] as? String, !title.isEmpty else { continue }
            let attributes = CSSearchableItemAttributeSet(contentType: UTType.text)
            attributes.title = title
            let kind = entry["kind"] as? String ?? "briefing"
            var keywords = ["Voxarc", "Voxarc Lab", kind == "note" ? "note" : "briefing"]
            if let summary = entry["summary"] as? String, !summary.isEmpty {
                attributes.contentDescription = String(summary.prefix(300))
                if kind == "saved" || kind == "note" {
                    var seen = Set(keywords.map { $0.lowercased() })
                    for word in summary.lowercased().split(whereSeparator: { !$0.isLetter && !$0.isNumber }) {
                        let token = String(word)
                        if token.count < 5 || seen.contains(token) { continue }
                        keywords.append(token)
                        seen.insert(token)
                        if keywords.count > 40 { break }
                    }
                }
            }
            if let topic = entry["topic"] as? String, !topic.isEmpty {
                keywords.append(topic)
            }
            attributes.keywords = keywords
            let domain = (kind == "saved" || kind == "note") ? VoxarcNativePlugin.savedDomain : VoxarcNativePlugin.spotlightDomain
            let item = CSSearchableItem(uniqueIdentifier: id, domainIdentifier: domain, attributeSet: attributes)
            item.expirationDate = expiry
            built.append(item)
        }
        let items = built
        let index = CSSearchableIndex.default()
        // Replace the previous set so removed briefings disappear from Spotlight.
        index.deleteSearchableItems(withDomainIdentifiers: [VoxarcNativePlugin.spotlightDomain, VoxarcNativePlugin.savedDomain]) { _ in
            if items.isEmpty {
                call.resolve(["indexed": 0])
                return
            }
            index.indexSearchableItems(items) { error in
                call.resolve(["indexed": error == nil ? items.count : 0])
            }
        }
    }
}

/// Bridge view controller that registers the app-local plugin (Capacitor 8 custom native code).
class VoxarcBridgeViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(VoxarcNativePlugin())
    }
}
