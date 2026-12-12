import XCTest

final class DistributionTests: XCTestCase {
    func testGlassOverChangingComposeContent() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["--inspect-glass"]
        app.launch()
        let glass = app.buttons["Glass +1"]
        let icon = app.buttons["Add drop"]
        XCTAssertTrue(glass.waitForExistence(timeout: 30))
        XCTAssertTrue(icon.isHittable)
        assertMinimumTarget(glass)
        assertMinimumTarget(icon)

        attach(app, name: "phase-a")
        app.buttons["Shift stripes"].tap()
        attach(app, name: "phase-b")

        glass.tap()
        assertCounts(app, 1, 0)
        icon.tap()
        assertCounts(app, 1, 1)

        app.buttons["Change callback"].tap()
        glass.tap()
        icon.tap()
        assertCounts(app, 11, 11)

        app.buttons["Disable"].tap()
        XCTAssertFalse(glass.isEnabled)
        XCTAssertFalse(icon.isEnabled)
        glass.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        icon.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        assertCounts(app, 11, 11)
        attach(app, name: "disabled")

        app.buttons["Enable"].tap()
        XCTAssertTrue(glass.isEnabled)
        XCTAssertTrue(icon.isEnabled)
        glass.tap()
        icon.tap()
        assertCounts(app, 21, 21)

        let frame = glass.frame
        let screen = app.frame
        let geometry = XCTAttachment(string: "\(frame.minX),\(frame.minY),\(frame.width),\(frame.height),\(screen.width),\(screen.height)")
        geometry.name = "geometry"
        geometry.lifetime = .keepAlways
        add(geometry)

        app.buttons["Hide probe"].tap()
        XCTAssertFalse(glass.exists)
        XCTAssertFalse(icon.exists)
        attach(app, name: "removed")
        app.buttons["Show probe"].tap()
        XCTAssertTrue(glass.waitForExistence(timeout: 5))
        XCTAssertTrue(icon.isHittable)
        glass.tap()
        icon.tap()
        assertCounts(app, 31, 31)
        attach(app, name: "rebuilt")
    }

    func testDarkAppearance() {
        let app = XCUIApplication()
        app.launchArguments = ["--inspect-glass", "--dark-glass"]
        app.launch()
        let glass = app.buttons["Glass +1"]
        XCTAssertTrue(glass.waitForExistence(timeout: 30))
        let icon = app.buttons["Add drop"]
        XCTAssertTrue(icon.isHittable)
        glass.tap()
        icon.tap()
        assertCounts(app, 1, 1)
        attach(app, name: "dark")
    }

    private func assertCounts(_ app: XCUIApplication, _ text: Int, _ icon: Int) {
        XCTAssertTrue(app.staticTexts["Taps: \(text)"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Icon taps: \(icon)"].waitForExistence(timeout: 5))
    }

    private func assertMinimumTarget(_ control: XCUIElement) {
        XCTAssertGreaterThanOrEqual(control.frame.width, 47.5)
        XCTAssertGreaterThanOrEqual(control.frame.height, 47.5)
    }

    private func attach(_ app: XCUIApplication, name: String) {
        // Wait for the UIKit material to consume the newly rendered Compose frame.
        RunLoop.current.run(until: Date().addingTimeInterval(0.5))
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
