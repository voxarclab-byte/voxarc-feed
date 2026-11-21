import XCTest

/// Drives the iOS Simulator for the App Review explainer. Each method is one clip.
/// Recording, Face ID match, and the sample notification are done on the Mac by
/// scripts/sim_footage.sh. Document scan is not covered: VisionKit's camera
/// scanner does not run in the Simulator.
final class FootageUITests: XCTestCase {
    let app = XCUIApplication()

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    func testColdLaunch() throws {
        app.launch()
        let skip = app.buttons["Continue without an account"]
        XCTAssertTrue(skip.waitForExistence(timeout: 25), "Welcome did not appear after the globe")
        sleep(1)
        tap(skip)
        XCTAssertTrue(waitForCards(), "Home cards did not appear")
        sleep(2)
    }

    func testDossierSaveAndNote() throws {
        launchToDesk()
        XCTAssertTrue(openSignal(containing: "chip") || openSignal(containing: "BIS") || openFirstSignal(), "No signal card opened")
        sleep(1)
        swipe(2)
        if let save = find("Save signal", timeout: 8) ?? find("Save", timeout: 4) {
            tap(save)
        }
        sleep(1)
        swipe(3)
        guard let more = find("More", timeout: 10) else {
            XCTFail("More was not on the dossier")
            return
        }
        tap(more)
        guard let note = find("Private Note", timeout: 8) else {
            XCTFail("Private Note was not offered")
            return
        }
        tap(note)
        let field = app.textViews.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 8), "Note field did not open")
        tap(field)
        field.typeText("Reviewer note kept on this device.")
        if let saveNote = find("Save Private Note", timeout: 6) { tap(saveNote) }
        sleep(2)
    }

    func testLiveActivityLockScreen() throws {
        launchToDesk()
        XCTAssertTrue(openSignal(containing: "chip") || openFirstSignal(), "No signal opened for the countdown")
        swipe(4)
        guard let track = find("Track deadline on the Lock Screen", timeout: 12) ?? find("Track on the Lock Screen", timeout: 4) else {
            XCTFail("Lock Screen control was not on the signal")
            return
        }
        tap(track)
        sleep(2)
        pressLock()
        sleep(4)
    }

    func testHomeScreenWidget() throws {
        launchToDesk()
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        spring.activate()
        let wallpaper = spring.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.15))
        wallpaper.press(forDuration: 1.6)
        sleep(1)
        if spring.buttons["Edit Home Screen"].waitForExistence(timeout: 3) {
            spring.buttons["Edit Home Screen"].tap()
        } else if spring.buttons["Edit"].exists {
            spring.buttons["Edit"].tap()
        }
        sleep(1)
        let plus = spring.buttons["Add Widget"].exists ? spring.buttons["Add Widget"] : spring.buttons["Add"]
        if plus.waitForExistence(timeout: 5) {
            plus.tap()
        } else {
            spring.coordinate(withNormalizedOffset: CGVector(dx: 0.08, dy: 0.08)).tap()
        }
        let search = spring.searchFields.firstMatch
        if search.waitForExistence(timeout: 6) {
            search.tap()
            search.typeText("Voxarc")
        }
        sleep(1)
        let cell = spring.cells.containing(NSPredicate(format: "label CONTAINS[c] 'Voxarc'")).firstMatch
        let row = spring.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc'")).firstMatch
        if cell.waitForExistence(timeout: 8) {
            cell.tap()
        } else if row.exists {
            row.tap()
        }
        sleep(1)
        if spring.buttons["Add Widget"].waitForExistence(timeout: 4) {
            spring.buttons["Add Widget"].tap()
        }
        sleep(1)
        if spring.buttons["Done"].exists { spring.buttons["Done"].tap() }
        sleep(2)
        let shown = spring.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc'")).firstMatch.exists
            || spring.icons["Voxarc Feed"].exists
        XCTAssertTrue(shown, "Widget gallery did not show Voxarc")
    }

    func testQuickActions() throws {
        launchToDesk()
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let icon = spring.icons["Voxarc Feed"]
        XCTAssertTrue(icon.waitForExistence(timeout: 10), "Home screen icon was not visible")
        icon.press(forDuration: 1.3)
        let latest = spring.buttons["Latest briefing"].exists ? spring.buttons["Latest briefing"] : spring.staticTexts["Latest briefing"]
        XCTAssertTrue(latest.waitForExistence(timeout: 6), "Quick actions were not shown")
        sleep(2)
    }

    func testSpotlightSavedSignal() throws {
        launchToDesk()
        XCTAssertTrue(openFirstSignal(), "No signal to save for Spotlight")
        let title = firstLongLabel() ?? "signal"
        if let save = find("Save signal", timeout: 8) ?? find("Save", timeout: 4) { tap(save) }
        sleep(2)
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        spring.swipeDown()
        var search = spring.searchFields.firstMatch
        if !search.waitForExistence(timeout: 4) {
            spring.swipeDown()
            search = spring.searchFields.firstMatch
        }
        XCTAssertTrue(search.waitForExistence(timeout: 8), "Spotlight search field did not open")
        search.tap()
        let query = String(title.prefix(18))
        search.typeText(query)
        sleep(2)
        let pred = NSPredicate(format: "label CONTAINS[c] 'Voxarc' OR label CONTAINS[c] %@", query)
        let hit = spring.staticTexts.matching(pred).firstMatch
        XCTAssertTrue(hit.waitForExistence(timeout: 10), "Spotlight did not show a Voxarc result for \(query)")
        sleep(2)
    }

    func testShortcutsList() throws {
        launchToDesk()
        let shortcuts = XCUIApplication(bundleIdentifier: "com.apple.shortcuts")
        shortcuts.launch()
        sleep(2)
        if shortcuts.buttons["Allow"].exists { shortcuts.buttons["Allow"].tap() }
        if shortcuts.buttons["OK"].exists { shortcuts.buttons["OK"].tap() }
        let search = shortcuts.searchFields.firstMatch
        if search.waitForExistence(timeout: 5) {
            search.tap()
            search.typeText("Voxarc")
        }
        sleep(2)
        let hit = shortcuts.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc' OR label CONTAINS[c] 'Arctic' OR label CONTAINS[c] 'Saved signals'")).firstMatch
        XCTAssertTrue(hit.waitForExistence(timeout: 10), "Shortcuts did not list a Voxarc shortcut")
        if hit.isHittable { hit.tap() }
        sleep(2)
    }

    func testFaceIDNotes() throws {
        launchToDesk()
        XCTAssertTrue(openFirstSignal(), "No signal for the locked note")
        swipe(3)
        if let more = find("More", timeout: 8) { tap(more) }
        if let note = find("Private Note", timeout: 6) {
            tap(note)
            let field = app.textViews.firstMatch
            if field.waitForExistence(timeout: 6) {
                tap(field)
                field.typeText("Locked note.")
                if let saveNote = find("Save Private Note", timeout: 4) { tap(saveNote) }
                sleep(1)
            }
        }
        if let back = find("Back", timeout: 4) { tap(back) }
        if let bell = find("Alerts and settings", timeout: 6) { tap(bell) }
        if let tour = find("What you can do", timeout: 8) { tap(tour) }
        if let face = find("Face ID for notes", timeout: 8) { tap(face) }
        if let lock = app.switches["Face ID lock"].exists ? app.switches["Face ID lock"] : find("Face ID lock", timeout: 4) {
            tap(lock)
        }
        sleep(2)
        if let back2 = find("Settings", timeout: 4) ?? find("Back", timeout: 2) { tap(back2) }
        if app.tabBars.buttons["Watchlist"].waitForExistence(timeout: 4) {
            app.tabBars.buttons["Watchlist"].tap()
        }
        sleep(1)
        if let notes = find("Private Notes", timeout: 4) { tap(notes) }
        sleep(1)
        if let unlock = find("Unlock with Face ID", timeout: 6) { tap(unlock) }
        sleep(3)
    }

    func testCalendarReminder() throws {
        launchToDesk()
        XCTAssertTrue(openFirstSignal(), "No signal for the calendar")
        swipe(4)
        guard let add = find("Add deadline to calendar", timeout: 12) ?? find("Add to calendar", timeout: 4) else {
            XCTFail("Calendar action was not on the signal")
            return
        }
        tap(add)
        let allow = app.alerts.buttons["Allow Full Access"].exists ? app.alerts.buttons["Allow Full Access"] : app.alerts.buttons["Allow"]
        if allow.waitForExistence(timeout: 3) { allow.tap() }
        let added = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'calendar'")).firstMatch
        XCTAssertTrue(added.waitForExistence(timeout: 10), "Calendar confirmation did not appear")
        sleep(2)
    }

    func testAudioBriefing() throws {
        launchToDesk()
        XCTAssertTrue(waitForCards(), "Signals were not on the device before the brief")
        guard let bell = find("Alerts and settings", timeout: 8) else {
            XCTFail("Settings bell was not visible")
            return
        }
        tap(bell)
        guard let tour = find("What you can do", timeout: 8) else { XCTFail("On-device list missing"); return }
        tap(tour)
        guard let audio = find("Daily audio brief", timeout: 8) else { XCTFail("Audio brief row missing"); return }
        tap(audio)
        guard let play = find("Play the brief", timeout: 8) else { XCTFail("Play the brief was not shown"); return }
        tap(play)
        let playing = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Playing' OR label CONTAINS[c] 'Your voxarc brief'")).firstMatch
        XCTAssertTrue(playing.waitForExistence(timeout: 8), "The brief did not start from stored signals")
        XCTAssertFalse(app.staticTexts["No signals are stored on this device yet."].exists)
        sleep(2)
    }

    func testTopicAlertsPrompt() throws {
        launchToDesk()
        guard let bell = find("Alerts and settings", timeout: 8) else { XCTFail("Settings bell missing"); return }
        tap(bell)
        guard let tour = find("What you can do", timeout: 8) else { XCTFail("On-device list missing"); return }
        tap(tour)
        guard let row = find("Topic alerts", timeout: 8) else { XCTFail("Topic alerts row missing"); return }
        tap(row)
        if let toggle = app.switches["Topic alerts"].exists ? app.switches["Topic alerts"] : find("Topic alerts", timeout: 4) {
            tap(toggle)
        }
        sleep(1)
        if let preview = find("Preview an alert", timeout: 6) { tap(preview) }
        let card = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'New high-impact signal'")).firstMatch
        XCTAssertTrue(card.waitForExistence(timeout: 8), "Topic alert preview did not appear")
        sleep(2)
    }

    func testIPadSplit() throws {
        XCUIDevice.shared.orientation = .landscapeLeft
        launchToDesk()
        XCTAssertTrue(openFirstSignal(), "iPad did not open a signal")
        sleep(1)
        swipe(2)
        if let more = find("More", timeout: 8) {
            tap(more)
            if let note = find("Private Note", timeout: 6) {
                tap(note)
                let field = app.textViews.firstMatch
                if field.waitForExistence(timeout: 5) {
                    tap(field)
                    field.typeText("Note beside the list.")
                    if let saveNote = find("Save Private Note", timeout: 4) { tap(saveNote) }
                }
            }
        }
        sleep(2)
        let list = app.staticTexts["Top Signals Today"].exists || app.buttons["Save signal"].exists
        let detail = app.buttons["Save"].exists || app.buttons["Share Signal"].exists || app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Note beside'")).firstMatch.exists
        XCTAssertTrue(list && detail, "iPad landscape did not show the list and the signal together")
    }

    // MARK: - helpers

    private func launchToDesk() {
        app.launch()
        let intro = app.buttons["Skip introduction"]
        if intro.waitForExistence(timeout: 6) { tap(intro) }
        let skip = app.buttons["Continue without an account"]
        if skip.waitForExistence(timeout: 12) { tap(skip) }
        _ = waitForCards()
    }

    private func waitForCards() -> Bool {
        let save = app.buttons["Save signal"]
        if save.waitForExistence(timeout: 35) { return true }
        return app.staticTexts["Top Signals Today"].waitForExistence(timeout: 8)
    }

    private func find(_ label: String, timeout: TimeInterval) -> XCUIElement? {
        let exact = NSPredicate(format: "label == %@", label)
        let contains = NSPredicate(format: "label CONTAINS[c] %@", label)
        let id = NSPredicate(format: "identifier == %@", label)
        let deadline = Date().addingTimeInterval(timeout)
        let queries: [XCUIElementQuery] = [
            app.buttons.matching(exact),
            app.buttons.matching(contains),
            app.switches.matching(exact),
            app.switches.matching(contains),
            app.staticTexts.matching(exact),
            app.staticTexts.matching(contains),
            app.descendants(matching: .any).matching(id)
        ]
        while Date() < deadline {
            for query in queries {
                let el = query.firstMatch
                if el.exists { return el }
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        }
        return nil
    }

    private func tap(_ el: XCUIElement) {
        if el.isHittable {
            el.tap()
        } else if el.exists {
            el.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        }
    }

    private func swipe(_ times: Int) {
        for _ in 0..<times {
            app.swipeUp()
            sleep(1)
        }
    }

    private func openSignal(containing text: String) -> Bool {
        guard waitForCards() else { return false }
        let pred = NSPredicate(format: "label CONTAINS[c] %@", text)
        for _ in 0..<5 {
            let textMatch = app.staticTexts.matching(pred).firstMatch
            if textMatch.exists {
                tap(textMatch)
                return true
            }
            let buttonMatch = app.buttons.matching(pred).firstMatch
            if buttonMatch.exists {
                tap(buttonMatch)
                return true
            }
            app.swipeUp()
        }
        return false
    }

    private func openFirstSignal() -> Bool {
        guard waitForCards() else { return false }
        let skip: Set<String> = [
            "Save signal", "Share Signal", "View All", "Contact us", "Sign in",
            "Alerts and settings", "Voxarc", "Dashboard", "Signals", "Watchlist", "Ask",
            "Continue without an account", "Skip introduction"
        ]
        let buttons = app.buttons.allElementsBoundByIndex
        for button in buttons.prefix(40) {
            let label = button.label.trimmingCharacters(in: .whitespacesAndNewlines)
            if label.count > 20 && !skip.contains(label) && button.isHittable && button.frame.width > 80 {
                button.tap()
                return true
            }
        }
        let save = app.buttons["Save signal"]
        if save.exists {
            let frame = save.frame
            app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0))
                .withOffset(CGVector(dx: max(24, frame.minX - 36), dy: frame.midY))
                .tap()
            return true
        }
        return false
    }

    private func firstLongLabel() -> String? {
        for button in app.buttons.allElementsBoundByIndex.prefix(30) {
            let label = button.label.trimmingCharacters(in: .whitespacesAndNewlines)
            if label.count > 20 && label != "Save signal" && label != "Share Signal" {
                return label
            }
        }
        return nil
    }

    private func pressLock() {
        let device = XCUIDevice.shared
        let sel = NSSelectorFromString("pressLockButton")
        if device.responds(to: sel) {
            device.perform(sel)
        }
    }
}
