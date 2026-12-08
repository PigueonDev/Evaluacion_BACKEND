import Foundation
import XCTest
@testable import SGR

private actor PanelRepository: MobileRepository {
    private var restorationCount = 0
    private let initialOffline: Bool
    private let personalFailure: APIError

    init(initialOffline: Bool = false, personalFailure: APIError = .denied) {
        self.initialOffline = initialOffline
        self.personalFailure = personalFailure
    }

    func signIn(_ login: Login) async throws -> Profile {
        Profile(usuario: "sintetico", nombre: "Ensayo", perfil: "Supervisor", es_administrador: false,
                delegacion: nil, cargo: nil, ve_datos_sensibles: false)
    }

    func restore() async throws -> Profile? {
        restorationCount += 1
        if initialOffline && restorationCount == 1 { throw APIError.offline }
        return try await signIn(Login(username: "sintetico", password: "ejemplo"))
    }

    func signOut() async throws {}

    func overview(period: Int?) async throws -> Dashboard {
        let json = #"{"ambito":"delegacion","periodo":{"id":1,"nombre":"QA","fecha_inicio":"2026-01-01","fecha_termino":"2026-03-31","estado":"abierto"},"promedio":null,"esperado":"50","semaforo":"sin_metas","colaboradores":1,"colaboradores_con_metas":0}"#
        return try JSONDecoder().decode(Dashboard.self, from: Data(json.utf8))
    }

    func personal(period: Int?) async throws -> Dashboard { throw personalFailure }

    func periods(next: String?) async throws -> Page<Period> {
        let first = Period(id: 1, nombre: "QA 1", fecha_inicio: "2026-01-01", fecha_termino: "2026-03-31", estado: "abierto")
        let second = Period(id: 2, nombre: "QA 2", fecha_inicio: "2026-04-01", fecha_termino: "2026-06-30", estado: "cerrado")
        return Page(total: 2, siguiente: next == nil ? "/api/periodos/?pagina=2" : nil,
                    anterior: nil, resultados: next == nil ? [first] : [first, second])
    }

    func notices(next: String?) async throws -> Page<Notice> {
        Page(total: 0, siguiente: nil, anterior: nil, resultados: [])
    }
}

final class AppModelTests: XCTestCase {
    @MainActor
    func testRecoverableRestoreKeepsRetryAvailable() async {
        let model = AppModel(repository: PanelRepository(initialOffline: true))
        await model.restore()
        XCTAssertNil(model.profile)
        XCTAssertTrue(model.canRetryRestore)
        await model.restore(retry: true)
        XCTAssertNotNil(model.profile)
        XCTAssertFalse(model.canRetryRestore)
        XCTAssertNil(model.error)
    }

    @MainActor
    func testSecondaryPermissionDoesNotDiscardCollectiveOrPeriods() async {
        for failure in [APIError.denied, .missing, .temporary] {
            let model = AppModel(repository: PanelRepository(personalFailure: failure))
            await model.restore()
            await model.loadDashboard()
            await model.loadPeriods()
            await model.loadPeriods(more: true)
            XCTAssertNotNil(model.dashboard)
            XCTAssertNil(model.personal)
            XCTAssertNil(model.dashboardError)
            XCTAssertEqual(model.personalError != nil, failure == .temporary)
            XCTAssertEqual(model.periods.map(\.id), [1, 2])
            XCTAssertNil(model.nextPeriod)
        }
    }
}
