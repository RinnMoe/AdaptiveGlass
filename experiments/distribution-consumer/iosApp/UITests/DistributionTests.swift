import XCTest

final class DistributionTests: XCTestCase {
    func testGlassOverChangingComposeContent() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        let glass = app.buttons["Glass +1"]
        XCTAssertTrue(glass.waitForExistence(timeout: 30))
        XCTAssertTrue(app.staticTexts["Taps: 0"].exists)

        attach(app, name: "phase-a")
        app.buttons["Shift stripes"].tap()
        attach(app, name: "phase-b")

        glass.tap()
        XCTAssertTrue(app.staticTexts["Taps: 1"].waitForExistence(timeout: 5))
        app.buttons["Disable"].tap()
        XCTAssertFalse(glass.isEnabled)
        app.buttons["Enable"].tap()
        XCTAssertTrue(glass.isEnabled)
        glass.tap()
        XCTAssertTrue(app.staticTexts["Taps: 2"].waitForExistence(timeout: 5))

        let frame = glass.frame
        let screen = app.frame
        let geometry = XCTAttachment(string: "\(frame.minX),\(frame.minY),\(frame.width),\(frame.height),\(screen.width),\(screen.height)")
        geometry.name = "geometry"
        geometry.lifetime = .keepAlways
        add(geometry)

        app.buttons["Hide probe"].tap()
        XCTAssertFalse(glass.exists)
        app.buttons["Show probe"].tap()
        XCTAssertTrue(glass.waitForExistence(timeout: 5))
        glass.tap()
        XCTAssertTrue(app.staticTexts["Taps: 3"].waitForExistence(timeout: 5))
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
