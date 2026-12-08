import Foundation
import XCTest
@testable import SGR

private final class MemoryStore: CredentialStore {
    private let lock = NSLock()
    private var pair: Tokens?
    private let onClear: (() -> Void)?

    init(_ pair: Tokens? = nil, onClear: (() -> Void)? = nil) {
        self.pair = pair
        self.onClear = onClear
    }
    func load() throws -> Tokens? { lock.lock(); defer { lock.unlock() }; return pair }
    func save(_ tokens: Tokens) throws { lock.lock(); defer { lock.unlock() }; pair = tokens }
    func clear() throws {
        lock.lock()
        pair = nil
        lock.unlock()
        onClear?()
    }
}

private actor ScenarioTransport: Transport {
    private(set) var refreshes = 0
    private(set) var revocations = 0
    private(set) var calls = 0
    private(set) var encodedLogin: Data?
    private(set) var revokedRefresh: String?
    var onRefresh: (() async -> Void)?
    let profileStatus: Int
    let rejectLogin: Bool
    let rejectRefresh: Bool
    let rejectFresh: Bool
    let offlineRevoke: Bool

    init(rejectLogin: Bool = false, rejectRefresh: Bool = false, rejectFresh: Bool = false,
         offlineRevoke: Bool = false, profileStatus: Int = 200, onRefresh: (() async -> Void)? = nil) {
        self.rejectLogin = rejectLogin
        self.rejectRefresh = rejectRefresh
        self.rejectFresh = rejectFresh
        self.offlineRevoke = offlineRevoke
        self.profileStatus = profileStatus
        self.onRefresh = onRefresh
    }

    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        calls += 1
        let url = try XCTUnwrap(request.url)
        let path = URLComponents(url: url, resolvingAgainstBaseURL: false)?.path
        let token = request.value(forHTTPHeaderField: "Authorization")
        switch path {
        case "/api/token/":
            encodedLogin = request.httpBody
            return try http(url, rejectLogin ? 401 : 200, #"{"access":"a","refresh":"r","perfil":"Administrativo"}"#)
        case "/api/token/renovar/":
            refreshes += 1
            if let onRefresh { await onRefresh() }
            else { try await Task.sleep(nanoseconds: 35_000_000) }
            return try http(url, rejectRefresh ? 401 : 200, #"{"access":"b","refresh":"s"}"#)
        case "/api/token/revocar/":
            revocations += 1
            let body = try XCTUnwrap(request.httpBody)
            let fields = try JSONSerialization.jsonObject(with: body) as? [String: String]
            revokedRefresh = fields?["refresh"]
            if offlineRevoke { throw URLError(.notConnectedToInternet) }
            return try http(url, 200, "{}")
        case "/api/yo/":
            return try http(url, profileStatus, #"{"usuario":"demo","nombre":"Cuenta QA","perfil":"Supervisor","delegacion":null,"cargo":null,"es_administrador":false,"ve_datos_sensibles":false}"#)
        case "/api/notificaciones/", "/api/periodos/":
            return try http(url, 200, #"{"total":0,"siguiente":null,"anterior":null,"resultados":[]}"#)
        default:
            if token != "Bearer b" || rejectFresh { return try http(url, 401, "") }
            return try http(url, 200, #"{"ambito":"delegacion","periodo":{"id":1,"nombre":"QA","fecha_inicio":"2026-01-01","fecha_termino":"2026-03-31","estado":"abierto"},"promedio":null,"esperado":"65.25","semaforo":"sin_metas","colaboradores":1,"colaboradores_con_metas":0}"#)
        }
    }

    private func http(_ url: URL, _ status: Int, _ body: String) throws -> (Data, URLResponse) {
        (Data(body.utf8), try XCTUnwrap(HTTPURLResponse(url: url, statusCode: status, httpVersion: nil, headerFields: nil)))
    }
}

final class SessionTests: XCTestCase {
    private func make(_ transport: ScenarioTransport, _ store: MemoryStore) throws -> SessionRepository {
        let url = try XCTUnwrap(URL(string: "https://sgr-test.invalid"))
        return SessionRepository(api: try APIClient(base: url, transport: transport), store: store)
    }

    func testLoginRequestAndProfileRestore() async throws {
        let transport = ScenarioTransport()
        let store = MemoryStore()
        let session = try make(transport, store)
        let profile = try await session.signIn(Login(username: "demo", password: "sintetica"))
        let bytes = await transport.encodedLogin
        let request = try JSONSerialization.jsonObject(with: XCTUnwrap(bytes)) as? [String: String]
        XCTAssertEqual(request, ["username": "demo", "password": "sintetica"])
        XCTAssertNil(profile.delegacion)
        XCTAssertFalse(profile.es_administrador)
        XCTAssertEqual(try store.load(), Tokens(access: "a", refresh: "r"))
        let restored = try await make(transport, store).restore()
        XCTAssertEqual(restored?.usuario, "demo")
    }

    func testInvalidCredentialsAreTyped() async throws {
        let store = MemoryStore()
        let session = try make(ScenarioTransport(rejectLogin: true), store)
        do {
            _ = try await session.signIn(Login(username: "demo", password: "incorrecta"))
            XCTFail("Se aceptó una autenticación rechazada")
        } catch { XCTAssertEqual(error as? APIError, .credentials) }
        XCTAssertNil(try store.load())
    }

    func testSimultaneous401RotateExactlyOnceAndPreserveOfficialValues() async throws {
        let transport = ScenarioTransport()
        let store = MemoryStore(Tokens(access: "a", refresh: "r"))
        let session = try make(transport, store)
        _ = try await session.restore()
        async let first = session.overview(period: nil)
        async let second = session.overview(period: 1)
        let (one, _) = try await (first, second)
        guard case .collective(let detail) = one else { return XCTFail("Respuesta colectiva esperada") }
        XCTAssertNil(detail.promedio)
        XCTAssertEqual(detail.esperado.value, Decimal(string: "65.25"))
        XCTAssertEqual(detail.semaforo.label, "Sin metas")
        let count = await transport.refreshes
        XCTAssertEqual(count, 1)
        XCTAssertEqual(try store.load(), Tokens(access: "b", refresh: "s"))
    }

    func testRejectedRefreshAndSecond401DoNotLoop() async throws {
        for rejectsRefresh in [true, false] {
            let transport = ScenarioTransport(rejectRefresh: rejectsRefresh, rejectFresh: true)
            let store = MemoryStore(Tokens(access: "a", refresh: "r"))
            let session = try make(transport, store)
            _ = try await session.restore()
            do {
                _ = try await session.overview(period: nil)
                XCTFail("Se aceptó una sesión vencida")
            } catch { XCTAssertEqual(error as? APIError, .expired) }
            let count = await transport.refreshes
            XCTAssertEqual(count, 1)
            XCTAssertNil(try store.load())
        }
    }

    func testLogoutRemovesCredentialsEvenWithoutNetwork() async throws {
        let transport = ScenarioTransport(offlineRevoke: true)
        let store = MemoryStore(Tokens(access: "a", refresh: "r"))
        let session = try make(transport, store)
        try await session.signOut()
        let count = await transport.revocations
        XCTAssertEqual(count, 1)
        XCTAssertNil(try store.load())
        let restored = try await session.restore()
        XCTAssertNil(restored)
    }

    func testLogoutRevokesRefreshReturnedByInFlightRotation() async throws {
        let started = expectation(description: "La renovación entró al transporte")
        let cleared = expectation(description: "Keychain se limpió antes de recibir la renovación")
        let (resume, continuation) = AsyncStream<Void>.makeStream()
        defer { continuation.finish() }
        let transport = ScenarioTransport(onRefresh: {
            started.fulfill()
            for await _ in resume { break }
        })
        let store = MemoryStore(Tokens(access: "a", refresh: "r"), onClear: { cleared.fulfill() })
        let session = try make(transport, store)
        _ = try await session.restore()
        let pending = Task { try await session.overview(period: nil) }
        await fulfillment(of: [started], timeout: 5)
        let logout = Task { try await session.signOut() }
        await fulfillment(of: [cleared], timeout: 5)
        XCTAssertNil(try store.load())
        continuation.yield(())
        continuation.finish()
        try await logout.value
        do {
            _ = try await pending.value
            XCTFail("La solicitud revivió una sesión cerrada")
        } catch { XCTAssertTrue(error is CancellationError) }
        let revoked = await transport.revokedRefresh
        XCTAssertEqual(revoked, "s")
        XCTAssertNil(try store.load())
    }

    func testDeniedProfileClearsRestoredCredentials() async throws {
        let store = MemoryStore(Tokens(access: "a", refresh: "r"))
        let session = try make(ScenarioTransport(profileStatus: 403), store)
        do {
            _ = try await session.restore()
            XCTFail("Se restauró una cuenta sin acceso")
        } catch { XCTAssertEqual(error as? APIError, .expired) }
        XCTAssertNil(try store.load())
    }

    func testPaginationDoesNotForwardTokensToAnotherOrigin() async throws {
        let transport = ScenarioTransport()
        let session = try make(transport, MemoryStore(Tokens(access: "a", refresh: "r")))
        _ = try await session.restore()
        let page = try await session.notices(next: "https://sgr-test.invalid/api/notificaciones/?pagina=2")
        XCTAssertNil(page.siguiente)
        let periods = try await session.periods(next: "/api/periodos/?pagina=2")
        XCTAssertEqual(periods.total, 0)
        let count = await transport.calls
        for url in ["https://ajeno.invalid/api/notificaciones/", "/api/token/", "https://sgr-test.invalid:444/api/notificaciones/"] {
            do {
                _ = try await session.notices(next: url)
                XCTFail("Destino no autorizado")
            } catch { XCTAssertEqual(error as? APIError, .unsafeURL) }
        }
        do {
            _ = try await session.periods(next: "/api/notificaciones/")
            XCTFail("Se siguió un enlace de otro recurso")
        } catch { XCTAssertEqual(error as? APIError, .unsafeURL) }
        let finalCount = await transport.calls
        XCTAssertEqual(finalCount, count)
    }
}
