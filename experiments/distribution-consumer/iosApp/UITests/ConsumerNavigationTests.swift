import XCTest

final class ConsumerNavigationTests: XCTestCase {
    private var actionLog: [String] = []

    override func setUp() {
        super.setUp()
        continueAfterFailure = false
        actionLog = []
    }

    override func tearDown() {
        if !actionLog.isEmpty {
            let attachment = XCTAttachment(string: actionLog.joined(separator: "\n"))
            attachment.name = "\(name)-action-log-teardown"
            attachment.lifetime = .keepAlways
            add(attachment)
        }
        super.tearDown()
    }

    func testConsumerNavigationIntegration() {
        let app = XCUIApplication()
        app.launchArguments = ["--consumer-navigation"]
        app.launch()
        record("launch args: --consumer-navigation")

        XCTAssertTrue(app.staticTexts["Consumer native navigation"].waitForExistence(timeout: 30))
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )

        let tabBar = app.tabBars.firstMatch
        XCTAssertTrue(tabBar.waitForExistence(timeout: 10))
        let homeTab = tabBar.buttons["Home"]
        let galleryTab = tabBar.buttons["Gallery"]
        let settingsTab = tabBar.buttons["Settings"]
        XCTAssertTrue(homeTab.exists)
        XCTAssertTrue(galleryTab.exists)
        XCTAssertTrue(settingsTab.exists)
        XCTAssertTrue(homeTab.isSelected)
        XCTAssertFalse(galleryTab.isSelected)
        XCTAssertFalse(settingsTab.isSelected)

        let homeBar = app.navigationBars["Home"]
        XCTAssertTrue(homeBar.waitForExistence(timeout: 10))
        XCTAssertTrue(appButton("Open detail", in: app).isHittable)
        record("native UIKit tab bar and Home navigation bar present")

        let initial = inspectHost(app, "initial-home-light")
        expectField(initial, "gen", "1")
        expectField(initial, "style", "light")
        expectField(initial, "tab", "home")
        expectField(initial, "route", "home")
        expectField(initial, "depth", "0")
        expectField(initial, "stack", "home")
        expectField(initial, "tabs", "3")
        expectField(initial, "navStyle", "light")
        expectField(initial, "tabStyle", "light")
        expectField(initial, "navHidden", "false")
        expectField(initial, "tabHidden", "false")
        expectField(initial, "popGesture", "true")
        expectField(initial, "busy", "false")
        XCTAssertTrue(field("navBar", in: initial)?.contains("UINavigationBar") == true)
        XCTAssertTrue(field("tabBar", in: initial)?.contains("UITabBar") == true)
        XCTAssertEqual(intField("created", in: initial), 3)
        XCTAssertEqual(intField("alive", in: initial), 3)
        XCTAssertEqual(intField("released", in: initial), 0)
        XCTAssertEqual(intField("topChildren", in: initial), 1)
        XCTAssertEqual(intField("liveControllers", in: initial), 3)
        XCTAssertEqual(intField("liveContents", in: initial), 3)

        let safeArea = text(containing: "Safe area: host top=", in: app)
        XCTAssertTrue(safeArea.waitForExistence(timeout: 5))
        let safeNumbers = safeAreaValues(safeArea.label)
        XCTAssertNotNil(safeNumbers)
        if let safe = safeNumbers {
            XCTAssertGreaterThan(safe.hostTop, 0)
            XCTAssertGreaterThan(safe.hostBottom, 0)
            XCTAssertGreaterThan(safe.composeTop, 0)
            XCTAssertGreaterThan(safe.composeBottom, 0)
            XCTAssertLessThanOrEqual(
                abs(safe.hostBottom - safe.composeBottom),
                2,
                "host and Compose bottom insets differ"
            )
        }
        record("safe area: \(safeArea.label)")
        let heading = app.staticTexts["Consumer native navigation"]
        XCTAssertGreaterThanOrEqual(
            heading.frame.minY,
            homeBar.frame.maxY - 1,
            "content heading should start below the native navigation bar"
        )
        capture("01-consumer-home-light")
        attachTree("01-home-light", app: app)

        // A real Compose button callback.
        let composeTap = appButton("Compose tap", in: app)
        XCTAssertTrue(composeTap.isHittable)
        composeTap.tap()
        waitForContent("Content taps: 1", in: app)
        record("Compose tap callback 0 -> 1")

