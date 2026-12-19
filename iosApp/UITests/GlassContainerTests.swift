import XCTest

final class GlassContainerTests: XCTestCase {
    func testContainerFusion() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["--container-probe"]
        app.launch()

        let backdrop = app.buttons.matching(NSPredicate(
            format: "identifier == %@ OR label == %@", "container.backdrop", "Container backdrop"
        )).firstMatch
        XCTAssertTrue(backdrop.waitForExistence(timeout: 20))

        let native: Bool
        if #available(iOS 26, *) {
            native = true
            XCTAssertTrue(app.staticTexts["Path: AppleLiquidGlass"].exists)
            XCTAssertTrue(app.staticTexts["Container: native fusion"].exists)
        } else {
            native = false
            XCTAssertTrue(app.staticTexts["Path: AppleSystemMaterial"].exists)
            XCTAssertTrue(app.staticTexts["Container: fallback surfaces, no fusion"].exists)
        }
        XCTAssertTrue(app.staticTexts["Layout: Adjacent"].exists)
        XCTAssertTrue(app.staticTexts["Rendering: GlassContainer"].exists)
        XCTAssertTrue(app.staticTexts["Glass: shown"].exists)
        XCTAssertTrue(app.staticTexts["Size: compact"].exists)
        XCTAssertTrue(app.staticTexts["Clip: off"].exists)
        XCTAssertTrue(app.staticTexts["Backdrop taps: 0"].exists)
        XCTAssertTrue(app.staticTexts["Backdrop scroll: 0"].exists)

        if native {
            inspect(app, containing: "container=UIGlassContainerEffect spacing=28 children=2 sizes=96x60+96x60 frames=24,18,96x60+126,18,96x60 standalone=0 interact=0 clips=1")
        } else {
            inspect(app, containing: "container=none standalone=2 standaloneTypes=UIBlurEffect")
        }

        capture("container-phase-a")
        app.buttons["Shift backdrop"].tap()
        XCTAssertTrue(app.staticTexts["Backdrop taps: 0"].exists)
        capture("container-phase-b")

        backdrop.tap()
        XCTAssertTrue(app.staticTexts["Backdrop taps: 1"].waitForExistence(timeout: 5))
        app.buttons["Adjacent"].tap()
        XCTAssertTrue(app.staticTexts["Layout: Adjacent"].exists)
        capture("container-adjacent")

        app.buttons["Overlap"].tap()
        XCTAssertTrue(app.staticTexts["Layout: Overlap"].waitForExistence(timeout: 5))
        capture("container-overlap")

        app.buttons["Separated"].tap()
        XCTAssertTrue(app.staticTexts["Layout: Separated"].waitForExistence(timeout: 5))
        capture("container-separated")

        app.buttons["Adjacent"].tap()
        app.buttons["Enlarge"].tap()
        XCTAssertTrue(app.staticTexts["Size: large"].waitForExistence(timeout: 5))
        capture("container-enlarged")
        if native {
            inspect(app, containing: "container=UIGlassContainerEffect spacing=28 children=2 sizes=124x72+124x72 frames=16,12,124x72+146,12,124x72 standalone=0 interact=0 clips=1")
        } else {
            inspect(app, containing: "container=none standalone=2 standaloneTypes=UIBlurEffect")
        }
        app.buttons["Shrink"].tap()
        XCTAssertTrue(app.staticTexts["Size: compact"].waitForExistence(timeout: 5))
        if native {
            inspect(app, containing: "children=2 sizes=96x60+96x60 frames=24,18,96x60+126,18,96x60 standalone=0 interact=0 clips=1")
        }

        app.buttons["Slide backdrop"].tap()
        let moved = app.staticTexts.matching(NSPredicate(
            format: "label BEGINSWITH %@ AND label != %@", "Backdrop scroll: ", "Backdrop scroll: 0"
        )).firstMatch
        XCTAssertTrue(moved.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Backdrop taps: 1"].exists)
        capture("container-backdrop-slid")
        app.buttons["Backdrop start"].tap()
        XCTAssertTrue(app.staticTexts["Backdrop scroll: 0"].waitForExistence(timeout: 5))

        app.buttons["Clip edges"].tap()
        XCTAssertTrue(app.staticTexts["Clip: on"].waitForExistence(timeout: 5))
        capture("container-clipped")
        app.buttons["Unclip edges"].tap()
        XCTAssertTrue(app.staticTexts["Clip: off"].waitForExistence(timeout: 5))

        app.buttons["Overlap"].tap()
        app.buttons["Standalone"].tap()
        XCTAssertTrue(app.staticTexts["Rendering: standalone"].waitForExistence(timeout: 5))
        capture("container-standalone-overlap")
        if native {
            inspect(app, containing: "container=none standalone=2 standaloneTypes=UIGlassEffect")
        } else {
            inspect(app, containing: "container=none standalone=2 standaloneTypes=UIBlurEffect")
        }
        app.buttons["Grouped"].tap()
        XCTAssertTrue(app.staticTexts["Rendering: GlassContainer"].waitForExistence(timeout: 5))
        capture("container-grouped-overlap")
        app.buttons["Adjacent"].tap()
        if native {
            inspect(app, containing: "container=UIGlassContainerEffect spacing=28 children=2 sizes=96x60+96x60 frames=24,18,96x60+126,18,96x60 standalone=0 interact=0 clips=1")
        }

        app.buttons["Remove glass"].tap()
        XCTAssertTrue(app.staticTexts["Glass: removed"].waitForExistence(timeout: 5))
        capture("container-removed")
        inspect(app, containing: "container=none standalone=0")
        if native {
            inspect(app, containing: "containerReleased=true childrenReleased=true")
        }
        app.buttons["Restore glass"].tap()
        XCTAssertTrue(app.staticTexts["Glass: shown"].waitForExistence(timeout: 5))
        capture("container-restored")
        if native {
            inspect(app, containing: "container=UIGlassContainerEffect spacing=28 children=2 sizes=96x60+96x60 frames=24,18,96x60+126,18,96x60 standalone=0 interact=0 clips=1")
        } else {
            inspect(app, containing: "container=none standalone=2 standaloneTypes=UIBlurEffect")
        }

        for _ in 0..<3 {
            if app.staticTexts["Scroll marker: RIN-50 container probe"].exists { break }
            app.swipeUp()
        }
        XCTAssertTrue(app.staticTexts["Scroll marker: RIN-50 container probe"].waitForExistence(timeout: 5))
        capture("container-scrolled")
        print("RIN-50 container probe passed native=\(native)")
    }

    private func inspect(_ app: XCUIApplication, containing fragment: String) {
        app.buttons["Inspect native container"].tap()
        let predicate = NSPredicate(format: "label CONTAINS %@", fragment)
        XCTAssertTrue(
            app.staticTexts.matching(predicate).firstMatch.waitForExistence(timeout: 5),
            "Missing native container detail: \(fragment)"
        )
        print("RIN-50 native: \(fragment)")
    }

    private func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
