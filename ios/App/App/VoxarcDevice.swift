import Foundation
import UIKit
import Capacitor
import ActivityKit
import AVFoundation
import BackgroundTasks
import EventKit
import LocalAuthentication
import MediaPlayer
import UserNotifications
import Vision
import VisionKit

/// Desk snapshot the App Intents and the background refresh read when the web view is not open.
enum VoxarcDeskStore {
    static let fileName = "voxarc-desk.json"
    static let refreshId = "io.voxarc.app.refresh"
    static let feedURL = URL(string: "https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json")!

    static func fileURL() -> URL {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent(fileName)
    }

    static func write(_ object: [String: Any]) {
        guard JSONSerialization.isValidJSONObject(object),
              let data = try? JSONSerialization.data(withJSONObject: object) else { return }
        try? data.write(to: fileURL(), options: .atomic)
    }

    static func read() -> [String: Any]? {
        guard let data = try? Data(contentsOf: fileURL()),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        return obj
    }

    static func arcticLines(limit: Int = 3) -> [String] {
        let items = (read()?["items"] as? [[String: Any]]) ?? []
        let arctic = items.filter { item in
            let topics = (item["topics"] as? [String]) ?? []
            let topic = (item["topic"] as? String) ?? ""
            return topics.contains("arctic") || topics.contains("arctic-security") || topic.lowercased().contains("arctic")
        }
        let picked = (arctic.isEmpty ? items : arctic).prefix(limit)
        if picked.isEmpty { return ["No Arctic signals are saved on this iPhone yet. Open voxarc to refresh."] }
        return picked.enumerated().map { idx, item in
            let title = (item["title"] as? String) ?? "Signal"
            return "\(idx + 1). \(title)"
        }
    }
}

extension VoxarcNativePlugin {
    @objc func saveDesk(_ call: CAPPluginCall) {
        let items = call.getArray("items", JSObject.self) ?? []
        let topics = call.getArray("topics", String.self) ?? []
        let alerts = call.getBool("alerts") ?? false
        VoxarcDeskStore.write([
            "items": items,
            "topics": topics,
            "alerts": alerts,
            "savedAt": ISO8601DateFormatter().string(from: Date())
        ])
        VoxarcRefresh.schedule()
        call.resolve(["ok": true])
    }

