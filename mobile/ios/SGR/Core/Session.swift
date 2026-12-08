import Foundation

protocol MobileRepository {
    func signIn(_ login: Login) async throws -> Profile
    func restore() async throws -> Profile?
    func signOut() async throws
    func overview(period: Int?) async throws -> Dashboard
    func personal(period: Int?) async throws -> Dashboard
    func periods(next: String?) async throws -> Page<Period>
    func notices(next: String?) async throws -> Page<Notice>
}

actor SessionRepository: MobileRepository, OperationsRepository {
    private let api: APIClient
    private let store: any CredentialStore
    private var tokens: Tokens?
    private struct Renewal {
        let exchange: Task<Tokens, Error>
        let apply: Task<Tokens, Error>
    }

    private var renewal: Renewal?
    private var mayRestoreFromDisk = true
    private var generation = 0

    init(api: APIClient, store: any CredentialStore) {
        self.api = api
        self.store = store
    }

    func signIn(_ login: Login) async throws -> Profile {
        try purge()
        let started = generation
        do {
            let response = try await api.send("/api/token/", method: .post, body: JSONEncoder().encode(login))
            let pair = try response.decode(Tokens.self).validated()
            let profile = try await api.send("/api/yo/", token: pair.access).decode(Profile.self)
            try requireGeneration(started)
            try store.save(pair)
            tokens = pair
            return profile
        } catch APIError.expired {
            throw APIError.credentials
        }
    }

    func restore() async throws -> Profile? {
        if tokens == nil && mayRestoreFromDisk { tokens = try store.load() }
        guard tokens != nil else { return nil }
        let started = generation
        do {
            return try await authorized("/api/yo/").decode(Profile.self)
        } catch APIError.denied {
            try requireGeneration(started)
            try purge()
            throw APIError.expired
        }
    }

    func signOut() async throws {
        var refresh = tokens?.refresh
        if refresh == nil { refresh = try? store.load()?.refresh }
        let exchange = renewal?.exchange
        let localCleanup = Result { try purge() }
        // SimpleJWT blacklists the previous refresh during rotation. If the exchange
        // already reached the server, revoke the new refresh without saving it.
        if let exchange, let fresh = try? await exchange.value { refresh = fresh.refresh }
        if let refresh {
            _ = try? await api.send("/api/token/revocar/", method: .post,
                                    body: JSONEncoder().encode(Refresh(refresh: refresh)))
        }
        try localCleanup.get()
    }

    func overview(period: Int?) async throws -> Dashboard {
        try await readDashboard("/api/indicadores/", period: period)
    }

    func personal(period: Int?) async throws -> Dashboard {
        try await readDashboard("/api/indicadores/personales/", period: period)
    }

    func periods(next: String?) async throws -> Page<Period> {
        try await page("/api/periodos/", next: next, as: Period.self)
    }

    func notices(next: String?) async throws -> Page<Notice> {
        try await page("/api/notificaciones/", next: next, as: Notice.self)
    }

    private func page<Item: Decodable>(_ route: String, next: String?, as item: Item.Type) async throws -> Page<Item> {
        let path = next ?? route
        let url = try api.resolve(path)
        guard URLComponents(url: url, resolvingAgainstBaseURL: false)?.path == route else {
            throw APIError.unsafeURL
        }
        return try await authorized(path).decode(Page<Item>.self)
    }

    private func readDashboard(_ path: String, period: Int?) async throws -> Dashboard {
        let query = period.map { [URLQueryItem(name: "periodo", value: String($0))] } ?? []
        return try await authorized(path, query: query).decode(Dashboard.self)
    }

    func operate(_ path: String, method: HTTPMethod, query: [URLQueryItem], body: Data?,
                 contentType: String, accept: String, etag: String?, key: UUID?) async throws -> HTTPResponse {
        try await authorized(path, method: method, query: query, body: body,
                             contentType: contentType, accept: accept, etag: etag, key: key)
    }

    private func authorized(_ path: String, method: HTTPMethod = .get, query: [URLQueryItem] = [],
                            body: Data? = nil, contentType: String = "application/json",
                            accept: String = "application/json", etag: String? = nil, key: UUID? = nil) async throws -> HTTPResponse {
        guard let original = tokens else { throw APIError.expired }
        let started = generation
        do {
            let response = try await api.send(path, method: method, query: query, token: original.access, body: body, contentType: contentType, accept: accept, ifMatch: etag, idempotencyKey: key)
            try requireGeneration(started)
            return response
        } catch APIError.expired {
            try requireGeneration(started)
            let fresh = try await renew(rejected: original, generation: started)
            try requireGeneration(started)
            do {
                let response = try await api.send(path, method: method, query: query, token: fresh.access, body: body, contentType: contentType, accept: accept, ifMatch: etag, idempotencyKey: key)
                try requireGeneration(started)
                return response
            } catch APIError.expired {
                if generation == started && tokens == fresh { try purge() }
                throw APIError.expired
            }
        }
    }

    private func renew(rejected: Tokens, generation started: Int) async throws -> Tokens {
        guard let current = tokens else { throw APIError.expired }
        if current != rejected { return current }
        if let renewal { return try await renewal.apply.value }
        let exchange = Task { [api] in
            try await api.send("/api/token/renovar/", method: .post,
                               body: JSONEncoder().encode(Refresh(refresh: current.refresh)))
                .decode(Tokens.self).validated()
        }
        let apply = Task { try await self.rotate(exchange, generation: started) }
        renewal = Renewal(exchange: exchange, apply: apply)
        return try await apply.value
    }

    private func rotate(_ exchange: Task<Tokens, Error>, generation started: Int) async throws -> Tokens {
        defer { if generation == started { renewal = nil } }
        do {
            let fresh = try await exchange.value
            try requireGeneration(started)
            do { try store.save(fresh) }
            catch { try purge(); throw APIError.expired }
            tokens = fresh
            return fresh
        } catch let error as APIError {
            if generation == started && [.expired, .denied, .invalidRequest, .invalidResponse].contains(error) {
                try purge()
                throw APIError.expired
            }
            throw error
        }
    }

    private func requireGeneration(_ started: Int) throws {
        try Task.checkCancellation()
        guard generation == started else { throw CancellationError() }
    }

    private func purge() throws {
        generation += 1
        tokens = nil
        mayRestoreFromDisk = false
        renewal?.apply.cancel()
        renewal = nil
        try store.clear()
    }
}
