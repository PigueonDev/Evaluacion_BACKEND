import Foundation

protocol MobileRepository {
    func signIn(_ login: Login) async throws -> Profile
    func restore() async throws -> Profile?
    func signOut() async throws
    func overview(period: Int?) async throws -> Dashboard
    func personal(period: Int?) async throws -> Dashboard
    func periods() async throws -> Page<Period>
    func notices(next: String?) async throws -> Page<Notice>
}

actor SessionRepository: MobileRepository {
    private let api: APIClient
    private let store: any CredentialStore
    private var tokens: Tokens?
    private var renewal: Task<Tokens, Error>?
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
            let pair = try response.decode(Tokens.self)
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
        if tokens == nil { tokens = try store.load() }
        guard tokens != nil else { return nil }
        return try await authorized("/api/yo/").decode(Profile.self)
    }

    func signOut() async throws {
        var refresh = tokens?.refresh
        if refresh == nil { refresh = try? store.load()?.refresh }
        try purge()
        if let refresh {
            _ = try? await api.send("/api/token/revocar/", method: .post,
                                    body: JSONEncoder().encode(Refresh(refresh: refresh)))
        }
    }

    func overview(period: Int?) async throws -> Dashboard {
        try await readDashboard("/api/indicadores/", period: period)
    }

    func personal(period: Int?) async throws -> Dashboard {
        try await readDashboard("/api/indicadores/personales/", period: period)
    }

    func periods() async throws -> Page<Period> {
        try await authorized("/api/periodos/").decode(Page<Period>.self)
    }

    func notices(next: String?) async throws -> Page<Notice> {
        let path = next ?? "/api/notificaciones/"
        let url = try api.resolve(path)
        guard URLComponents(url: url, resolvingAgainstBaseURL: false)?.path == "/api/notificaciones/" else {
            throw APIError.unsafeURL
        }
        return try await authorized(path).decode(Page<Notice>.self)
    }

    private func readDashboard(_ path: String, period: Int?) async throws -> Dashboard {
        let query = period.map { [URLQueryItem(name: "periodo", value: String($0))] } ?? []
        return try await authorized(path, query: query).decode(Dashboard.self)
    }

    private func authorized(_ path: String, query: [URLQueryItem] = []) async throws -> HTTPResponse {
        guard let original = tokens else { throw APIError.expired }
        let started = generation
        do {
            let response = try await api.send(path, query: query, token: original.access)
            try requireGeneration(started)
            return response
        } catch APIError.expired {
            try requireGeneration(started)
            let fresh = try await renew(rejected: original, generation: started)
            try requireGeneration(started)
            do {
                let response = try await api.send(path, query: query, token: fresh.access)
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
        if let renewal { return try await renewal.value }
        let task = Task { try await self.rotate(current, generation: started) }
        renewal = task
        return try await task.value
    }

    private func rotate(_ current: Tokens, generation started: Int) async throws -> Tokens {
        defer { if generation == started { renewal = nil } }
        do {
            let fresh = try await api.send("/api/token/renovar/", method: .post,
                                           body: JSONEncoder().encode(Refresh(refresh: current.refresh))).decode(Tokens.self)
            try requireGeneration(started)
            do { try store.save(fresh) }
            catch { try purge(); throw APIError.expired }
            tokens = fresh
            return fresh
        } catch let error as APIError {
            if generation == started && [.expired, .denied, .invalidResponse].contains(error) {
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
        renewal?.cancel()
        renewal = nil
        try store.clear()
    }
}
