import XCTest

final class ShowcaseTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
    }

    func testShowcaseLightAndInteractions() {
        let app = XCUIApplication()
        app.launchArguments = ["--showcase"]
        app.launch()

        let (path, effect) = expectedPlatform()
        XCTAssertTrue(app.staticTexts["\(path) · light"].waitForExistence(timeout: 20))
        assertCounts(app, 0, 0, 0, 0)

        let backdrop = app.buttons.matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "showcase.backdrop", "Showcase backdrop"
        )).firstMatch
        let materialButton = button("Material action", in: app)
        let collect = button("Collect", in: app)
        let quickAdd = button("Quick add", in: app)
        XCTAssertTrue(backdrop.waitForExistence(timeout: 10))
        XCTAssertTrue(collect.waitForExistence(timeout: 10))
        XCTAssertTrue(quickAdd.isHittable)
        assertMinimumTarget(collect)
        assertMinimumTarget(quickAdd)
        let initialWidth = collect.frame.width

        inspectNative(app, expectedFragments: [
            "mounted=3",
            "surface=\(effect) 168x64 r20 light new",
            "button=\(effect) 168x48 light new",
            "icon=\(effect) ",
            "light new",
        ])

        capture("showcase-light-scene0")
        button("Next scene", in: app).tap()
        XCTAssertTrue(app.staticTexts["Scene: Sunset · Event: Scene -> Sunset"].waitForExistence(timeout: 5))
        capture("showcase-light-scene1")

        materialButton.tap()
        collect.tap()
        quickAdd.tap()
        assertCounts(app, 1, 1, 1, 0)

        tapGlassSurfaceCenter(in: app, backdrop: backdrop)
        assertCounts(app, 1, 1, 1, 1)

        button("Step: +1", in: app).tap()
        XCTAssertTrue(button("Step: +10", in: app).waitForExistence(timeout: 5))
        materialButton.tap()
        collect.tap()
        quickAdd.tap()
        assertCounts(app, 11, 11, 11, 1)

        button("Disable controls", in: app).tap()
        XCTAssertTrue(button("Enable controls", in: app).waitForExistence(timeout: 5))
        XCTAssertFalse(materialButton.isEnabled)
        XCTAssertFalse(collect.isEnabled)
        XCTAssertFalse(quickAdd.isEnabled)
        collect.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        quickAdd.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        assertCounts(app, 11, 11, 11, 1)

        button("Enable controls", in: app).tap()
        XCTAssertTrue(collect.isEnabled)
        collect.tap()
        quickAdd.tap()
        assertCounts(app, 11, 21, 21, 1)

        button("Expand layout", in: app).tap()
        XCTAssertGreaterThan(collect.frame.width, initialWidth)
        inspectNative(app, expectedFragments: [
            "mounted=3",
            "surface=\(effect) 240x84 r20 light same",
            "button=\(effect) 216x48 light same",
            "icon=\(effect) ",
            "light same",
        ])
        capture("showcase-light-expanded")

        button("Remove glass", in: app).tap()
        XCTAssertFalse(collect.exists)
        XCTAssertFalse(quickAdd.exists)
        inspectNative(app, expectedFragments: [
            "mounted=0 surfaceReleased=true buttonReleased=true iconReleased=true",
        ])
        capture("showcase-light-removed")

        button("Restore glass", in: app).tap()
        XCTAssertTrue(collect.waitForExistence(timeout: 5))
        XCTAssertTrue(quickAdd.isHittable)
        inspectNative(app, expectedFragments: [
            "mounted=3",
            "surface=\(effect) 240x84 r20 light new",
            "button=\(effect) 216x48 light new",
        ])
        collect.tap()
        quickAdd.tap()
        tapGlassSurfaceCenter(in: app, backdrop: backdrop)
        assertCounts(app, 11, 31, 31, 2)
        capture("showcase-light-restored")
    }

    func testShowcaseDarkAppearance() {
        let app = XCUIApplication()
        app.launchArguments = ["--showcase"]
        app.launch()

        let (path, effect) = expectedPlatform()
        XCTAssertTrue(app.staticTexts["\(path) · dark"].waitForExistence(timeout: 20))
        let backdrop = app.buttons.matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "showcase.backdrop", "Showcase backdrop"
        )).firstMatch
        let materialButton = button("Material action", in: app)
        let collect = button("Collect", in: app)
        let quickAdd = button("Quick add", in: app)
        XCTAssertTrue(collect.waitForExistence(timeout: 10))
        XCTAssertTrue(quickAdd.isHittable)

        inspectNative(app, expectedFragments: [
            "mounted=3",
            "surface=\(effect) 168x64 r20 dark new",
            "button=\(effect) 168x48 dark new",
            "icon=\(effect) ",
            "dark new",
        ])

        capture("showcase-dark-scene0")
        button("Next scene", in: app).tap()
        XCTAssertTrue(app.staticTexts["Scene: Sunset · Event: Scene -> Sunset"].waitForExistence(timeout: 5))
        capture("showcase-dark-scene1")

        materialButton.tap()
        collect.tap()
        quickAdd.tap()
        tapGlassSurfaceCenter(in: app, backdrop: backdrop)
        assertCounts(app, 1, 1, 1, 1)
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

    private func assertCounts(_ app: XCUIApplication, _ m: Int, _ g: Int, _ i: Int, _ b: Int) {
        let summary = "Material: \(m) | Glass: \(g) | Icon: \(i) | Backdrop: \(b)"
        XCTAssertTrue(app.staticTexts[summary].waitForExistence(timeout: 5), summary)
    }

    private func assertMinimumTarget(_ control: XCUIElement) {
        XCTAssertGreaterThanOrEqual(control.frame.width, 47.5)
        XCTAssertGreaterThanOrEqual(control.frame.height, 47.5)
    }

    private func tapGlassSurfaceCenter(in app: XCUIApplication, backdrop: XCUIElement) {
        let origin = app.coordinate(withNormalizedOffset: .zero)
        let x = backdrop.frame.midX - app.frame.minX
        let y = backdrop.frame.midY - app.frame.minY
        origin.withOffset(CGVector(dx: x, dy: y)).tap()
    }

    private func inspectNative(_ app: XCUIApplication, expectedFragments: [String]) {
        button("Inspect native", in: app).tap()
        for fragment in expectedFragments {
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
