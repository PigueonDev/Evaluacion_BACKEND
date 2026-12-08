#if DEBUG
import Foundation

actor DemoRepository: MobileRepository {
    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(type, from: Data(json.utf8))
    }

    func signIn(_ login: Login) async throws -> Profile {
        guard login.username == "demo" else { throw APIError.credentials }
        return try decode(Profile.self, #"{"usuario":"demo","nombre":"Cuenta sintética","perfil":"Administrativo","es_administrador":false,"delegacion":null,"cargo":null,"ve_datos_sensibles":false}"#)
    }

    func restore() async throws -> Profile? { nil }
    func signOut() async throws {}

    func overview(period: Int?) async throws -> Dashboard {
        try decode(Dashboard.self, #"{"periodo":{"id":1,"nombre":"Período sintético","fecha_inicio":"2026-01-01","fecha_termino":"2026-03-31","estado":"abierto"},"total":"65.25","esperado":"75","semaforo":"ambar","configuracion":"incompleta","suma_ponderadores":"85","items_faltantes":[]}"#)
    }

    func personal(period: Int?) async throws -> Dashboard { try await overview(period: period) }
    func periods(next: String?) async throws -> Page<Period> {
        try decode(Page<Period>.self, #"{"total":0,"siguiente":null,"anterior":null,"resultados":[]}"#)
    }
    func notices(next: String?) async throws -> Page<Notice> {
        try decode(Page<Notice>.self, #"{"total":0,"siguiente":null,"anterior":null,"resultados":[]}"#)
    }
}
#endif
