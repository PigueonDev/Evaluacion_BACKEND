import Foundation
import XCTest

/// Runs only in the separate localhost HTTPS laboratory. Credentials belong to its disposable fixture.
final class LiveIntegrationTests: XCTestCase {
    private let server = URL(string: "https://127.0.0.1:18443")!
    private let password = "ios-qa-sintetica-local"

    @MainActor
    func testNativeRegistrationPhotoAndWebApproval() async throws {
        continueAfterFailure = false
        _ = try await request("/acceso/")
        let app = XCUIApplication()
        app.launchArguments = ["--ios-qa-foto"]
        app.launch()
        capture(app, "01-acceso-ios")
        try fill(app, "login.username", "ios-qa-funcionario")
        try fill(app, "login.password", password)
        try tap(app.buttons["login.submit"], app)
        let panelVisible = app.navigationBars["Panel"].waitForExistence(timeout: 25)
        capture(app, panelVisible ? "02-panel-inicial" : "02-error-al-ingresar")
        _ = try XCTUnwrap(panelVisible ? app.navigationBars["Panel"] : nil, "El panel autenticado debe estar visible.")
        try tap(app.tabBars.buttons["Tubo"], app)
        capture(app, "03-tubo")
        try tap(app.buttons["Nuevo"], app)
        try fill(app, "commitment.origin", "Recepción sintética")
        try fill(app, "Solicitante", "Organización de ensayo")
        try fill(app, "commitment.description", "Compromiso recorrido iOS")
        try fill(app, "commitment.territory", "Sector sintético iOS")
        capture(app, "04-registro-compromiso")
        try tap(app.buttons["Guardar compromiso"], app)
        let saved = app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH %@", "Guardado:")).firstMatch
        XCTAssertTrue(saved.waitForExistence(timeout: 15))
        try tap(app.buttons["Volver"], app)
        try tap(app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "Organización de ensayo")).firstMatch, app)
        try tap(app.buttons["Historial"], app)
        XCTAssertTrue(app.navigationBars["Historial"].waitForExistence(timeout: 10))
        capture(app, "05-historial")
        try tap(app.navigationBars.buttons["Compromiso"], app)
        try tap(app.buttons["Registrar actividad vinculada"], app)
        try tap(app.buttons["Ítem del cargo"], app)
        try tap(app.buttons["Ítem de integración"], app)
        try fill(app, "work.description", "Actividad recorrido iOS")
        try fill(app, "work.action", "Visita sintética")
        try fill(app, "work.phone", "000000000")
        try fill(app, "Tarea 1", "Registro sintético")
        try tap(app.buttons["Guardar actividad"], app)
        XCTAssertTrue(app.staticTexts["Actividad guardada"].waitForExistence(timeout: 15))
        try tap(app.buttons["Abrir actividad"], app)
        try tap(app.buttons["Marcar realizada"], app)
        capture(app, "06-actividad-y-tarea")
        try tap(app.buttons["Evidencias"], app)
        try tap(app.buttons["Adjuntar evidencia"], app)
        try fill(app, "Tarea que acredita la fotografía", "Registro sintético")
        try tap(app.buttons["Seleccionar fotografía sintética"], app)
        capture(app, "07-vista-previa")
        try tap(app.buttons["Confirmar envío"], app)
        try tap(app.buttons["Enviar evidencia"], app)
        XCTAssertTrue(app.staticTexts["Evidencia confirmada por el SGR"].waitForExistence(timeout: 15))
        capture(app, "08-evidencia-confirmada")
        try tap(app.buttons["Consultar evidencia"], app)
        try tap(app.buttons["Ver fotografía privada"], app)
        XCTAssertTrue(app.images["Fotografía de la evidencia"].waitForExistence(timeout: 15))
        capture(app, "09-fotografía-privada")

        let operatorToken = try await token("ios-qa-funcionario")
        let outsider = try await token("ios-qa-externo")
        let coordinator = try await token("ios-qa-coordinacion")
        let supervisor = try await token("ios-qa-delegado")
        let work = try await one("/api/actividades/?propias=true", bearer: operatorToken)
        let activity = try XCTUnwrap(work["id"] as? Int)
        let commitment = try XCTUnwrap(work["compromiso"] as? Int)
        let evidence = try await one("/api/actividades/\(activity)/evidencias/", bearer: operatorToken)
        let photo = try XCTUnwrap(evidence["id"] as? Int)
        let filePath = "/api/evidencias/\(photo)/archivo/"
        _ = try await request(filePath, bearer: outsider, expect: 404)
        _ = try await request(filePath, expect: 401)
        let expectedImage = try await request(filePath, bearer: supervisor)

        try await loginWeb("ios-qa-delegado")
        let commitmentPage = try await request("/servicios/agenda/\(commitment)/")
        XCTAssertTrue(String(decoding: commitmentPage, as: UTF8.self).contains("Compromiso recorrido iOS"))
        let evidencePage = try await request("/servicios/evidencias/")
        let evidenceHTML = String(decoding: evidencePage, as: UTF8.self)
        let match = try XCTUnwrap(evidenceHTML.range(of: #"/media/evidencias/[^"'\s<>]+"#, options: .regularExpression))
        let webImage = try await request(String(evidenceHTML[match]))
        XCTAssertEqual(webImage, expectedImage)
        try await postWeb("/servicios/evidencias/\(photo)/revisar/", from: "/servicios/evidencias/", fields: ["decision": "aprobar"])
        let beforeApproval = try await total("/api/indicadores/personales/", bearer: operatorToken)
        XCTAssertEqual(beforeApproval, 0)
        try await postWeb("/servicios/actividades/\(activity)/revisar/", from: "/servicios/aprobaciones/", fields: ["decision": "aprobar"])
        let operatorTotal = try await total("/api/indicadores/personales/", bearer: operatorToken)
        XCTAssertEqual(operatorTotal, 100)
        let identity = try XCTUnwrap(work["funcionario"] as? Int)
        let delegateTotal = try await total("/api/indicadores/funcionarios/\(identity)/", bearer: supervisor)
        let coordinatorTotal = try await total("/api/indicadores/funcionarios/\(identity)/", bearer: coordinator)
        XCTAssertEqual(delegateTotal, operatorTotal)
        XCTAssertEqual(coordinatorTotal, operatorTotal)
        _ = try await request("/api/actividades/\(activity)/revision/", bearer: supervisor,
                              json: ["decision": "aprobar"], expect: 400)
        let stable = try await total("/api/indicadores/personales/", bearer: operatorToken)
        XCTAssertEqual(stable, 100)

        try tap(app.tabBars.buttons["Panel"], app)
        app.swipeDown()
        let score = app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "100 %")).firstMatch
        XCTAssertTrue(score.waitForExistence(timeout: 15))
        capture(app, "10-cumplimiento-ios")
        try tap(app.tabBars.buttons["Perfil"], app)
        try tap(app.buttons["profile.logout"], app)
        XCTAssertTrue(app.buttons["login.submit"].waitForExistence(timeout: 10))
    }

    @MainActor
    private func tap(_ element: XCUIElement, _ app: XCUIApplication, file: StaticString = #filePath, line: UInt = #line) throws {
        for _ in 0..<4 where !element.isHittable { app.swipeUp() }
        let target = try XCTUnwrap(element.waitForExistence(timeout: 6) ? element : nil,
                                   "El control esperado no está visible.", file: file, line: line)
        target.tap()
    }

    @MainActor
    private func fill(_ app: XCUIApplication, _ label: String, _ text: String) throws {
        let candidates = [app.textFields[label], app.textViews[label], app.secureTextFields[label]]
        for _ in 0..<4 where !candidates.contains(where: { $0.exists }) { app.swipeUp() }
        let field = try XCTUnwrap(candidates.first(where: { $0.exists }), "No se encontró el campo: \(label)")
        try tap(field, app)
        field.typeText(text)
    }

    @MainActor
    private func capture(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func token(_ username: String) async throws -> String {
        let data = try await request("/api/token/", json: ["username": username, "password": password])
        return try XCTUnwrap(try object(data)["access"] as? String)
    }

    private func one(_ path: String, bearer: String) async throws -> [String: Any] {
        let data = try await request(path, bearer: bearer)
        let values = try XCTUnwrap(try object(data)["resultados"] as? [[String: Any]])
        XCTAssertEqual(values.count, 1)
        return try XCTUnwrap(values.first)
    }

    private func total(_ path: String, bearer: String) async throws -> Decimal? {
        let data = try await request(path, bearer: bearer)
        let raw = try XCTUnwrap(try object(data)["total"] as? String)
        return Decimal(string: raw, locale: Locale(identifier: "en_US_POSIX"))
    }

    private func object(_ data: Data) throws -> [String: Any] {
        try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
    }

    private func loginWeb(_ username: String) async throws {
        try await postWeb("/acceso/", from: "/acceso/", fields: ["username": username, "password": password])
    }

    private func postWeb(_ path: String, from: String, fields: [String: String]) async throws {
        let html = String(decoding: try await request(from), as: UTF8.self)
        let range = try XCTUnwrap(html.range(of: #"name="csrfmiddlewaretoken" value="[^"]+"#, options: .regularExpression))
        let token = try XCTUnwrap(html[range].split(separator: "\"").last)
        var form = fields
        form["csrfmiddlewaretoken"] = String(token)
        var components = URLComponents()
        components.queryItems = form.map { URLQueryItem(name: $0.key, value: $0.value) }
        var parcel = URLRequest(url: try url(path))
        parcel.httpMethod = "POST"
        parcel.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        parcel.setValue(try url(from).absoluteString, forHTTPHeaderField: "Referer")
        parcel.httpBody = Data((components.percentEncodedQuery ?? "").utf8)
        let (_, response) = try await URLSession.shared.data(for: parcel)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
    }

    private func request(_ path: String, bearer: String? = nil,
                         json: [String: String]? = nil, expect: Int = 200) async throws -> Data {
        var parcel = URLRequest(url: try url(path))
        if let bearer { parcel.setValue("Bearer \(bearer)", forHTTPHeaderField: "Authorization") }
        if let json {
            parcel.httpMethod = "POST"
            parcel.setValue("application/json", forHTTPHeaderField: "Content-Type")
            parcel.httpBody = try JSONSerialization.data(withJSONObject: json)
        }
        let (data, response) = try await URLSession.shared.data(for: parcel)
        let status = (response as? HTTPURLResponse)?.statusCode
        XCTAssertEqual(status, expect, path)
        guard status == expect else { throw URLError(.badServerResponse) }
        return data
    }

    private func url(_ path: String) throws -> URL {
        let target = try XCTUnwrap(URL(string: path, relativeTo: server)?.absoluteURL)
        guard target.host == server.host && target.scheme == server.scheme && target.port == server.port else {
            throw URLError(.unsupportedURL)
        }
        return target
    }
}
