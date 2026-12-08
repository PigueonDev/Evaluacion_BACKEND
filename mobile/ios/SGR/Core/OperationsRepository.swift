import Foundation

protocol OperationsRepository {
    func operate(_ path: String, method: HTTPMethod, query: [URLQueryItem], body: Data?,
                 contentType: String, accept: String, etag: String?, key: UUID?) async throws -> HTTPResponse
}

extension OperationsRepository {
    func get<Value: Decodable>(_ path: String, _ asType: Value.Type = Value.self,
                               filters: [URLQueryItem] = []) async throws -> Value {
        try await operate(path, method: .get, query: filters, body: nil,
                          contentType: "application/json", accept: "application/json", etag: nil, key: nil).decode(asType)
    }

    func page<Value: Decodable>(_ route: String, next: String?,
                                filters: [URLQueryItem] = []) async throws -> Page<Value> {
        if let next {
            guard URLComponents(string: next)?.path == route else { throw APIError.unsafeURL }
        }
        return try await get(next ?? route, filters: next == nil ? filters : [])
    }

    func catalog(_ name: String, filters: [URLQueryItem] = []) async throws -> [CatalogEntry] {
        let route = "/api/catalogos/\(name)/"
        var next: String?
        var entries: [CatalogEntry] = []
        var visited = Set<String>()
        repeat {
            let page: Page<CatalogEntry> = try await self.page(route, next: next,
                filters: filters + [URLQueryItem(name: "tamano", value: "100")])
            entries += page.resultados
            next = page.siguiente
            if let next, !visited.insert(next).inserted { throw APIError.invalidResponse }
        } while next != nil
        return entries
    }

    func commitment(_ id: Int) async throws -> (Commitment, String) {
        let response = try await operate("/api/compromisos/\(id)/", method: .get, query: [], body: nil,
                                         contentType: "application/json", accept: "application/json", etag: nil, key: nil)
        guard let tag = response.etag, !tag.isEmpty else { throw APIError.invalidResponse }
        return try (response.decode(Commitment.self), tag)
    }

    func write<Payload: Encodable, Value: Decodable>(_ path: String, method: HTTPMethod = .post,
                 payload: Payload, etag: String? = nil, as type: Value.Type) async throws -> Value {
        try await operate(path, method: method, query: [], body: JSONEncoder().encode(payload),
                          contentType: "application/json", accept: "application/json", etag: etag, key: nil).decode(type)
    }

    func sendEvidence(activity: Int, _ upload: EvidenceUpload) async throws -> Evidence {
        var multipart = Multipart()
        multipart.text("texto_tarea", value: upload.task)
        multipart.jpeg(upload.jpeg)
        return try await operate("/api/actividades/\(activity)/evidencias/", method: .post,
            query: [], body: multipart.encoded, contentType: multipart.contentType,
            accept: "application/json", etag: nil, key: upload.id).decode(Evidence.self)
    }

    func photo(_ evidence: Evidence) async throws -> Data {
        guard URLComponents(string: evidence.archivo)?.path == "/api/evidencias/\(evidence.id)/archivo/" else {
            throw APIError.unsafeURL
        }
        let response = try await operate(evidence.archivo, method: .get, query: [], body: nil,
            contentType: "application/json", accept: "image/jpeg, image/png, image/webp", etag: nil, key: nil)
        guard let mime = response.metadata.mimeType,
              ["image/jpeg", "image/png", "image/webp"].contains(mime),
              response.data.count <= EvidenceUpload.maximumBytes else { throw APIError.unsupported }
        return response.data
    }
}

struct EvidenceUpload {
    static let maximumBytes = 5 * 1_024 * 1_024
    let id = UUID()
    let task: String
    let jpeg: Data
}

struct EmptyInput: Encodable {}
