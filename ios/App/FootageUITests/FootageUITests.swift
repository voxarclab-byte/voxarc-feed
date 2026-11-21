import XCTest

/// Drives the iOS Simulator for the App Review explainer. Each method is one clip.
/// The Codemagic script records the simulator around the test. Document scan is not
/// covered: VisionKit's camera scanner does not run in the Simulator.
final class FootageUITests: XCTestCase {
    let app = XCUIApplication()

    override func setUpWithError() throws {
        continueAfterFailure = false
        app.launchArguments += ["-footage"]
    }

    func testColdLaunch() throws {
        app.launch()
        // Let the globe play. Tapping the overlay would skip it.
        let skip = app.buttons["Continue without an account"]
        XCTAssertTrue(skip.waitForExistence(timeout: 20), "Welcome did not appear after the globe")
        sleep(1)
        skip.tap()
        XCTAssertTrue(waitForHome(), "Home did not appear")
        sleep(2)
    }

    func testDossierSaveAndNote() throws {
        launchToDesk()
        let opened = openSignal(containing: "chip") || openSignal(containing: "BIS") || openFirstSignal()
        XCTAssertTrue(opened, "No chip-control signal was on the desk")
        sleep(1)
        app.swipeUp()
        sleep(1)
        app.swipeUp()
        let save = button("Save signal") ?? button("Save")
        XCTAssertNotNil(save, "Save was not on the signal")
        save?.tap()
        sleep(1)
        if let more = button("More", timeout: 4) { more.tap() }
        let note = button("Private Note", timeout: 8)
        XCTAssertNotNil(note, "Private Note was not offered")
        note?.tap()
        let field = app.textViews.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 6))
        field.tap()
        field.typeText("Reviewer note kept on this device.")
        button("Save Private Note")?.tap()
        sleep(2)
    }

    func testLiveActivityLockScreen() throws {
        launchToDesk()
        _ = openSignal(containing: "chip") || openFirstSignal()
        let track = button("Track deadline on the Lock Screen", timeout: 8) ?? button("Track on the Lock Screen", timeout: 4)
        XCTAssertNotNil(track, "Lock Screen control was not on the signal")
        track?.tap()
        sleep(2)
        pressLock()
        sleep(3)
    }

    func testHomeScreenWidget() throws {
        launchToDesk()
        sleep(1)
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let icon = spring.icons["Voxarc Feed"].exists ? spring.icons["Voxarc Feed"] : spring.icons.firstMatch
        icon.press(forDuration: 1.4)
        sleep(1)
        let edit = spring.buttons["Edit Home Screen"].exists ? spring.buttons["Edit Home Screen"] : spring.buttons["Edit"]
        if edit.waitForExistence(timeout: 4) { edit.tap() }
        let add = spring.buttons["Add Widget"].exists ? spring.buttons["Add Widget"] : spring.buttons["Add"]
        if add.waitForExistence(timeout: 4) {
            add.tap()
            let search = spring.searchFields.firstMatch
            if search.waitForExistence(timeout: 4) {
                search.tap()
                search.typeText("Voxarc")
            }
            let widget = spring.cells.containing(NSPredicate(format: "label CONTAINS[c] 'Voxarc'")).firstMatch
            if widget.waitForExistence(timeout: 6) { widget.tap(); sleep(1) }
            if spring.buttons["Add Widget"].waitForExistence(timeout: 3) { spring.buttons["Add Widget"].tap() }
            sleep(1)
            if spring.buttons["Done"].exists { spring.buttons["Done"].tap() }
        }
        sleep(2)
        XCTAssertTrue(spring.buttons["Edit Home Screen"].exists || spring.icons["Voxarc Feed"].exists || spring.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc'")).firstMatch.exists, "Widget sheet did not show Voxarc")
    }

    func testQuickActions() throws {
        launchToDesk()
        sleep(1)
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let icon = spring.icons["Voxarc Feed"]
        XCTAssertTrue(icon.waitForExistence(timeout: 8), "Home screen icon was not visible")
        icon.press(forDuration: 1.3)
        let latest = spring.buttons["Latest briefing"].exists ? spring.buttons["Latest briefing"] : spring.staticTexts["Latest briefing"]
        XCTAssertTrue(latest.waitForExistence(timeout: 5), "Quick actions were not shown")
        sleep(2)
    }

    func testSpotlightSavedSignal() throws {
        launchToDesk()
        _ = openSignal(containing: "tungsten") || openSignal(containing: "mines") || openFirstSignal()
        let save = button("Save signal") ?? button("Save")
        save?.tap()
        sleep(2)
        XCUIDevice.shared.press(.home)
        sleep(1)
        let spring = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        spring.swipeDown()
        let search = spring.searchFields.firstMatch
        if !search.waitForExistence(timeout: 4) {
            spring.swipeDown()
        }
        XCTAssertTrue(search.waitForExistence(timeout: 6), "Spotlight search field did not open")
        search.tap()
        search.typeText("tungsten")
        sleep(2)
        let hit = spring.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc' OR label CONTAINS[c] 'tungsten' OR label CONTAINS[c] 'mines'")).firstMatch
        XCTAssertTrue(hit.waitForExistence(timeout: 8), "Spotlight did not show a Voxarc result")
        sleep(2)
    }

    func testShortcutsList() throws {
        launchToDesk()
        sleep(1)
        let shortcuts = XCUIApplication(bundleIdentifier: "com.apple.shortcuts")
        shortcuts.launch()
        sleep(2)
        if shortcuts.buttons["Allow"].exists { shortcuts.buttons["Allow"].tap() }
        let search = shortcuts.searchFields.firstMatch
        if search.waitForExistence(timeout: 4) {
            search.tap()
            search.typeText("Voxarc")
        } else if shortcuts.buttons["Search"].exists {
            shortcuts.buttons["Search"].tap()
            shortcuts.typeText("Voxarc")
        }
        sleep(2)
        let hit = shortcuts.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Voxarc' OR label CONTAINS[c] 'Arctic' OR label CONTAINS[c] 'Saved signals'")).firstMatch
        XCTAssertTrue(hit.waitForExistence(timeout: 8), "Shortcuts did not list a Voxarc shortcut")
        sleep(2)
    }

    func testFaceIDNotes() throws {
        enrollFace()
        launchToDesk()
        _ = openFirstSignal()
        if let more = button("More", timeout: 6) { more.tap() }
        button("Private Note", timeout: 6)?.tap()
        let field = app.textViews.firstMatch
        if field.waitForExistence(timeout: 5) {
            field.tap()
            field.typeText("Locked note.")
            button("Save Private Note")?.tap()
            sleep(1)
        }
        XCUIDevice.shared.press(.home)
        // Open the lock screen from Settings via the app again.
        app.activate()
        button("Back", timeout: 4)?.tap()
        app.buttons["Alerts and settings"].tap()
        button("What you can do", timeout: 6)?.tap()
        button("Face ID for notes", timeout: 6)?.tap()
        let lock = app.switches["Face ID lock"]
        if lock.waitForExistence(timeout: 4) { lock.tap() } else { button("Face ID lock", timeout: 3)?.tap() }
        sleep(1)
        matchFace()
        button("Back", timeout: 3)?.tap()
        app.tabBars.buttons["Watchlist"].tap()
        sleep(1)
        if app.buttons["Private Notes"].exists { app.buttons["Private Notes"].tap() }
        sleep(1)
        if app.buttons["Unlock with Face ID"].waitForExistence(timeout: 4) {
            app.buttons["Unlock with Face ID"].tap()
            sleep(1)
            matchFace()
        }
        sleep(2)
    }

    func testCalendarReminder() throws {
        launchToDesk()
        _ = openFirstSignal()
        let add = button("Add deadline to calendar", timeout: 8) ?? button("Add to calendar", timeout: 4)
        XCTAssertNotNil(add, "Calendar action was not on the signal")
        add?.tap()
        let allow = app.alerts.buttons["Allow Full Access"].exists ? app.alerts.buttons["Allow Full Access"] : app.alerts.buttons["Allow"]
        if allow.waitForExistence(timeout: 4) { allow.tap() }
        sleep(2)
        let added = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'calendar'")).firstMatch
        XCTAssertTrue(added.waitForExistence(timeout: 8), "Calendar confirmation did not appear")
        sleep(2)
    }

    func testAudioBriefing() throws {
        launchToDesk()
        app.buttons["Alerts and settings"].tap()
        button("What you can do", timeout: 6)?.tap()
        button("Daily audio brief", timeout: 6)?.tap()
        let play = button("Play the brief", timeout: 6)
        XCTAssertNotNil(play, "Play the brief was not shown")
        play?.tap()
        sleep(3)
        let playing = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Playing'")).firstMatch
        XCTAssertTrue(playing.waitForExistence(timeout: 6), "The brief did not start")
        sleep(2)
    }

    func testTopicAlertsPrompt() throws {
        launchToDesk()
        app.buttons["Alerts and settings"].tap()
        button("What you can do", timeout: 6)?.tap()
        button("Topic alerts", timeout: 6)?.tap()
        let toggle = app.switches["Topic alerts"]
        if toggle.waitForExistence(timeout: 4) { toggle.tap() } else { button("Topic alerts", timeout: 2)?.tap() }
        let allow = app.alerts.buttons["Allow"]
        XCTAssertTrue(allow.waitForExistence(timeout: 8), "Notification permission prompt did not appear")
        sleep(2)
        allow.tap()
        sleep(1)
    }

    func testIPadSplit() throws {
        launchToDesk()
        _ = openFirstSignal()
        sleep(2)
        // The list stays beside the signal from about 820 points wide.
        XCTAssertTrue(app.staticTexts["Top Signals Today"].exists || app.buttons["Save signal"].exists || app.buttons["Save"].exists, "iPad detail did not open")
        sleep(2)
    }

    // MARK: - helpers

    private func launchToDesk() {
        app.launch()
        let intro = app.buttons["Skip introduction"]
        if intro.waitForExistence(timeout: 4) { intro.tap() }
        let skip = app.buttons["Continue without an account"]
        if skip.waitForExistence(timeout: 8) { skip.tap() }
        _ = waitForHome()
    }

    private func waitForHome() -> Bool {
        let home = app.staticTexts["Top Signals Today"]
        if home.waitForExistence(timeout: 20) { return true }
        return app.staticTexts["Structured intelligence"].waitForExistence(timeout: 6) || app.buttons["Save signal"].waitForExistence(timeout: 6)
    }

    private func button(_ label: String, timeout: TimeInterval = 6) -> XCUIElement? {
        let pred = NSPredicate(format: "label CONTAINS[c] %@", label)
        let button = app.buttons.matching(pred).firstMatch
        if button.waitForExistence(timeout: timeout) { return button }
        let any = app.descendants(matching: .any).matching(pred).firstMatch
        if any.exists { return any }
        return nil
    }

    private func openSignal(containing text: String) -> Bool {
        let pred = NSPredicate(format: "label CONTAINS[c] %@", text)
        for _ in 0..<6 {
            let match = app.staticTexts.matching(pred).firstMatch
            if match.exists && match.isHittable {
                match.tap()
                return true
            }
            app.swipeUp()
        }
        return false
    }

    private func openFirstSignal() -> Bool {
        let card = app.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'Save signal'")).firstMatch
        if card.waitForExistence(timeout: 8) {
            // The title is a separate control. Tap the first heading-like text.
        }
        let title = app.staticTexts.matching(NSPredicate(format: "label.length > 24")).firstMatch
        if title.waitForExistence(timeout: 6) {
            title.tap()
            return true
        }
        return false
    }

    private func pressLock() {
        let device = XCUIDevice.shared
        let sel = NSSelectorFromString("pressLockButton")
        if device.responds(to: sel) {
            device.perform(sel)
        }
    }

    private func enrollFace() {
        runSimctl(["biometric", "booted", "enroll"])
    }

    private func matchFace() {
        runSimctl(["biometric", "booted", "match"])
    }

    private func runSimctl(_ args: [String]) {
        let task = Process()
        task.executableURL = URL(fileURLWithPath: "/usr/bin/xcrun")
        task.arguments = ["simctl"] + args
        try? task.run()
        task.waitUntilExit()
    }
}
