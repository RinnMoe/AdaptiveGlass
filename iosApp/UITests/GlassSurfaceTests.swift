import XCTest

final class GlassSurfaceTests: XCTestCase {
    func testSurfaceOverlay() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["--surface-probe"]
        app.launch()

        let backdrop = app.buttons.matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "surface.backdrop", "Surface backdrop"
        )).firstMatch
        XCTAssertTrue(backdrop.waitForExistence(timeout: 20))
        print("RIN-47 screen=\(app.frame) backdrop=\(backdrop.frame)")
        capture("surface-phase-a")
        app.buttons["Shift backdrop"].tap()
        capture("surface-phase-b")

        backdrop.tap()
        XCTAssertTrue(app.staticTexts["Backdrop taps: 1"].exists)
        app.buttons["Adjacent Compose action"].tap()
        XCTAssertTrue(app.staticTexts["Backdrop taps: 2"].exists)

        let material: String
        let path: String
        if #available(iOS 26, *) {
            material = "UIGlassEffect"
            path = "AppleLiquidGlass"
        } else {
            material = "UIBlurEffect"
            path = "AppleSystemMaterial"
        }
        let theme = app.staticTexts["\(path) / dark"].exists ? "dark" : "light"
        XCTAssertTrue(app.staticTexts["\(path) / \(theme)"].exists)
        inspect(app, expected: "\(material) 160x76 r20 \(theme) new")
        app.buttons["Enlarge"].tap()
        inspect(app, expected: "\(material) 216x108 r20 \(theme) same")
        capture("surface-enlarged")

        app.buttons["Remove panel"].tap()
        inspect(app, expected: "No native surface")
        capture("surface-removed")
        app.buttons["Restore panel"].tap()
        inspect(app, expected: "\(material) 216x108 r20 \(theme) new")
        backdrop.tap()
        XCTAssertTrue(app.staticTexts["Backdrop taps: 3"].exists)
        capture("surface-recreated")
    }

    private func inspect(_ app: XCUIApplication, expected: String) {
        app.buttons["Inspect native surface"].tap()
        XCTAssertTrue(app.staticTexts[expected].waitForExistence(timeout: 5), expected)
        print("RIN-47 native hierarchy: \(expected)")
    }

    private func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