    @objc func registerPush(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge]) { granted, _ in
                DispatchQueue.main.async {
                    guard granted else {
                        call.resolve([
                            "ok": false,
                            "remote": false,
                            "reason": "Notifications are off for this device. Background fetch still posts a local notification."
                        ])
                        return
                    }
                    UIApplication.shared.registerForRemoteNotifications()
                    let token = UserDefaults.standard.string(forKey: "vx.apnsToken") ?? ""
                    call.resolve([
                        "ok": true,
                        "remote": !token.isEmpty,
                        "token": token,
                        "reason": token.isEmpty ? "Waiting for the device token. Background fetch still posts a local notification." : ""
                    ])
                }
            }
        }
    }

    @objc func startDeadline(_ call: CAPPluginCall) {
        guard #available(iOS 16.2, *) else {
            call.resolve(["ok": false, "reason": "Live Activities need iOS 16.2"])
            return
        }
        let id = call.getString("id") ?? ""
        let title = call.getString("title") ?? "Deadline"
        let topic = call.getString("topic") ?? "voxarc"
        let millis = call.getDouble("endsAt") ?? (Date().timeIntervalSince1970 + 90 * 86400) * 1000
        let end = Date(timeIntervalSince1970: millis / 1000)
        let attributes = VoxarcDeadlineAttributes(signalId: id, topic: topic)
        let state = VoxarcDeadlineAttributes.ContentState(endsAt: end, title: title)
        do {
            let content = ActivityContent(state: state, staleDate: end)
            _ = try Activity.request(attributes: attributes, content: content, pushType: nil)
            call.resolve(["ok": true])
        } catch {
            call.resolve(["ok": false, "reason": error.localizedDescription])
        }
    }

    @objc func endDeadline(_ call: CAPPluginCall) {
        guard #available(iOS 16.2, *) else { call.resolve(["ok": true]); return }
        Task {
            for activity in Activity<VoxarcDeadlineAttributes>.activities {
                await activity.end(nil, dismissalPolicy: .immediate)
            }
            call.resolve(["ok": true])
        }
    }

    @objc func speakBriefing(_ call: CAPPluginCall) {
        let text = call.getString("text") ?? ""
        DispatchQueue.main.async {
            VoxarcSpeech.shared.speak(text)
            call.resolve(["ok": true])
        }
    }

    @objc func stopBriefing(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            VoxarcSpeech.shared.stop()
            call.resolve(["ok": true])
        }
    }

    @objc func addCalendar(_ call: CAPPluginCall) {
        let title = call.getString("title") ?? "Voxarc deadline"
        let notes = call.getString("notes") ?? ""
        let millis = call.getDouble("startsAt") ?? Date().timeIntervalSince1970 * 1000
        let start = Date(timeIntervalSince1970: millis / 1000)
        let store = EKEventStore()
        let finish: (Bool, Error?) -> Void = { granted, error in
            guard granted else {
                call.resolve(["ok": false, "reason": error?.localizedDescription ?? "Calendar access was not allowed"])
                return
            }
            let event = EKEvent(eventStore: store)
            event.title = title
            event.notes = notes
            event.startDate = start
            event.endDate = start.addingTimeInterval(30 * 60)
            event.calendar = store.defaultCalendarForNewEvents
            let alarm = EKAlarm(relativeOffset: -24 * 60 * 60)
            event.addAlarm(alarm)
            do {
                try store.save(event, span: .thisEvent)
                call.resolve(["ok": true])
            } catch {
                call.resolve(["ok": false, "reason": error.localizedDescription])
            }
        }
        if #available(iOS 17.0, *) {
            store.requestFullAccessToEvents { granted, error in finish(granted, error) }
        } else {
            store.requestAccess(to: .event) { granted, error in finish(granted, error) }
        }
    }

    @objc func scanDocument(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            guard VNDocumentCameraViewController.isSupported,
                  let host = self.bridge?.viewController else {
                call.resolve(["ok": false, "text": "", "reason": "Document camera is not available"])
                return
            }
            let scanner = VoxarcScanner { text in
                call.resolve(["ok": !text.isEmpty, "text": text])
            }
            VoxarcScanner.retain(scanner)
            host.present(scanner.controller, animated: true)
        }
    }

    @objc func unlockNotes(_ call: CAPPluginCall) {
        let context = LAContext()
        var error: NSError?
        let policy: LAPolicy = .deviceOwnerAuthentication
        guard context.canEvaluatePolicy(policy, error: &error) else {
            call.resolve(["ok": false, "reason": error?.localizedDescription ?? "Face ID is not available. Use the passcode in the app."])
            return
        }
        context.evaluatePolicy(policy, localizedReason: "Unlock private notes in voxarc") { ok, evalError in
            call.resolve(["ok": ok, "reason": evalError?.localizedDescription ?? ""])
        }
    }
}

/// Spoken daily brief. Audio session stays active with the screen locked.
final class VoxarcSpeech: NSObject, AVSpeechSynthesizerDelegate {
    static let shared = VoxarcSpeech()
    private let synth = AVSpeechSynthesizer()

    private override init() {
        super.init()
        synth.delegate = self
    }

    func speak(_ text: String) {
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? session.setActive(true)
        synth.stopSpeaking(at: .immediate)
        let utterance = AVSpeechUtterance(string: String(text.prefix(4000)))
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.95
        utterance.voice = AVSpeechSynthesisVoice(language: "en-US")
        var info = [String: Any]()
        info[MPMediaItemPropertyTitle] = "voxarc daily brief"
        info[MPMediaItemPropertyArtist] = "voxarc"
        info[MPNowPlayingInfoPropertyPlaybackRate] = 1.0
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
        let center = MPRemoteCommandCenter.shared()
        center.playCommand.isEnabled = true
        center.pauseCommand.isEnabled = true
        center.stopCommand.isEnabled = true
        center.stopCommand.addTarget { [weak self] _ in
            self?.stop()
            return .success
        }
        center.pauseCommand.addTarget { [weak self] _ in
            self?.synth.pauseSpeaking(at: .word)
            return .success
        }
        center.playCommand.addTarget { [weak self] _ in
            self?.synth.continueSpeaking()
            return .success
        }
        UIApplication.shared.beginReceivingRemoteControlEvents()
        synth.speak(utterance)
    }

    func stop() {
        synth.stopSpeaking(at: .immediate)
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
    }
}

