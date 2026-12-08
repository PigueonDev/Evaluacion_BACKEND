import Foundation

enum APIError: Error, Equatable, LocalizedError {
    case configuration, unsafeURL, invalidRequest, fieldValidation([String]), credentials, expired, denied, missing, conflict
    case tooLarge, unsupported, limited(String?), offline, temporary, unexpected, invalidResponse
    case cameraUnavailable, cameraDenied

    var errorDescription: String? {
        switch self {
        case .configuration: return "Configura la URL HTTPS del entorno seleccionado."
        case .invalidRequest, .fieldValidation: return "El servidor rechazó la solicitud. Revisa los campos y las reglas del registro."
        case .unsafeURL: return "La dirección no pertenece al servidor autorizado."
        case .credentials: return "Revisa tu usuario y contraseña."
        case .expired: return "Tu sesión expiró. Inicia sesión nuevamente."
        case .denied: return "Tu perfil no tiene acceso a este recurso."
        case .missing: return "El recurso no está disponible."
        case .conflict: return "El registro cambió. Actualiza antes de volver a intentar."
        case .cameraUnavailable: return "La cámara no está disponible. Puedes elegir una foto de la galería."
        case .cameraDenied: return "El permiso de cámara está desactivado. Puedes habilitarlo en Ajustes o usar la galería."
        case .tooLarge: return "El archivo supera el tamaño permitido."
        case .unsupported: return "Formato de contenido incompatible."
        case .limited: return "Demasiadas solicitudes. Espera antes de volver a intentar."
        case .offline: return "Estás sin conexión."
        case .temporary: return "El servicio está temporalmente indisponible."
        case .unexpected, .invalidResponse: return "El servidor devolvió una respuesta inesperada."
        }
    }
}

enum HTTPMethod: String { case get = "GET", post = "POST", put = "PUT", patch = "PATCH", delete = "DELETE" }

struct HTTPResponse {
    let data: Data
    let metadata: HTTPURLResponse
    var etag: String? { metadata.value(forHTTPHeaderField: "ETag") }

    func decode<T: Decodable>(_ type: T.Type) throws -> T {
        do { return try JSONDecoder().decode(type, from: data) }
        catch { throw APIError.invalidResponse }
    }
}

struct Multipart {
    let boundary = UUID().uuidString
    private(set) var data = Data()

    mutating func text(_ name: String, value: String) {
        data.append(Data("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(name)\"\r\n\r\n\(value)\r\n".utf8))
    }

    // Fixed field and filename avoid propagating personal filenames or header characters.
    mutating func jpeg(_ bytes: Data) {
        data.append(Data("--\(boundary)\r\nContent-Disposition: form-data; name=\"archivo\"; filename=\"captura.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n".utf8))
        data.append(bytes)
        data.append(Data("\r\n".utf8))
    }

    var encoded: Data { data + Data("--\(boundary)--\r\n".utf8) }
    var contentType: String { "multipart/form-data; boundary=\(boundary)" }
}

final class BlockRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

protocol Transport {
    func data(for request: URLRequest) async throws -> (Data, URLResponse)
}

struct SessionTransport: Transport {
    let session: URLSession

    init() {
        let config = URLSessionConfiguration.ephemeral
        config.urlCache = nil
        config.httpCookieStorage = nil
        config.urlCredentialStorage = nil
        config.requestCachePolicy = .reloadIgnoringLocalCacheData
        config.timeoutIntervalForRequest = 15
        config.timeoutIntervalForResource = 35
        session = URLSession(configuration: config, delegate: BlockRedirects(), delegateQueue: nil)
    }

    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        try await session.data(for: request)
    }
}

struct APIClient {
    let base: URL
    let transport: any Transport
    var originID: String { "\(base.host?.lowercased() ?? ""):\(base.port ?? 443)" }

    init(base: URL, transport: any Transport) throws {
        guard base.scheme?.lowercased() == "https", base.host != nil,
              base.user == nil, base.password == nil, base.query == nil, base.fragment == nil,
              base.path.isEmpty || base.path == "/" else { throw APIError.configuration }
        self.base = base
        self.transport = transport
    }

    func resolve(_ path: String, query: [URLQueryItem] = []) throws -> URL {
        guard let target = URL(string: path, relativeTo: base)?.absoluteURL,
              var parts = URLComponents(url: target, resolvingAgainstBaseURL: false),
              parts.scheme?.lowercased() == "https",
              parts.host?.lowercased() == base.host?.lowercased(),
              (parts.port ?? 443) == (base.port ?? 443),
              parts.user == nil, parts.password == nil, parts.fragment == nil,
              parts.path.hasPrefix("/api/"),
              !parts.path.contains("\\"),
              !parts.path.split(separator: "/").contains(where: { $0 == ".." || $0 == "." }) else {
            throw APIError.unsafeURL
        }
        if !query.isEmpty { parts.queryItems = (parts.queryItems ?? []) + query }
        guard let url = parts.url else { throw APIError.unsafeURL }
        return url
    }

    func send(_ path: String, method: HTTPMethod = .get, query: [URLQueryItem] = [],
              token: String? = nil, body: Data? = nil, contentType: String = "application/json",
              accept: String = "application/json", ifMatch: String? = nil,
              idempotencyKey: UUID? = nil) async throws -> HTTPResponse {
        try Task.checkCancellation()
        let url = try resolve(path, query: query)
        var request = URLRequest(url: url)
        request.httpMethod = method.rawValue
        request.httpBody = body
        request.setValue(accept, forHTTPHeaderField: "Accept")
        if body != nil { request.setValue(contentType, forHTTPHeaderField: "Content-Type") }
        if let token { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let ifMatch { request.setValue(ifMatch, forHTTPHeaderField: "If-Match") }
        if let idempotencyKey { request.setValue(idempotencyKey.uuidString, forHTTPHeaderField: "Idempotency-Key") }

        do {
            let (bytes, response) = try await transport.data(for: request)
            try Task.checkCancellation()
            guard let http = response as? HTTPURLResponse else { throw APIError.invalidResponse }
            switch http.statusCode {
            case 200..<300: return HTTPResponse(data: bytes, metadata: http)
            case 300..<400: throw APIError.unsafeURL
            case 400:
                if let fields = try? JSONDecoder().decode(ValidationEnvelope.self, from: bytes).error.detalle,
                   !fields.isEmpty { throw APIError.fieldValidation(Array(fields.keys).sorted()) }
                throw APIError.invalidRequest
            case 401: throw APIError.expired
            case 403: throw APIError.denied
            case 404: throw APIError.missing
            case 409, 412: throw APIError.conflict
            case 413: throw APIError.tooLarge
            case 415: throw APIError.unsupported
            case 429: throw APIError.limited(http.value(forHTTPHeaderField: "Retry-After"))
            case 500..<600: throw APIError.temporary
            default: throw APIError.unexpected
            }
        } catch let error as URLError {
            switch error.code {
            case .cancelled: throw CancellationError()
            case .notConnectedToInternet, .networkConnectionLost: throw APIError.offline
            default: throw APIError.temporary
            }
        }
    }
}


private struct ValidationEnvelope: Decodable {
    struct Detail: Decodable {
        let detalle: [String: Field]
    }

    // Read field names and discard values before presenting errors to the user.
    struct Field: Decodable {
        init(from decoder: Decoder) throws {}
    }

    let error: Detail
}
