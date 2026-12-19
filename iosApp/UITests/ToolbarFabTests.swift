import XCTest

final class ToolbarFabTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
    }

    func testToolbarFab() {
        let app = XCUIApplication()
        app.launchArguments = ["--toolbar-fab-probe"]
        app.launch()

        let (path, effect) = expectedPlatform()
        XCTAssertTrue(app.staticTexts["\(path) / \(path) · light"].waitForExistence(timeout: 25))
        assertCounts(app, nav: 0, actions: 0, fab: 0, ref: 0)

        let title = app.staticTexts["Project gallery"]
        let back = button("Back to projects", in: app)
        let filter = button("Filter projects", in: app)
        let create = button("Create project", in: app)
        let fab = button("Create item", in: app)
        XCTAssertTrue(title.waitForExistence(timeout: 10))
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(filter.exists)
        XCTAssertTrue(create.exists)
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        assertMinimumTarget(back, minimum: 47.5)
        assertMinimumTarget(filter, minimum: 47.5)
        assertMinimumTarget(create, minimum: 47.5)
        assertMinimumTarget(fab, minimum: 55.5)
        let fullTitleWidth = title.frame.width
        XCTAssertGreaterThan(fullTitleWidth, 80)

        inspect(app, fragments: [
            "mounted=2",
            "toolbar=\(effect) ",
            "r0 light new buttons=3 titleClipped=false title=Project gallery",
            "fab=\(effect) ",
            "r28 light new fabEnabled=true",
        ])
        capture("toolbar-fab-light")

        back.tap()
        assertCounts(app, nav: 1, actions: 0, fab: 0, ref: 0)
        filter.tap()
        assertCounts(app, nav: 1, actions: 1, fab: 0, ref: 0)
        create.tap()
        assertCounts(app, nav: 1, actions: 2, fab: 0, ref: 0)
        fab.tap()
        assertCounts(app, nav: 1, actions: 2, fab: 1, ref: 0)

        button("Disable controls", in: app).tap()
        XCTAssertTrue(app.staticTexts["Controls disabled"].waitForExistence(timeout: 5))
        XCTAssertFalse(back.isEnabled)
        XCTAssertFalse(filter.isEnabled)
        XCTAssertFalse(create.isEnabled)
        XCTAssertFalse(fab.isEnabled)
        XCTAssertFalse(button("MD3 Ref", in: app).isEnabled)
        back.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        filter.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        create.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        fab.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        assertCounts(app, nav: 1, actions: 2, fab: 1, ref: 0)
        inspect(app, fragments: ["mounted=2", "fabEnabled=false"])
        capture("toolbar-fab-disabled")

        button("Enable controls", in: app).tap()
        XCTAssertTrue(app.staticTexts["Controls enabled"].waitForExistence(timeout: 5))
        XCTAssertTrue(back.isEnabled)
        XCTAssertTrue(fab.isEnabled)
        back.tap()
        fab.tap()
        assertCounts(app, nav: 2, actions: 2, fab: 2, ref: 0)

        button("Switch theme", in: app).tap()
        XCTAssertTrue(app.staticTexts["\(path) / \(path) · dark"].waitForExistence(timeout: 5))
        inspect(app, fragments: [
            "mounted=2",
            "r0 dark same buttons=3",
            "r28 dark same fabEnabled=true",
        ])
        capture("toolbar-fab-dark")
        button("Switch theme", in: app).tap()
        XCTAssertTrue(app.staticTexts["\(path) / \(path) · light"].waitForExistence(timeout: 5))

        button("Narrow width", in: app).tap()
        XCTAssertTrue(button("Full width", in: app).waitForExistence(timeout: 5))
        XCTAssertLessThan(title.frame.width, fullTitleWidth - 20)
        XCTAssertTrue(back.isHittable)
        assertMinimumTarget(back, minimum: 47.5)
        assertMinimumTarget(fab, minimum: 55.5)
        inspect(app, fragments: ["mounted=2", "buttons=3 titleClipped=true title=Project gallery"])
        capture("toolbar-fab-narrow")
        // isHittable can be stale for the UIKit overlay immediately after the
        // Compose width change on iOS 17.5; prove touch delivery instead.
        fab.tap()
        assertCounts(app, nav: 2, actions: 2, fab: 3, ref: 0)

        button("Long title", in: app).tap()
        XCTAssertTrue(app.staticTexts["Team workspace and recent activity across projects"].waitForExistence(timeout: 5))
        inspect(app, fragments: ["mounted=2", "buttons=3 titleClipped=true title=Team workspace and recent activity across projects"])
        filter.tap()
        assertCounts(app, nav: 2, actions: 3, fab: 3, ref: 0)
        capture("toolbar-fab-narrow-long")

        button("Remove controls", in: app).tap()
        XCTAssertFalse(back.exists)
        XCTAssertFalse(fab.exists)
        XCTAssertFalse(title.exists)
        inspect(app, fragments: ["mounted=0 toolbarReleased=true fabReleased=true"])
        capture("toolbar-fab-removed")

        button("Restore controls", in: app).tap()
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        inspect(app, fragments: [
            "mounted=2",
            "r0 light new buttons=3",
            "r28 light new fabEnabled=true",
        ])
        back.tap()
        fab.tap()
        assertCounts(app, nav: 3, actions: 3, fab: 4, ref: 0)
        capture("toolbar-fab-restored")
    }

    func testToolbarFabLargeText() {
        let app = XCUIApplication()
        app.launchArguments = [
            "--toolbar-fab-probe",
            "-UIPreferredContentSizeCategoryName",
            "UICTContentSizeCategoryAccessibilityXXXL",
        ]
        app.launch()
        let (path, _) = expectedPlatform()
        XCTAssertTrue(app.staticTexts["\(path) / \(path) · light"].waitForExistence(timeout: 25))
        let back = button("Back to projects", in: app)
        let fab = button("Create item", in: app)
        XCTAssertTrue(back.waitForExistence(timeout: 10))
        XCTAssertTrue(fab.waitForExistence(timeout: 10))
        assertMinimumTarget(back, minimum: 47.5)
        assertMinimumTarget(fab, minimum: 55.5)
        capture("toolbar-fab-large-text")
        back.tap()
        fab.tap()
        assertCounts(app, nav: 1, actions: 0, fab: 1, ref: 0)
    }

    private func expectedPlatform() -> (String, String) {
        if #available(iOS 26, *) {
            return ("AppleLiquidGlass", "UIGlassEffect")
        }
        return ("AppleSystemMaterial", "UIBlurEffect")
    }

    private func button(_ label: String, in app: XCUIApplication) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", label)).firstMatch
    }

    private func assertMinimumTarget(_ control: XCUIElement, minimum: CGFloat) {
        XCTAssertGreaterThanOrEqual(control.frame.width, minimum)
        XCTAssertGreaterThanOrEqual(control.frame.height, minimum)
    }

    private func assertCounts(_ app: XCUIApplication, nav: Int, actions: Int, fab: Int, ref: Int) {
        let summary = "Counts: nav=\(nav) actions=\(actions) fab=\(fab) ref=\(ref)"
        XCTAssertTrue(app.staticTexts[summary].waitForExistence(timeout: 5), summary)
    }

    private func inspect(_ app: XCUIApplication, fragments: [String]) {
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))
        button("Inspect native", in: app).tap()
        for fragment in fragments {
            let match = app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", fragment)).firstMatch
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
