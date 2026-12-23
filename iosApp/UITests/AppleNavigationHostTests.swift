import XCTest

final class AppleNavigationHostTests: XCTestCase {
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

    // MARK: - Tests

    func testAppleNavigationHost() {
        let app = XCUIApplication()
        app.launchArguments = ["--native-navigation-probe"]
        app.launch()
        record("launch args: --native-navigation-probe")

        XCTAssertTrue(app.staticTexts["Apple native navigation"].waitForExistence(timeout: 30))
        XCTAssertTrue(text(
            containing: "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        ).waitForExistence(timeout: 15))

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
        let openDetail = appButton("Open detail", in: app)
        XCTAssertTrue(openDetail.waitForExistence(timeout: 5))
        XCTAssertTrue(openDetail.isHittable)
        record("native tab bar Home/Gallery/Settings present; Home selected; navigationBars[Home] present")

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
        let initialTokens = field("stackTokens", in: initial) ?? ""

        let safeArea = text(containing: "Safe area: host top=", in: app)
        XCTAssertTrue(safeArea.waitForExistence(timeout: 5))
        let safeNumbers = safeAreaValues(safeArea.label)
        XCTAssertNotNil(safeNumbers)
        if let safe = safeNumbers {
            XCTAssertGreaterThan(safe.hostTop, 0)
            XCTAssertGreaterThan(safe.hostBottom, 0)
            XCTAssertGreaterThan(safe.composeTop, 0)
            XCTAssertGreaterThan(safe.composeBottom, 0)
            XCTAssertLessThanOrEqual(abs(safe.hostBottom - safe.composeBottom), 2, "host and Compose bottom insets differ")
        }
        record("safe area: \(safeArea.label)")
        let heading = app.staticTexts["Apple native navigation"]
        XCTAssertGreaterThanOrEqual(heading.frame.minY, homeBar.frame.maxY - 1, "content is under the native navigation bar")
        record("layout: heading.minY=\(heading.frame.minY) navigationBar.maxY=\(homeBar.frame.maxY) tabBar.minY=\(tabBar.frame.minY)")

        capture("01-native-nav-home-light")
        attachTree("01-home-light", app: app)
        attachAutomationLog("01-initial")

        // Theme override follows the host trait and is mirrored back into CMP.
        let toggleTheme = appButton("Toggle theme", in: app)
        XCTAssertTrue(toggleTheme.isHittable)
        toggleTheme.tap()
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
        capture("02-native-nav-home-dark")

        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        settle(0.8)
        let lightHome = inspectHost(app, "home-light-round-trip")
        expectField(lightHome, "style", "light")
        expectField(lightHome, "navStyle", "light")
        expectField(lightHome, "tabStyle", "light")

        // Push: the host creates a new native route controller and Compose content.
        let beforePush = lightHome
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        XCTAssertTrue(text(
            containing: "Raw taps: push=0 nested=0 pop=0 theme=0 rebuild=0 inspect=0",
            in: app
        ).waitForExistence(timeout: 5))
        settle(0.9)

        let detail = inspectHost(app, "home-detail-depth1")
        expectField(detail, "tab", "home")
        expectField(detail, "route", "detail")
        expectField(detail, "depth", "1")
        expectField(detail, "stack", "home/detail")
        XCTAssertEqual(intField("created", in: detail), (intField("created", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("pushReq", in: detail), (intField("pushReq", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("pushOk", in: detail), (intField("pushOk", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("navWillShow", in: detail), (intField("navWillShow", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("navDidShow", in: detail), (intField("navDidShow", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("willAppear", in: detail), (intField("willAppear", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("didAppear", in: detail), (intField("didAppear", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("willDisappear", in: detail), (intField("willDisappear", in: beforePush) ?? 0) + 1)
        XCTAssertEqual(intField("didDisappear", in: detail), (intField("didDisappear", in: beforePush) ?? 0) + 1)
        let detailTokens = (field("stackTokens", in: detail) ?? "").split(separator: "/").map(String.init)
        XCTAssertEqual(detailTokens.count, 2)
        XCTAssertEqual(detailTokens.first, initialTokens)

        let detailBar = app.navigationBars["Detail"]
        let nativeBackButton = detailBar.buttons.firstMatch
        XCTAssertTrue(nativeBackButton.exists)
        XCTAssertTrue(nativeBackButton.isHittable)
        XCTAssertFalse(nativeBackButton.label.isEmpty)
        record("detail system back button label=\(nativeBackButton.label)")
        capture("03-native-nav-home-detail")
        attachTree("03-home-detail", app: app)

        // Second push of the same route creates an independent stack entry.
        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=2 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        settle(0.9)
        let nested = inspectHost(app, "home-detail-depth2")
        expectField(nested, "route", "detail")
        expectField(nested, "depth", "2")
        expectField(nested, "stack", "home/detail/detail")
        XCTAssertEqual(intField("created", in: nested), (intField("created", in: detail) ?? 0) + 1)
        XCTAssertEqual(intField("pushOk", in: nested), (intField("pushOk", in: detail) ?? 0) + 1)
        XCTAssertEqual(intField("navWillShow", in: nested), (intField("navWillShow", in: detail) ?? 0) + 1)
        XCTAssertEqual(intField("navDidShow", in: nested), (intField("navDidShow", in: detail) ?? 0) + 1)
        let nestedTokens = (field("stackTokens", in: nested) ?? "").split(separator: "/").map(String.init)
        XCTAssertEqual(nestedTokens.count, 3)
        XCTAssertEqual(Array(nestedTokens.prefix(2)), detailTokens)
        capture("04-native-nav-home-detail-depth2")
        attachTree("04-home-detail-depth2", app: app)

        // Native back button (no host pop() call) pops the top stack entry.
        let nestedBar = app.navigationBars["Detail"]
        XCTAssertTrue(nestedBar.waitForExistence(timeout: 5))
        let systemBackButton = nestedBar.buttons.firstMatch
        XCTAssertTrue(systemBackButton.exists)
        systemBackButton.tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(1.0)
        // The re-entered Compose content must accept touches after the native pop.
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
        record("post-pop Compose interaction: Toggle theme dark then light")
        let afterSystemBack = inspectHost(app, "after-system-back-button")
        expectField(afterSystemBack, "depth", "1")
        expectField(afterSystemBack, "stack", "home/detail")
        XCTAssertEqual(intField("created", in: afterSystemBack), intField("created", in: nested))
        XCTAssertEqual(intField("pushOk", in: afterSystemBack), intField("pushOk", in: nested))
        XCTAssertEqual(intField("popReq", in: afterSystemBack), intField("popReq", in: nested))
        XCTAssertEqual(intField("navWillShow", in: afterSystemBack), (intField("navWillShow", in: nested) ?? 0) + 1)
        XCTAssertEqual(intField("navDidShow", in: afterSystemBack), (intField("navDidShow", in: nested) ?? 0) + 1)
        XCTAssertEqual(intField("alive", in: afterSystemBack), 4)
        XCTAssertEqual(
            intField("released", in: afterSystemBack),
            (intField("created", in: afterSystemBack) ?? 0) - 4
        )
        record("system back button: depth 2 -> 1, released=" + String(intField("released", in: afterSystemBack) ?? -1))

        // System interactive pop gesture, driven from the left screen edge.
        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=2 theme=light generation=1",
            in: app
        )
        settle(0.9)
        let beforeGesture = inspectHost(app, "before-edge-swipe")
        let beforeGestureBackLabel = nativeDetailBackButtonLabel(app) ?? "missing"
        record("edge swipe before: native back button label=\(beforeGestureBackLabel)")
        XCTAssertEqual(beforeGestureBackLabel, "Detail", "A depth-2 Detail stack should have the previous Detail as its native back title")
        let gestureSpecs: [(dx: CGFloat, hold: TimeInterval, endDX: CGFloat)] = [
            (0.01, 0.05, 0.9),
            (0.0, 0.15, 0.9),
            (0.0, 0.05, 0.8),
            (0.004, 0.2, 0.9),
        ]
        var gestureAttempts = 0
        var gesturePopped = false
        gestureLoop: for (index, spec) in gestureSpecs.enumerated() {
            let attempt = index + 1
            gestureAttempts = attempt
            record("edge swipe attempt \(attempt): dx \(spec.dx) -> \(spec.endDX) at dy 0.5 hold \(spec.hold)")
            let gestureStart = app.coordinate(withNormalizedOffset: CGVector(dx: spec.dx, dy: 0.5))
            let gestureEnd = app.coordinate(withNormalizedOffset: CGVector(dx: spec.endDX, dy: 0.5))
            gestureStart.press(forDuration: spec.hold, thenDragTo: gestureEnd)
            // The native navigation bar's back-button title is derived from
            // the previous controller in UINavigationController's stack
            // ("Detail" at depth 2, "Home" at depth 1). Decide whether the
            // gesture popped from this native state, not from Compose, which
            // is intentionally detached while its scene remounts.
            switch waitForNativeSwipeOutcome(app, timeout: 4) {
            case .popped:
                gesturePopped = true
                break gestureLoop
            case .didNotPop:
                settle(0.5)
                let confirmedLabel = nativeDetailBackButtonLabel(app) ?? "missing"
                if confirmedLabel == "Home" {
                    gesturePopped = true
                    break gestureLoop
                }
                if confirmedLabel != "Detail" {
                    record("edge swipe attempt \(attempt) could not confirm a stable native state (back button label=\(confirmedLabel)); refusing another gesture")
                    XCTFail("Native navigation state after edge swipe was indeterminate (back button label=\(confirmedLabel)); not retrying")
                    break gestureLoop
                }
                record("edge swipe attempt \(attempt) confirmed not popped (native back button label=Detail stable); retrying")
            case .indeterminate(let observed):
                record("edge swipe attempt \(attempt) has indeterminate native back button label=\(observed); refusing another gesture")
                XCTFail("Native navigation state after edge swipe was indeterminate (back button label=\(observed)); not retrying")
                break gestureLoop
            }
        }
        record("edge swipe attempts=\(gestureAttempts) nativePopConfirmed=\(gesturePopped)")
        XCTAssertTrue(gesturePopped, "System edge gesture did not pop the native navigation stack")
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 6))
        // The stack has already returned to depth 1. Do not send another
        // gesture while waiting for Compose to remount its detached scene.
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(1.0)
        let afterGesture = inspectHost(app, "after-edge-swipe")
        expectField(afterGesture, "depth", "1")
        expectField(afterGesture, "stack", "home/detail")
        XCTAssertEqual(intField("created", in: afterGesture), intField("created", in: beforeGesture))
        XCTAssertEqual(intField("pushOk", in: afterGesture), intField("pushOk", in: beforeGesture))
        XCTAssertEqual(intField("popReq", in: afterGesture), intField("popReq", in: beforeGesture))
        XCTAssertEqual(intField("navWillShow", in: afterGesture), (intField("navWillShow", in: beforeGesture) ?? 0) + 1)
        XCTAssertEqual(intField("navDidShow", in: afterGesture), (intField("navDidShow", in: beforeGesture) ?? 0) + 1)
        XCTAssertEqual(intField("alive", in: afterGesture), 4)
        XCTAssertEqual(
            intField("released", in: afterGesture),
            (intField("created", in: afterGesture) ?? 0) - 4
        )
        capture("05-native-nav-after-edge-swipe")

        // CMP asks the host to pop; the host calls UINavigationController itself.
        let beforeHostPop = afterGesture
        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Home"].waitForExistence(timeout: 6))
        XCTAssertFalse(app.navigationBars["Home"].buttons.firstMatch.exists)
        settle(1.0)
        let afterHostPop = inspectHost(app, "after-host-pop")
        expectField(afterHostPop, "depth", "0")
        expectField(afterHostPop, "stack", "home")
        XCTAssertEqual(intField("popReq", in: afterHostPop), (intField("popReq", in: beforeHostPop) ?? 0) + 1)
        XCTAssertEqual(intField("popOk", in: afterHostPop), (intField("popOk", in: beforeHostPop) ?? 0) + 1)
        XCTAssertEqual(intField("alive", in: afterHostPop), 3)
        XCTAssertEqual(
            intField("released", in: afterHostPop),
            (intField("created", in: afterHostPop) ?? 0) - 3
        )

        // Repeated push/pop cycles keep releasing Compose route controllers.
        let cycleBase = afterHostPop
        for cycle in 1...2 {
            appButton("Open detail", in: app).tap()
            waitForContent(
                "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
                in: app
            )
            settle(0.8)
            appButton("Pop via host", in: app).tap()
            waitForContent(
                "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
                in: app
            )
            settle(0.9)
            record("push/pop cycle \(cycle) complete")
        }
        let afterCycles = inspectHost(app, "after-two-push-pop-cycles")
        XCTAssertEqual(intField("created", in: afterCycles), (intField("created", in: cycleBase) ?? 0) + 2)
        XCTAssertEqual(intField("released", in: afterCycles), (intField("released", in: cycleBase) ?? 0) + 2)
        XCTAssertEqual(intField("alive", in: afterCycles), 3)

        // Native tab selection and per-tab stack isolation.
        let beforeTabSelect = afterCycles
        galleryTab.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 6))
        XCTAssertTrue(galleryTab.isSelected)
        XCTAssertFalse(homeTab.isSelected)
        settle(0.9)
        let galleryRoot = inspectHost(app, "gallery-root")
        expectField(galleryRoot, "tab", "gallery")
        expectField(galleryRoot, "route", "gallery")
        expectField(galleryRoot, "depth", "0")
        expectField(galleryRoot, "stack", "gallery")
        XCTAssertEqual(intField("created", in: galleryRoot), intField("created", in: beforeTabSelect))
        XCTAssertEqual(intField("tabSelected", in: galleryRoot), (intField("tabSelected", in: beforeTabSelect) ?? 0) + 1)
        XCTAssertEqual(intField("selectAsked", in: galleryRoot), (intField("selectAsked", in: beforeTabSelect) ?? 0) + 1)
        XCTAssertGreaterThan(intField("didAppear", in: galleryRoot) ?? 0, intField("didAppear", in: beforeTabSelect) ?? 0)
        XCTAssertGreaterThan(intField("didDisappear", in: galleryRoot) ?? 0, intField("didDisappear", in: beforeTabSelect) ?? 0)
        let galleryRootTokens = field("stackTokens", in: galleryRoot) ?? ""

        // Re-selecting the selected tab is idempotent.
        galleryTab.tap()
        settle(0.5)
        let galleryReselect = inspectHost(app, "gallery-root-reselect")
        expectField(galleryReselect, "stackTokens", galleryRootTokens)
        expectField(galleryReselect, "tab", "gallery")
        XCTAssertEqual(intField("created", in: galleryReselect), intField("created", in: galleryRoot))

        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 6))
        settle(0.9)
        let galleryDetail = inspectHost(app, "gallery-detail")
        expectField(galleryDetail, "route", "detail")
        expectField(galleryDetail, "depth", "1")
        expectField(galleryDetail, "stack", "gallery/detail")
        let galleryDetailTokens = field("stackTokens", in: galleryDetail) ?? ""
        XCTAssertEqual(intField("created", in: galleryDetail), (intField("created", in: galleryRoot) ?? 0) + 1)

        // Re-selecting the current tab while pushed must not alter its stack.
        galleryTab.tap()
        settle(0.5)
        let galleryDetailReselect = inspectHost(app, "gallery-detail-reselect")
        expectField(galleryDetailReselect, "route", "detail")
        expectField(galleryDetailReselect, "depth", "1")
        expectField(galleryDetailReselect, "stack", "gallery/detail")
        expectField(galleryDetailReselect, "stackTokens", galleryDetailTokens)
        XCTAssertEqual(intField("created", in: galleryDetailReselect), intField("created", in: galleryDetail))

        // Switching away keeps Gallery's pushed route parked in its native stack.
        homeTab.tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Home"].waitForExistence(timeout: 6))
        XCTAssertTrue(homeTab.isSelected)
        XCTAssertFalse(galleryTab.isSelected)
        settle(0.9)
        let homeAfterSwitch = inspectHost(app, "home-after-tab-switch")
        expectField(homeAfterSwitch, "stack", "home")
        expectField(homeAfterSwitch, "depth", "0")
        XCTAssertEqual(intField("created", in: homeAfterSwitch), intField("created", in: galleryDetailReselect))
        XCTAssertEqual(intField("alive", in: homeAfterSwitch), 4)
        XCTAssertEqual(intField("tabSelected", in: homeAfterSwitch), (intField("tabSelected", in: galleryDetailReselect) ?? 0) + 1)

        galleryTab.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=detail depth=1 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 6))
        XCTAssertTrue(galleryTab.isSelected)
        settle(0.9)
        let galleryRetained = inspectHost(app, "gallery-stack-retained-after-switch")
        expectField(galleryRetained, "depth", "1")
        expectField(galleryRetained, "stack", "gallery/detail")
        expectField(galleryRetained, "stackTokens", galleryDetailTokens)
        XCTAssertEqual(intField("created", in: galleryRetained), intField("created", in: homeAfterSwitch))
        capture("06-native-nav-gallery-detail")
        attachTree("06-gallery-detail-light", app: app)

        let galleryBackButton = app.navigationBars["Detail"].buttons.firstMatch
        XCTAssertTrue(galleryBackButton.waitForExistence(timeout: 5))
        galleryBackButton.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        settle(1.0)
        let galleryAfterBack = inspectHost(app, "gallery-after-navigation-back")
        expectField(galleryAfterBack, "depth", "0")
        expectField(galleryAfterBack, "stack", "gallery")
        XCTAssertEqual(intField("alive", in: galleryAfterBack), 3)
        XCTAssertEqual(
            intField("released", in: galleryAfterBack),
            (intField("created", in: galleryAfterBack) ?? 0) - 3
        )

        homeTab.tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Home"].waitForExistence(timeout: 6))
        settle(0.9)

        // In-process rebuild restores native selection, stack and dark style from
        // the host snapshot; old route controllers and Compose content release.
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.8)
        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.9)
        let beforeRebuild = inspectHost(app, "before-rebuild")
        expectField(beforeRebuild, "gen", "1")
        expectField(beforeRebuild, "style", "dark")
        expectField(beforeRebuild, "navStyle", "dark")
        expectField(beforeRebuild, "tabStyle", "dark")
        expectField(beforeRebuild, "tab", "home")
        expectField(beforeRebuild, "route", "detail")
        expectField(beforeRebuild, "depth", "1")
        expectField(beforeRebuild, "stack", "home/detail")
        let oldCreated = intField("created", in: beforeRebuild) ?? -1
        let oldStackTokens = field("stackTokens", in: beforeRebuild) ?? ""
        record("before rebuild: created=\(oldCreated) stackTokens=\(oldStackTokens)")

        appButton("Rebuild host", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=dark generation=2",
            in: app,
            timeout: 10
        )
        XCTAssertTrue(app.navigationBars["Detail"].waitForExistence(timeout: 8))
        XCTAssertTrue(homeTab.isSelected)
        settle(1.2)
        let afterRebuild = inspectHost(app, "after-rebuild")
        expectField(afterRebuild, "gen", "2")
        expectField(afterRebuild, "style", "dark")
        expectField(afterRebuild, "navStyle", "dark")
        expectField(afterRebuild, "tabStyle", "dark")
        expectField(afterRebuild, "tab", "home")
        expectField(afterRebuild, "route", "detail")
        expectField(afterRebuild, "depth", "1")
        expectField(afterRebuild, "stack", "home/detail")
        XCTAssertNotEqual(field("stackTokens", in: afterRebuild), oldStackTokens)
        XCTAssertEqual(intField("created", in: afterRebuild), oldCreated + 4)
        XCTAssertEqual(intField("alive", in: afterRebuild), 4)
        XCTAssertEqual(intField("released", in: afterRebuild), oldCreated)
        XCTAssertEqual(intField("rebuilds", in: afterRebuild), 1)
        capture("07-native-nav-rebuilt-dark")
        attachTree("07-rebuilt-dark", app: app)
        attachAutomationLog("07-rebuild")

        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=dark generation=2",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Home"].waitForExistence(timeout: 8))
        settle(1.0)
        let afterRebuildPop = inspectHost(app, "after-rebuild-pop")
        expectField(afterRebuildPop, "depth", "0")
        expectField(afterRebuildPop, "stack", "home")
        XCTAssertEqual(intField("alive", in: afterRebuildPop), 3)

        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=home depth=0 theme=light generation=2",
            in: app
        )
        settle(0.9)
        let finalSummary = inspectHost(app, "final")
        expectField(finalSummary, "style", "light")
        expectField(finalSummary, "navStyle", "light")
        expectField(finalSummary, "tabStyle", "light")
        XCTAssertEqual(intField("alive", in: finalSummary), 3)
        XCTAssertEqual(
            intField("released", in: finalSummary),
            (intField("created", in: finalSummary) ?? 0) - 3
        )
        capture("08-native-nav-final-light")
        attachTree("08-final-light", app: app)
        attachAutomationLog("08-final")
    }

    /// P2-1 regression: leave the Home tab while a retained detail route is
    /// detached for its Compose remount, cross the old deadline, then return.
    /// The same route token must recover, accept a Compose button callback and
    /// expose exactly one mounted Compose child.
    func testAppleNavigationFastTabSwitchDuringPendingRemountRecovers() {
        let app = XCUIApplication()
        app.launchArguments = [
            "--native-navigation-probe",
            "--native-navigation-reattach-delay-ms=4000",
        ]
        app.launch()
        record("launch args: --native-navigation-probe --native-navigation-reattach-delay-ms=4000")
        XCTAssertTrue(app.staticTexts["Apple native navigation"].waitForExistence(timeout: 30))

        let homeTab = app.tabBars.buttons["Home"]
        let galleryTab = app.tabBars.buttons["Gallery"]
        XCTAssertTrue(homeTab.waitForExistence(timeout: 10))
        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.9)
        let beforePending = inspectHost(app, "pending-tab-before-nested")
        let originalTokens = field("stackTokens", in: beforePending) ?? ""
        let originalCreated = intField("created", in: beforePending) ?? -1
        let expectedCreated = originalCreated + 1
        XCTAssertEqual(field("topChildren", in: beforePending), "1")

        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=2 theme=light generation=1",
            in: app
        )
        settle(0.9)
        let detailBar = app.navigationBars["Detail"]
        XCTAssertTrue(detailBar.buttons.firstMatch.waitForExistence(timeout: 5))
        detailBar.buttons.firstMatch.tap()
        XCTAssertTrue(
            waitForNativeDetailBackButtonLabel(app, expected: "Home", timeout: 8),
            "Native navigation did not pop from depth 2 to depth 1"
        )

        let pendingText = text(
            containing: "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(
            waitForDisappearance(pendingText, timeout: 2),
            "Retained detail route should be detached while its Compose scene remounts"
        )
        XCTAssertTrue(detailBar.exists, "Native detail bar should remain while Compose is detached")

        galleryTab.tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=light generation=1",
            in: app
        )
        record("left the Home tab while the detail Compose remount was pending; crossing the old deadline")
        settle(4.5)
        XCTAssertTrue(galleryTab.isSelected)

