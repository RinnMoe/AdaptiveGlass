import XCTest

final class G2RegressionTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
    }

    func testG2Regression() {
        let app = XCUIApplication()
        app.launchArguments = ["--g2-regression-probe"]
        app.launch()

        let platform = expectedPlatform()
        XCTAssertTrue(app.staticTexts["G2 regression probe"].waitForExistence(timeout: 25))
        XCTAssertTrue(app.staticTexts["Path: \(platform.path) / \(platform.path)"].exists)
        XCTAssertTrue(text(containing: "Theme: light", in: app).exists)
        XCTAssertTrue(text(containing: "Controls: enabled", in: app).exists)
        XCTAssertTrue(text(containing: "Surfaces: shown", in: app).exists)
        XCTAssertTrue(text(containing: "Layout: Adjacent", in: app).exists)
        XCTAssertTrue(text(containing: "Mode: glass", in: app).exists)
        XCTAssertTrue(text(containing: "Container: \(platform.containerLabel)", in: app).exists)
        assertCounts(app, backdrop: 0, action: 0, icon: 0, nav: 0, toolbar: 0, fab: 0)

        let backdrop = app.buttons.matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "g2.backdrop", "G2 backdrop"
        )).firstMatch
        let back = button("Back to projects", in: app)
        let filter = button("Filter projects", in: app)
        let create = button("Create project", in: app)
        let collect = button("Collect", in: app)
        let quick = button("Quick add", in: app)
        let fab = button("Create item", in: app)
        XCTAssertTrue(backdrop.waitForExistence(timeout: 10))
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(filter.exists)
        XCTAssertTrue(create.exists)
        XCTAssertTrue(collect.waitForExistence(timeout: 10))
        XCTAssertTrue(quick.exists)
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["G2 workspace"].exists)

        for control in [back, filter, create] {
            assertMinimumTarget(control, minimum: 47.5)
        }
        assertMinimumTarget(collect, minimum: 47.5)
        assertMinimumTarget(quick, minimum: 47.5)
        assertMinimumTarget(fab, minimum: 55.5)

        back.tap()
        assertCounts(app, backdrop: 0, action: 0, icon: 0, nav: 1, toolbar: 0, fab: 0)
        filter.tap()
        assertCounts(app, backdrop: 0, action: 0, icon: 0, nav: 1, toolbar: 1, fab: 0)
        create.tap()
        assertCounts(app, backdrop: 0, action: 0, icon: 0, nav: 1, toolbar: 2, fab: 0)
        collect.tap()
        assertCounts(app, backdrop: 0, action: 1, icon: 0, nav: 1, toolbar: 2, fab: 0)
        quick.tap()
        assertCounts(app, backdrop: 0, action: 1, icon: 1, nav: 1, toolbar: 2, fab: 0)
        fab.tap()
        assertCounts(app, backdrop: 0, action: 1, icon: 1, nav: 1, toolbar: 2, fab: 1)
        backdrop.tap()
        assertCounts(app, backdrop: 1, action: 1, icon: 1, nav: 1, toolbar: 2, fab: 1)

        inspect(app, fragments: [
            "mounted=2",
            "toolbar=\(platform.effect) ",
            "fab=\(platform.effect) ",
            "container=\(platform.containerInspect)",
        ])
        capture("g2-light")

        button("Disable controls", in: app).tap()
        XCTAssertTrue(text(containing: "Controls: disabled", in: app).waitForExistence(timeout: 5))
        XCTAssertFalse(back.isEnabled)
        XCTAssertFalse(filter.isEnabled)
        XCTAssertFalse(create.isEnabled)
        XCTAssertFalse(collect.isEnabled)
        XCTAssertFalse(quick.isEnabled)
        XCTAssertFalse(fab.isEnabled)
        for control in [back, filter, create, collect, quick, fab] {
            control.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        }
        assertCounts(app, backdrop: 1, action: 1, icon: 1, nav: 1, toolbar: 2, fab: 1)
        capture("g2-disabled")

        button("Enable controls", in: app).tap()
        XCTAssertTrue(text(containing: "Controls: enabled", in: app).waitForExistence(timeout: 5))
        XCTAssertTrue(back.isEnabled)
        XCTAssertTrue(fab.isEnabled)
        back.tap()
        assertCounts(app, backdrop: 1, action: 1, icon: 1, nav: 2, toolbar: 2, fab: 1)

        button("Switch theme", in: app).tap()
        XCTAssertTrue(text(containing: "Theme: dark", in: app).waitForExistence(timeout: 5))
        inspect(app, fragments: [
            "mounted=2",
            "r0 dark same buttons=3",
            "r28 dark same fabEnabled=true",
        ])
        capture("g2-dark")
        button("Switch theme", in: app).tap()
        XCTAssertTrue(text(containing: "Theme: light", in: app).waitForExistence(timeout: 5))

        button("Next layout", in: app).tap()
        XCTAssertTrue(text(containing: "Layout: Overlap", in: app).waitForExistence(timeout: 5))
        button("Next layout", in: app).tap()
        XCTAssertTrue(text(containing: "Layout: Separated", in: app).waitForExistence(timeout: 5))
        button("Next layout", in: app).tap()
        XCTAssertTrue(text(containing: "Layout: Adjacent", in: app).waitForExistence(timeout: 5))

        button("Shift backdrop", in: app).tap()
        XCTAssertTrue(collect.exists)
        capture("g2-shifted")
        button("Shift backdrop", in: app).tap()

        button("Remove glass", in: app).tap()
        XCTAssertTrue(text(containing: "Surfaces: removed", in: app).waitForExistence(timeout: 5))
        XCTAssertFalse(back.exists)
        XCTAssertFalse(collect.exists)
        XCTAssertFalse(quick.exists)
        XCTAssertFalse(fab.exists)
        inspect(app, fragments: ["mounted=0 toolbarReleased=true fabReleased=true", "container=none"])
        capture("g2-removed")

        button("Restore glass", in: app).tap()
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(collect.waitForExistence(timeout: 10))
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        assertCounts(app, backdrop: 1, action: 1, icon: 1, nav: 2, toolbar: 2, fab: 1)
        inspect(app, fragments: [
            "mounted=2",
            "toolbar=\(platform.effect) ",
            "fab=\(platform.effect) ",
            "container=\(platform.containerInspect)",
        ])
        back.tap()
        fab.tap()
        assertCounts(app, backdrop: 1, action: 1, icon: 1, nav: 3, toolbar: 2, fab: 2)
        capture("g2-restored")

        button("Baseline mode", in: app).tap()
        XCTAssertTrue(text(containing: "Mode: no-glass baseline", in: app).waitForExistence(timeout: 5))
        XCTAssertTrue(button("Collect", in: app).exists)
        XCTAssertTrue(button("Quick add", in: app).exists)
        button("Collect", in: app).tap()
        assertCounts(app, backdrop: 1, action: 2, icon: 1, nav: 3, toolbar: 2, fab: 2)
        capture("g2-baseline")
        button("Glass mode", in: app).tap()
        XCTAssertTrue(text(containing: "Mode: glass", in: app).waitForExistence(timeout: 5))
    }

    func testG2RegressionLargeText() {
        let app = XCUIApplication()
        app.launchArguments = [
            "--g2-regression-probe",
            "-UIPreferredContentSizeCategoryName",
            "UICTContentSizeCategoryAccessibilityXXXL",
        ]
        app.launch()

        let platform = expectedPlatform()
        XCTAssertTrue(app.staticTexts["G2 regression probe"].waitForExistence(timeout: 25))
        XCTAssertTrue(text(containing: "Path: \(platform.path) / \(platform.path)", in: app).exists)
        let back = button("Back to projects", in: app)
        let fab = button("Create item", in: app)
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        assertMinimumTarget(back, minimum: 47.5)
        assertMinimumTarget(fab, minimum: 55.5)
        capture("g2-large-text")
        fab.tap()
        var summary = text(
            containing: "Counts: backdrop=0 action=0 icon=0 nav=0 toolbar=0 fab=1",
            in: app
        )
        if !summary.exists {
            app.swipeUp()
        }
        summary = text(
            containing: "Counts: backdrop=0 action=0 icon=0 nav=0 toolbar=0 fab=1",
            in: app
        )
        XCTAssertTrue(summary.waitForExistence(timeout: 5))
    }

    private func expectedPlatform() -> (path: String, effect: String, containerLabel: String, containerInspect: String) {
        if #available(iOS 26, *) {
            return (
                "AppleLiquidGlass", "UIGlassEffect", "native fusion",
                "UIGlassContainerEffect spacing=28 children=2"
            )
        }
        return (
            "AppleSystemMaterial", "UIBlurEffect", "fallback surfaces, no fusion",
            "container=none"
        )
    }

    private func button(_ label: String, in app: XCUIApplication) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", label)).firstMatch
    }

    private func text(containing fragment: String, in app: XCUIApplication) -> XCUIElement {
        app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", fragment)).firstMatch
    }

    private func assertMinimumTarget(_ control: XCUIElement, minimum: CGFloat) {
        XCTAssertGreaterThanOrEqual(control.frame.width, minimum)
        XCTAssertGreaterThanOrEqual(control.frame.height, minimum)
    }

    private func assertCounts(
        _ app: XCUIApplication,
        backdrop: Int, action: Int, icon: Int, nav: Int, toolbar: Int, fab: Int
    ) {
        let summary = "Counts: backdrop=\(backdrop) action=\(action) icon=\(icon) nav=\(nav) toolbar=\(toolbar) fab=\(fab)"
        let match = text(containing: summary, in: app)
        XCTAssertTrue(match.waitForExistence(timeout: 5), summary)
    }

    private func inspect(_ app: XCUIApplication, fragments: [String]) {
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))
        button("Inspect native", in: app).tap()
        for fragment in fragments {
            let match = text(containing: fragment, in: app)
            XCTAssertTrue(match.waitForExistence(timeout: 5), "Missing native fragment: \(fragment)")
        }
    }

    private func capture(_ name: String) {
        RunLoop.current.run(until: Date().addingTimeInterval(0.5))
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