final class VoxarcScanner: NSObject, VNDocumentCameraViewControllerDelegate {
    private static var retained: VoxarcScanner?
    let controller = VNDocumentCameraViewController()
    private let done: (String) -> Void

    init(done: @escaping (String) -> Void) {
        self.done = done
        super.init()
        controller.delegate = self
    }

    static func retain(_ scanner: VoxarcScanner) { retained = scanner }

    func documentCameraViewController(_ controller: VNDocumentCameraViewController, didFinishWith scan: VNDocumentCameraScan) {
        controller.dismiss(animated: true)
        var pages: [String] = []
        let group = DispatchGroup()
        for i in 0..<scan.pageCount {
            group.enter()
            let image = scan.imageOfPage(at: i)
            VoxarcScanner.recognize(image) { text in
                if !text.isEmpty { pages.append(text) }
                group.leave()
            }
        }
        group.notify(queue: .main) {
            self.done(pages.joined(separator: "\n"))
            VoxarcScanner.retained = nil
        }
    }

    func documentCameraViewControllerDidCancel(_ controller: VNDocumentCameraViewController) {
        controller.dismiss(animated: true)
        done("")
        VoxarcScanner.retained = nil
    }

    func documentCameraViewController(_ controller: VNDocumentCameraViewController, didFailWithError error: Error) {
        controller.dismiss(animated: true)
        done("")
        VoxarcScanner.retained = nil
    }

    private static func recognize(_ image: UIImage, done: @escaping (String) -> Void) {
        guard let cg = image.cgImage else { done(""); return }
        let request = VNRecognizeTextRequest { request, _ in
            let lines = (request.results as? [VNRecognizedTextObservation])?.compactMap { $0.topCandidates(1).first?.string } ?? []
            done(lines.joined(separator: "\n"))
        }
        request.recognitionLevel = .accurate
        let handler = VNImageRequestHandler(cgImage: cg, options: [:])
        DispatchQueue.global(qos: .userInitiated).async {
            try? handler.perform([request])
        }
    }
}

enum VoxarcRefresh {
    static func register() {
        BGTaskScheduler.shared.register(forTaskWithIdentifier: VoxarcDeskStore.refreshId, using: nil) { task in
            guard let refresh = task as? BGAppRefreshTask else { task.setTaskCompleted(success: false); return }
            handle(refresh)
        }
    }

    static func schedule() {
        let request = BGAppRefreshTaskRequest(identifier: VoxarcDeskStore.refreshId)
        request.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        try? BGTaskScheduler.shared.submit(request)
    }

    private static func handle(_ task: BGAppRefreshTask) {
        schedule()
        let work = URLSession.shared.dataTask(with: VoxarcDeskStore.feedURL) { data, _, _ in
            defer { task.setTaskCompleted(success: true) }
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let items = json["items"] as? [[String: Any]] else { return }
            let desk = VoxarcDeskStore.read()
            let alerts = (desk?["alerts"] as? Bool) ?? false
            guard alerts else { return }
            let topics = Set((desk?["topics"] as? [String]) ?? [])
            let seen = UserDefaults.standard.stringArray(forKey: "vx.pushSeen") ?? []
            let fresh = items.filter { item in
                let id = (item["id"] as? String) ?? ""
                guard !id.isEmpty, !seen.contains(id) else { return false }
                let impact = ((item["signal"] as? [String: Any])?["importance"] as? String) ?? ""
                let high = impact.lowercased() == "high" || ((item["signal"] as? [String: Any])?["impact"] as? String)?.lowercased() == "high"
                let itemTopics = (item["topics"] as? [String]) ?? []
                let followed = topics.isEmpty || !topics.isDisjoint(with: Set(itemTopics))
                return high && followed
            }
            guard let first = fresh.first else { return }
            let content = UNMutableNotificationContent()
            content.title = "New high-impact signal"
            content.body = (first["title"] as? String) ?? "Open voxarc"
            content.sound = .default
            let request = UNNotificationRequest(identifier: "vx-topic-\(first["id"] as? String ?? "x")", content: content, trigger: nil)
            UNUserNotificationCenter.current().add(request)
            var next = seen
            fresh.forEach { if let id = $0["id"] as? String { next.append(id) } }
            UserDefaults.standard.set(Array(next.suffix(400)), forKey: "vx.pushSeen")
        }
        task.expirationHandler = { work.cancel() }
        work.resume()
    }
}