        homeTab.tap()
        XCTAssertTrue(
            waitForNativeDetailBackButtonLabel(app, expected: "Home", timeout: 8),
            "Returning to Home should restore the retained depth-1 detail route"
        )
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app,
            timeout: 15
        )
        settle(0.6)
        let afterReturn = inspectHost(app, "after-fast-tab-return")
        expectField(afterReturn, "tab", "home")
        expectField(afterReturn, "route", "detail")
        expectField(afterReturn, "depth", "1")
        expectField(afterReturn, "stackTokens", originalTokens)
        XCTAssertEqual(intField("created", in: afterReturn), expectedCreated)
        XCTAssertEqual(intField("alive", in: afterReturn), 4)
        XCTAssertEqual(intField("topChildren", in: afterReturn), 1)
        XCTAssertGreaterThanOrEqual(intField("remountsCancelled", in: afterReturn) ?? 0, 1)
        XCTAssertGreaterThanOrEqual(intField("remountsInstalled", in: afterReturn) ?? 0, 1)

        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.6)
        let afterTheme = inspectHost(app, "after-fast-tab-return-theme")
        expectField(afterTheme, "style", "dark")
        expectField(afterTheme, "navStyle", "dark")
        XCTAssertEqual(intField("topChildren", in: afterTheme), 1)
        XCTAssertEqual(intField("created", in: afterTheme), expectedCreated)
        attachAutomationLog("11-fast-tab-remount")
    }

    /// P2-1 regression: two native back taps during the first pop's pending
    /// remount must cancel the hidden route's pending work, then remount only
    /// the new top route (depth 2 -> depth 1) without the old timer installing
    /// or duplicating the Compose child.
    func testAppleNavigationConsecutiveNativeBacksDuringPendingRemountRecover() {
        let app = XCUIApplication()
        app.launchArguments = [
            "--native-navigation-probe",
            "--native-navigation-reattach-delay-ms=4000",
        ]
        app.launch()
        record("launch args: --native-navigation-probe --native-navigation-reattach-delay-ms=4000")
        XCTAssertTrue(app.staticTexts["Apple native navigation"].waitForExistence(timeout: 30))

        appButton("Open detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app
        )
        settle(0.9)
        let beforeNested = inspectHost(app, "consecutive-before-nested")
        let originalTokens = field("stackTokens", in: beforeNested) ?? ""
        XCTAssertEqual(field("topChildren", in: beforeNested), "1")

        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=2 theme=light generation=1",
            in: app
        )
        settle(0.9)
        appButton("Open nested detail", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=3 theme=light generation=1",
            in: app
        )
        settle(0.9)
        let depthThree = inspectHost(app, "consecutive-before-back")
        expectField(depthThree, "depth", "3")
        let expectedCreated = intField("created", in: depthThree) ?? -1

        let detailBar = app.navigationBars["Detail"]
        XCTAssertTrue(detailBar.buttons.firstMatch.waitForExistence(timeout: 5))
        detailBar.buttons.firstMatch.tap()
        let depthThreeText = text(
            containing: "Host: tab=home selected=home route=detail depth=3 theme=light generation=1",
            in: app
        )
        XCTAssertTrue(
            waitForDisappearance(depthThreeText, timeout: 2),
            "First native back should expose the pending depth-2 guest route"
        )
        XCTAssertTrue(detailBar.buttons.firstMatch.exists)
        record("first native back reached depth 2; sending the second native back during the pending remount")
        detailBar.buttons.firstMatch.tap()

        XCTAssertTrue(
            waitForNativeDetailBackButtonLabel(app, expected: "Home", timeout: 8),
            "Consecutive native back taps should reach depth 1"
        )
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=light generation=1",
            in: app,
            timeout: 15
        )
        settle(0.6)
        let recovered = inspectHost(app, "after-consecutive-native-back")
        expectField(recovered, "tab", "home")
        expectField(recovered, "route", "detail")
        expectField(recovered, "depth", "1")
        expectField(recovered, "stack", "home/detail")
        expectField(recovered, "stackTokens", originalTokens)
        XCTAssertEqual(intField("created", in: recovered), expectedCreated)
        XCTAssertEqual(intField("alive", in: recovered), 4)
        XCTAssertEqual(intField("topChildren", in: recovered), 1)
        XCTAssertGreaterThanOrEqual(intField("remountsCancelled", in: recovered) ?? 0, 1)
        XCTAssertGreaterThanOrEqual(intField("remountsInstalled", in: recovered) ?? 0, 1)

        appButton("Toggle theme", in: app).tap()
        waitForContent(
            "Host: tab=home selected=home route=detail depth=1 theme=dark generation=1",
            in: app
        )
        settle(0.6)
        let afterTheme = inspectHost(app, "after-consecutive-native-back-theme")
        expectField(afterTheme, "style", "dark")
        XCTAssertEqual(intField("topChildren", in: afterTheme), 1)
        XCTAssertEqual(intField("created", in: afterTheme), expectedCreated)
        attachAutomationLog("12-consecutive-back-remount")
    }

    func testAppleNavigationRestoresStateAcrossRelaunch() {
        let app = XCUIApplication()
        app.launchArguments = ["--native-navigation-probe", "--native-navigation-persist"]
        app.launch()
        record("launch args: --native-navigation-probe --native-navigation-persist")

        XCTAssertTrue(app.staticTexts["Apple native navigation"].waitForExistence(timeout: 30))
        XCTAssertTrue(text(
            containing: "Host: tab=home selected=home route=home depth=0 theme=light generation=1",
            in: app
        ).waitForExistence(timeout: 15))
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
        record("terminate from gallery/detail dark")
        app.terminate()

        app.launchArguments = [
            "--native-navigation-probe",
            "--native-navigation-persist",
            "--native-navigation-restore",
        ]
        app.launch()
        record("relaunch args: --native-navigation-probe --native-navigation-persist --native-navigation-restore")
        XCTAssertTrue(app.staticTexts["Apple native navigation"].waitForExistence(timeout: 30))
        XCTAssertTrue(text(
            containing: "Host: tab=gallery selected=gallery route=detail depth=1 theme=dark generation=1",
            in: app
        ).waitForExistence(timeout: 20))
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
        capture("09-native-nav-restored-after-relaunch")
        attachTree("09-restored-after-relaunch", app: app)
        attachAutomationLog("09-restored")

        appButton("Pop via host", in: app).tap()
        waitForContent(
            "Host: tab=gallery selected=gallery route=gallery depth=0 theme=dark generation=1",
            in: app
        )
        XCTAssertTrue(app.navigationBars["Gallery"].waitForExistence(timeout: 8))
        XCTAssertTrue(restoredTabBar.buttons["Gallery"].isSelected)
        settle(1.0)
        let restoredPop = inspectHost(app, "after-restored-pop")
        expectField(restoredPop, "depth", "0")
        expectField(restoredPop, "stack", "gallery")
        XCTAssertEqual(intField("alive", in: restoredPop), 3)
        attachAutomationLog("10-restored-pop")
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

    /// Native state used for the edge-gesture retry decision: the system
    /// navigation bar's back button title is the previous stack item's title.
    private func nativeDetailBackButtonLabel(_ app: XCUIApplication) -> String? {
        let button = app.navigationBars["Detail"].buttons.firstMatch
        guard button.exists else { return nil }
        return button.label
    }

    private func waitForNativeDetailBackButtonLabel(
        _ app: XCUIApplication,
        expected: String,
        timeout: TimeInterval
    ) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            if nativeDetailBackButtonLabel(app) == expected { return true }
            RunLoop.current.run(until: Date().addingTimeInterval(0.15))
        } while Date() < deadline
        return nativeDetailBackButtonLabel(app) == expected
    }

    private enum NativeSwipeOutcome {
        case popped
        case didNotPop
        case indeterminate(String)
    }

    /// Decide whether a swipe popped using only native state. A late Home
    /// observation (including one after the initial timeout) is success. Only
    /// an explicitly observed, stable Detail state permits another gesture.
    /// Missing/unexpected labels get a short confirmation window and then fail
    /// the test without sending another swipe.
    private func waitForNativeSwipeOutcome(
        _ app: XCUIApplication,
        timeout: TimeInterval
    ) -> NativeSwipeOutcome {
        let deadline = Date().addingTimeInterval(timeout)
        var detailStableSince: Date?
        while true {
            let now = Date()
            let label = nativeDetailBackButtonLabel(app) ?? "missing"
            if label == "Home" {
                return .popped
            }
            if label == "Detail" {
                if detailStableSince == nil {
                    detailStableSince = now
                }
                if now >= deadline, let stableSince = detailStableSince, now.timeIntervalSince(stableSince) >= 0.5 {
                    return .didNotPop
                }
            } else {
                detailStableSince = nil
                if now >= deadline.addingTimeInterval(2.0) {
                    return .indeterminate(label)
                }
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.15))
        }
    }

    private func waitForDisappearance(_ element: XCUIElement, timeout: TimeInterval) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            if !element.exists { return true }
            RunLoop.current.run(until: Date().addingTimeInterval(0.15))
        } while Date() < deadline
        return !element.exists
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
        XCTAssertNotEqual(current, previous, "Native host inspection text did not refresh after tap")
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
