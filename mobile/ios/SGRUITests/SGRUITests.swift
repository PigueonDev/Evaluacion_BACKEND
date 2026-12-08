import XCTest

final class SGRUITests: XCTestCase {
    @MainActor
    func testDemoValidationNavigationAndLogout() {
        let app = XCUIApplication()
        app.launchArguments = ["--demo"]
        app.launch()
        XCTAssertTrue(app.staticTexts["demo"].exists)
        let submit = app.buttons["login.submit"]
        XCTAssertFalse(submit.isEnabled)
        let user = app.textFields["login.username"]
        user.tap()
        user.typeText("demo")
        let password = app.secureTextFields["login.password"]
        password.tap()
        password.typeText("sintetica")
        submit.tap()
        XCTAssertTrue(app.navigationBars["Panel"].waitForExistence(timeout: 8))
        XCTAssertTrue(app.staticTexts["Configuración incompleta"].exists)
        app.tabBars.buttons["Avisos"].tap()
        XCTAssertTrue(app.staticTexts["No hay avisos para mostrar."].waitForExistence(timeout: 8))
        app.tabBars.buttons["Perfil"].tap()
        app.buttons["profile.logout"].tap()
        XCTAssertTrue(submit.waitForExistence(timeout: 8))
    }

    @MainActor
    func testDemoRefusesInvalidAccount() {
        let app = XCUIApplication()
        app.launchArguments = ["--demo"]
        app.launch()
        app.textFields["login.username"].tap()
        app.textFields["login.username"].typeText("otra")
        app.secureTextFields["login.password"].tap()
        app.secureTextFields["login.password"].typeText("sintetica")
        app.buttons["login.submit"].tap()
        XCTAssertTrue(app.staticTexts["sgr.error"].waitForExistence(timeout: 8))
    }
}