        // Host appearance override mirrors to Compose and native bars.
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=dark generation=1",
            in: app
        )
        settle(0.8)
        let darkHome = inspectHost(app, "home-dark")
        expectField(darkHome, "style", "dark")
        expectField(darkHome, "navStyle", "dark")
        expectField(darkHome, "tabStyle", "dark")
        XCTAssertTrue(homeTab.isSelected)
        capture("02-consumer-home-dark")

        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        settle(0.8)
        let lightHome = inspectHost(app, "home-light-round-trip")
        expectField(lightHome, "style", "light")

        // Push creates a new native route controller and Compose child.
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        settle(0.9)
        let detail = inspectHost(app, "home-detail-depth1")
        expectField(detail, "tab", "home")
        expectField(detail, "route", "detail")
        expectField(detail, "depth", "1")
        expectField(detail, "stack", "home/detail")
        XCTAssertEqual(intField("created", in: detail), 4)
        XCTAssertEqual(intField("pushOk", in: detail), 1)
        XCTAssertEqual(intField("topChildren", in: detail), 1)
        let detailTokens = tokens(detail)
        XCTAssertEqual(detailTokens.count, 2)
        capture("03-consumer-home-detail")
        attachTree("03-home-detail", app: app)

        // A second push of the same route creates an independent native entry.
        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=2 theme=light generation=1",
            in: app
        )
        safeWaitFor(app.navigationBars["Detail"])
        settle(0.9)
        let nested = inspectHost(app, "home-detail-depth2")
        expectField(nested, "depth", "2")
        expectField(nested, "stack", "home/detail/detail")
        XCTAssertEqual(intField("created", in: nested), 5)
        XCTAssertEqual(intField("pushOk", in: nested), 2)
        XCTAssertEqual(tokens(nested).count, 3)
        XCTAssertEqual(Array(tokens(nested).prefix(2)), detailTokens)

        // Native system back button pops UIKit's stack.
        let systemBackButton = app.navigationBars["Detail"].buttons.firstMatch
        XCTAssertTrue(systemBackButton.exists)
        systemBackButton.tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(1.0)
        appButton("Compose tap", in: app).tap()
        waitForContent("Content taps: 2", in: app)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.6)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.8)
        let afterSystemBack = inspectHost(app, "after-system-back")
        expectField(afterSystemBack, "depth", "1")
        expectField(afterSystemBack, "stack", "home/detail")
        XCTAssertEqual(intField("created", in: afterSystemBack), 5)
        XCTAssertEqual(intField("popReq", in: afterSystemBack), 0)
        XCTAssertEqual(intField("alive", in: afterSystemBack), 4)
        XCTAssertEqual(intField("released", in: afterSystemBack), 1)
        XCTAssertEqual(intField("topChildren", in: afterSystemBack), 1)
        record("system back: depth 2 -> 1; Compose callback after reappearance works")

        // Switching tabs retains each native stack and external Compose state.
        galleryTab.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        safeWaitFor(app.navigationBars["Detail"])
        settle(0.9)
        let galleryDetail = inspectHost(app, "gallery-detail")
        expectField(galleryDetail, "tab", "gallery")
        expectField(galleryDetail, "route", "detail")
        expectField(galleryDetail, "depth", "1")
        XCTAssertEqual(intField("created", in: galleryDetail), 6)
        XCTAssertEqual(tokens(galleryDetail).count, 2)

        homeTab.tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(1.0)
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        appButton("Compose tap", in: app).tap()
        waitForContent("Content taps: 3", in: app)
        record("Home detail stack and Compose state survived tab switch")
        capture("04-consumer-tab-stacks")

        // Repeated selection of the current tab is idempotent at host level.
        let beforeReselect = inspectHost(app, "before-repeated-tab")
        let selectAskedBefore = intField("selectAsked", in: beforeReselect) ?? 0
        let tabSelectedBefore = intField("tabSelected", in: beforeReselect) ?? 0
        let createdBefore = intField("created", in: beforeReselect) ?? 0
        homeTab.tap()
        settle(0.8)
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        let afterReselect = inspectHost(app, "after-repeated-tab")
        XCTAssertEqual(intField("selectAsked", in: afterReselect), selectAskedBefore + 1)
        XCTAssertEqual(intField("tabSelected", in: afterReselect), tabSelectedBefore)
        XCTAssertEqual(intField("created", in: afterReselect), createdBefore)
        expectField(afterReselect, "depth", "1")
        expectField(afterReselect, "stack", "home/detail")
        record("repeated current-tab tap kept home/detail depth 1")

        // CMP asks the host to pop the selected tab.
        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Home"].waitForExistence(timeout: 8))
        settle(1.0)
        let homeRoot = inspectHost(app, "home-root-after-host-pop")
        expectField(homeRoot, "depth", "0")
        expectField(homeRoot, "stack", "home")
        XCTAssertEqual(intField("popOk", in: homeRoot), 1)
        XCTAssertEqual(intField("alive", in: homeRoot), 4)

        // Gallery's retained detail route is still on its own native stack.
        galleryTab.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(1.0)
        appButton("Compose tap", in: app).tap()
        waitForContent("Content taps: 1", in: app)
        let galleryRetained = inspectHost(app, "gallery-retained-detail")
        expectField(galleryRetained, "stack", "gallery/detail")
        expectField(galleryRetained, "depth", "1")
        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
        settle(1.0)
        let galleryRoot = inspectHost(app, "gallery-root")
        expectField(galleryRoot, "depth", "0")
        XCTAssertEqual(intField("alive", in: galleryRoot), 3)

        // Repeated enter/exit cycles release the route and content references.
        let cycleStart = galleryRoot
        let startCreated = intField("created", in: cycleStart) ?? 0
        for cycle in 1...2 {
            appButton("Open detail", in: app).tap()
            waitForContent(
                "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
                in: app
            )
            safeWaitFor(app.navigationBars["Detail"])
            settle(0.9)
            appButton("Pop via host", in: app).tap()
            waitForContent(
                "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
                in: app
            )
            XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
            settle(1.0)
            record("completed enter/exit cycle \(cycle)")
        }
        let afterCycles = inspectHost(app, "after-two-enter-exit-cycles")
        let createdAfterCycles = intField("created", in: afterCycles) ?? -1
        let releasedAfterCycles = intField("released", in: afterCycles) ?? -1
        let aliveAfterCycles = intField("alive", in: afterCycles) ?? -1
        XCTAssertEqual(intField("created", in: afterCycles), startCreated + 2)
        XCTAssertEqual(intField("alive", in: afterCycles), 3)
        XCTAssertEqual(releasedAfterCycles, createdAfterCycles - 3)
        XCTAssertEqual(intField("topChildren", in: afterCycles), 1)
        XCTAssertEqual(intField("liveControllers", in: afterCycles), 3)
        XCTAssertEqual(intField("liveContents", in: afterCycles), 3)
        record("two enter/exit cycles: created=\(createdAfterCycles) released=\(releasedAfterCycles) alive=\(aliveAfterCycles)")

        // Rebuild the native tree from the host's own snapshot and restored theme.
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.9)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.9)
        let beforeRebuild = inspectHost(app, "before-rebuild")
        expectField(beforeRebuild, "style", "dark")
        let rebuildCreated = intField("created", in: beforeRebuild) ?? 0
        appButton("Rebuild host", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=dark generation=2",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        settle(1.0)
        appButton("Compose tap", in: app).tap()
        waitForContent("Content taps: 1", in: app)
        let rebuilt = inspectHost(app, "after-rebuild")
        expectField(rebuilt, "gen", "2")
        expectField(rebuilt, "style", "dark")
        expectField(rebuilt, "navStyle", "dark")
        expectField(rebuilt, "tabStyle", "dark")
        expectField(rebuilt, "tab", "gallery")
        expectField(rebuilt, "route", "detail")
        expectField(rebuilt, "depth", "1")
        expectField(rebuilt, "stack", "gallery/detail")
        XCTAssertEqual(intField("rebuilds", in: rebuilt), 1)
        XCTAssertEqual(intField("created", in: rebuilt), rebuildCreated + 4)
        XCTAssertEqual(intField("alive", in: rebuilt), 4)
        XCTAssertEqual(intField("released", in: rebuilt), (intField("created", in: rebuilt) ?? 0) - 4)
        XCTAssertEqual(intField("topChildren", in: rebuilt), 1)
        XCTAssertTrue(galleryTab.isSelected)
        XCTAssertFalse(homeTab.isSelected)
        capture("05-consumer-rebuilt-gallery-detail-dark")
        attachTree("05-rebuilt", app: app)

        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=dark generation=2",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
        settle(1.0)
        let finalState = inspectHost(app, "after-rebuilt-pop")
        expectField(finalState, "depth", "0")
        expectField(finalState, "stack", "gallery")
        XCTAssertEqual(intField("alive", in: finalState), 3)
        XCTAssertEqual(intField("released", in: finalState), (intField("created", in: finalState) ?? 0) - 3)
        attachAutomationLog("06-final")
    }

    func testConsumerNavigationRestoresStateAcrossRelaunch() {
        let app = XCUIApplication()
        app.launchArguments = ["--consumer-navigation", "--consumer-navigation-persist"]
        app.launch()
        record("launch args: --consumer-navigation --consumer-navigation-persist")

        XCTAssertTrue(app.staticTexts["Consumer native navigation"].waitForExistence(timeout: 30))
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        let tabBar = app.tabBars.firstMatch
        XCTAssertTrue(tabBar.waitForExistence(timeout: 10))
        tabBar.buttons["Gallery"].tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        settle(0.8)
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.9)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.9)
        let beforeTerminate = inspectHost(app, "before-terminate")
        expectField(beforeTerminate, "tab", "gallery")
        expectField(beforeTerminate, "route", "detail")
        expectField(beforeTerminate, "depth", "1")
        expectField(beforeTerminate, "stack", "gallery/detail")
        expectField(beforeTerminate, "style", "dark")
        capture("07-consumer-before-relaunch")
        record("terminate from gallery/detail dark")
        app.terminate()

        app.launchArguments = [
            "--consumer-navigation",
            "--consumer-navigation-persist",
            "--consumer-navigation-restore",
        ]
        app.launch()
        record("relaunch with --consumer-navigation-restore")
        XCTAssertTrue(app.staticTexts["Consumer native navigation"].waitForExistence(timeout: 30))
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=dark generation=1",
            in: app,
            timeout: 20
        )
        let restoredTabBar = app.tabBars.firstMatch
        XCTAssertTrue(restoredTabBar.waitForExistence(timeout: 10))
        XCTAssertTrue(restoredTabBar.buttons["Gallery"].isSelected)
        XCTAssertFalse(restoredTabBar.buttons["Home"].isSelected)
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 10))
        settle(1.0)
        let restored = inspectHost(app, "after-relaunch")
        expectField(restored, "gen", "1")
        expectField(restored, "style", "dark")
        expectField(restored, "navStyle", "dark")
        expectField(restored, "tabStyle", "dark")
        expectField(restored, "tab", "gallery")
        expectField(restored, "route", "detail")
        expectField(restored, "depth", "1")
        expectField(restored, "stack", "gallery/detail")
        XCTAssertEqual(intField("created", in: restored), 4)
        XCTAssertEqual(intField("alive", in: restored), 4)
        XCTAssertEqual(intField("released", in: restored), 0)
        XCTAssertEqual(intField("rebuilds", in: restored), 0)
        capture("08-consumer-restored-after-relaunch")
        attachTree("08-restored", app: app)

        appButton("Compose tap", in: app).tap()
        waitForContent("Content taps: 1", in: app)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.8)
        let restoredLight = inspectHost(app, "after-restored-interactions")
        expectField(restoredLight, "style", "light")
        expectField(restoredLight, "navStyle", "light")
        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
        settle(1.0)
        let restoredPop = inspectHost(app, "after-restored-pop")
        expectField(restoredPop, "depth", "0")
        expectField(restoredPop, "stack", "gallery")
        XCTAssertEqual(intField("alive", in: restoredPop), 3)
        XCTAssertEqual(intField("released", in: restoredPop), 1)
        attachAutomationLog("09-restored-pop")
    }

    // MARK: - Helpers

    private func waitForContent(
        _ fragment: String,
        in app: XCUIApplication,
        timeout: TimeInterval = 8,
        file: StaticString = #filePath,
        line: UInt = #line
    ) {
        XCTAssertTrue(
            text(containing: fragment, in: app).waitForExistence(timeout: timeout),
            "Missing content fragment: \(fragment)",
            file: file,
            line: line
        )
    }

    private func safeWaitFor(
        _ element: XCUIElement,
        timeout: TimeInterval = 8,
        file: StaticString = #filePath,
        line: UInt = #line
    ) {
        XCTAssertTrue(element.waitForExistence(timeout: timeout), file: file, line: line)
    }

    @discardableResult
    private func inspectHost(_ app: XCUIApplication, _ name: String) -> String {
        let previous = nativeLabel(app)
        var current = ""
        var attempt = 0
        while attempt < 3 && (current == previous || !current.hasPrefix("Native: gen=")) {
            attempt += 1
            let inspect = appButton("Inspect native host", in: app)
            XCTAssertTrue(inspect.waitForExistence(timeout: 5), "Missing Inspect native host button")
            inspect.tap()
            let deadline = Date().addingTimeInterval(2.5)
            repeat {
                RunLoop.current.run(until: Date().addingTimeInterval(0.2))
                current = nativeLabel(app)
            } while Date() < deadline && (current == previous || !current.hasPrefix("Native: gen="))
            if current != previous && current.hasPrefix("Native: gen=") {
                break
            }
            record("inspect[\(name)] attempt \(attempt) did not refresh; retrying")
            settle(0.5)
        }
        XCTAssertTrue(current.hasPrefix("Native: gen="), "Missing native host inspection summary")
        XCTAssertNotEqual(current, previous, "Native host inspection did not refresh")
        let summary = String(current.dropFirst("Native: ".count))
        record("inspect[\(name)]: \(summary)")
        return summary
    }

    private func nativeLabel(_ app: XCUIApplication) -> String {
        let match = app.staticTexts.matching(
            NSPredicate(format: "label BEGINSWITH %@", "Native: gen=")
        ).firstMatch
        return match.exists ? match.label : ""
    }

    private func appButton(_ label: String, in app: XCUIApplication) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", label)).firstMatch
    }

    private func text(containing fragment: String, in app: XCUIApplication) -> XCUIElement {
        app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", fragment)).firstMatch
    }

    private func field(_ key: String, in summary: String) -> String? {
        for rawToken in summary.split(whereSeparator: { $0 == " " || $0 == "\n" || $0 == "\t" }) {
            let token = String(rawToken)
            if token.hasPrefix(key + "=") {
                return String(token.dropFirst(key.count + 1))
            }
        }
        return nil
    }

    private func intField(_ key: String, in summary: String) -> Int? {
        field(key, in: summary).flatMap { Int($0) }
    }

    private func tokens(_ summary: String) -> [String] {
        (field("stackTokens", in: summary) ?? "").split(separator: "/").map(String.init)
    }

    private func expectField(
        _ summary: String,
        _ key: String,
        _ expected: String,
        file: StaticString = #filePath,
        line: UInt = #line
    ) {
        XCTAssertEqual(
            field(key, in: summary),
            expected,
            "Expected \(key)=\(expected) in: \(summary)",
            file: file,
            line: line
        )
    }

    private struct SafeAreaValues {
        let hostTop: Int
        let hostBottom: Int
        let composeTop: Int
        let composeBottom: Int
    }

    private func safeAreaValues(_ label: String) -> SafeAreaValues? {
        let numbers = label
            .components(separatedBy: CharacterSet.decimalDigits.inverted)
            .compactMap { Int($0) }
        guard numbers.count == 4 else { return nil }
        return SafeAreaValues(
            hostTop: numbers[0],
            hostBottom: numbers[1],
            composeTop: numbers[2],
            composeBottom: numbers[3]
        )
    }

    private func settle(_ seconds: TimeInterval = 0.8) {
        RunLoop.current.run(until: Date().addingTimeInterval(seconds))
    }

    private func record(_ line: String) {
        actionLog.append(line)
    }

    private func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func attachTree(_ name: String, app: XCUIApplication) {
        let attachment = XCTAttachment(string: app.debugDescription)
        attachment.name = "\(name)-native-ui-tree"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func attachAutomationLog(_ name: String) {
        let attachment = XCTAttachment(string: actionLog.joined(separator: "\n"))
        attachment.name = "\(name)-action-log"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
