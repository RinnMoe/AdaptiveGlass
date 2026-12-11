import XCTest

final class GlassProbeTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
    }

    func testGlassInterop() {
        let app = XCUIApplication()
        app.launch()

        let increment = button("Increment", in: app)
        XCTAssertTrue(increment.waitForExistence(timeout: 20))
        increment.tap()
        XCTAssertTrue(app.staticTexts["Count: 1"].exists)

        app.buttons["CMP glass"].tap()
        let heading: String
        if #available(iOS 26, *) { heading = "iOS Liquid Glass" }
        else { heading = "Legacy native material" }
        XCTAssertTrue(app.staticTexts[heading].waitForExistence(timeout: 10))
        let uiKit = button("UIKit", in: app)
        let swift = app.buttons["probe.swiftui"]
        XCTAssertTrue(uiKit.waitForExistence(timeout: 10))
        XCTAssertTrue(swift.waitForExistence(timeout: 10))

        uiKit.tap()
        swift.tap()
        button("Material 3", in: app).tap()
        capture("cmp-after-first-taps")
        assertCounts("UIKit: 1 | SwiftUI: 1 | Material: 1", in: app)

        button("Step 1", in: app).tap()
        uiKit.tap()
        uiKit.tap()
        swift.tap()
        button("Material 3", in: app).tap()
        assertCounts("UIKit: 5 | SwiftUI: 3 | Material: 3", in: app)

        button("Disable", in: app).tap()
        XCTAssertFalse(uiKit.isEnabled)
        XCTAssertFalse(swift.isEnabled)
        XCTAssertFalse(button("Material 3", in: app).isEnabled)
        button("Enable", in: app).tap()
        XCTAssertTrue(swift.isEnabled)

        let originalWidth = uiKit.frame.width
        button("Wide", in: app).tap()
        XCTAssertGreaterThan(uiKit.frame.width, originalWidth)
        XCTAssertGreaterThan(swift.frame.width, originalWidth)
        capture("cmp-wide")
        button("Narrow", in: app).tap()

        app.buttons["Native control"].tap()
        XCTAssertTrue(app.staticTexts["Native background"].waitForExistence(timeout: 10))
        app.buttons["probe.swiftui"].tap()
        XCTAssertTrue(app.staticTexts["SwiftUI: 1"].exists)

        app.buttons["CMP glass"].tap()
        XCTAssertTrue(uiKit.waitForExistence(timeout: 10))
        assertCounts("UIKit: 0 | SwiftUI: 0 | Material: 0", in: app)
        XCUIDevice.shared.press(.home)
        app.activate()
        XCTAssertTrue(uiKit.exists)
        swift.tap()
        assertCounts("UIKit: 0 | SwiftUI: 1 | Material: 0", in: app)

        XCUIDevice.shared.orientation = .landscapeLeft
        capture("cmp-landscape")
        XCUIDevice.shared.orientation = .portrait
        app.buttons["Counter"].tap()
        XCTAssertTrue(increment.waitForExistence(timeout: 10))
    }

    func testSampling() {
        let app = XCUIApplication()
        app.launch()
        app.buttons["CMP glass"].tap()
        let uiKit = button("UIKit", in: app)
        XCTAssertTrue(uiKit.waitForExistence(timeout: 15))
        print("GlassProbe screen=\(app.frame) UIKit=\(uiKit.frame) SwiftUI=\(app.buttons["probe.swiftui"].frame)")
        capture("cmp-phase-a")
        button("Shift stripes", in: app).tap()
        capture("cmp-phase-b")

        let window = app.windows.firstMatch
        let y = uiKit.frame.midY - window.frame.minY
        let origin = window.coordinate(withNormalizedOffset: .zero)
        origin.withOffset(CGVector(dx: window.frame.width - 34, dy: y))
            .press(forDuration: 0.05, thenDragTo: origin.withOffset(CGVector(dx: 40, dy: y)))
        capture("cmp-scroll")
        button("Placement: overlay", in: app).tap()
        XCTAssertTrue(button("Placement: underlay", in: app).waitForExistence(timeout: 5))
        capture("cmp-underlay")
    }

    func testNativeReference() {
        let app = XCUIApplication()
        app.launch()
        app.buttons["Native control"].tap()
        XCTAssertTrue(app.staticTexts["Native background"].waitForExistence(timeout: 10))
        capture("native-phase-a")
        app.buttons["Shift stripes"].tap()
        capture("native-phase-b")
    }

    func testUIKitOnly() {
        assertIsolatedPath("--probe-uikit-only", buttonLabel: "UIKit", imageName: "uikit-only")
    }

    func testSwiftUIOnly() {
        assertIsolatedPath("--probe-swiftui-only", buttonLabel: "SwiftUI", imageName: "swiftui-only")
    }

    private func assertIsolatedPath(_ argument: String, buttonLabel: String, imageName: String) {
        let app = XCUIApplication()
        app.launchArguments = [argument]
        app.launch()
        app.buttons["CMP glass"].tap()
        XCTAssertTrue(button(buttonLabel, in: app).waitForExistence(timeout: 15))
        capture("\(imageName)-phase-a")
        button("Shift stripes", in: app).tap()
        capture("\(imageName)-phase-b")
    }

    private func button(_ label: String, in app: XCUIApplication) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", label)).firstMatch
    }

    private func assertCounts(_ value: String, in app: XCUIApplication) {
        XCTAssertTrue(app.staticTexts[value].waitForExistence(timeout: 5), value)
    }

    private func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
