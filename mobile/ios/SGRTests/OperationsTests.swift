import Foundation
import UIKit
import XCTest
@testable import SGR

private actor OperationalTransport: Transport {
    private(set) var requests: [URLRequest] = []

    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        requests.append(request)
        let url = try XCTUnwrap(request.url)
        let path = url.path
        let payload: String
        if path == "/api/yo" || path == "/api/yo/" {
            payload = #"{"usuario":"sintetico","nombre":"","perfil":"Administrativo","delegacion":null,"cargo":null,"es_administrador":false,"ve_datos_sensibles":false}"#
        } else if path.hasSuffix("/evidencias") || path.hasSuffix("/evidencias/") {
            payload = #"{"id":1,"actividad":2,"tarea":null,"texto_tarea":"Ensayo","estado":"pendiente","observacion":"","cargada_en":"2026-01-01T12:00:00Z","archivo":"/api/evidencias/1/archivo/"}"#
        } else {
            payload = #"{"id":2,"codigo":null,"delegacion":1,"responsable":2,"origen":"QA","solicitante":"QA","territorio":"QA","descripcion":"QA","fecha_comprometida":"2026-01-01","estado":"pendiente","activo":true,"ambito":"externo","fecha_solicitud":"2026-01-01","observacion":"","area_apoyo":null}"#
        }
        return (Data(payload.utf8), try XCTUnwrap(HTTPURLResponse(
            url: url, statusCode: 200, httpVersion: nil, headerFields: ["ETag": "\"sintetico\""]
        )))
    }
}

private struct OperationalStore: CredentialStore {
    func load() throws -> Tokens? { Tokens(access: "qa-access", refresh: "qa-refresh") }
    func save(_ tokens: Tokens) throws {}
    func clear() throws {}
}

final class OperationsTests: XCTestCase {
    func testETagAndStableMultipartRetry() async throws {
        let transport = OperationalTransport()
        let api = try APIClient(base: XCTUnwrap(URL(string: "https://sgr-qa.invalid")), transport: transport)
        let session = SessionRepository(api: api, store: OperationalStore())
        _ = try await session.restore()
        let (record, tag) = try await session.commitment(2)
        XCTAssertEqual(record.estado, .pendiente)
        _ = try await session.write("/api/compromisos/2/", method: .patch,
             payload: CommitmentInput(estado: .proceso), etag: tag, as: Commitment.self)
        let input = EvidenceUpload(task: "Ensayo", jpeg: Data([0xff, 0xd8, 0xff]))
        _ = try await session.sendEvidence(activity: 2, input)
        _ = try await session.sendEvidence(activity: 2, input)
        let sent = await transport.requests
        let update = try XCTUnwrap(sent.first { $0.httpMethod == "PATCH" })
        XCTAssertEqual(update.value(forHTTPHeaderField: "If-Match"), "\"sintetico\"")
        let uploads = Array(sent.suffix(2))
        XCTAssertTrue(uploads.allSatisfy { $0.value(forHTTPHeaderField: "Idempotency-Key") == input.id.uuidString })
        XCTAssertTrue(uploads.allSatisfy { $0.value(forHTTPHeaderField: "Authorization") == "Bearer qa-access" })
        for request in uploads {
            let body = try XCTUnwrap(request.httpBody)
            XCTAssertNotNil(body.range(of: input.jpeg))
            XCTAssertTrue(String(decoding: body, as: UTF8.self).contains("name=\"texto_tarea\""))
        }
    }

    @MainActor func testImageNormalizationAndInvalidContent() throws {
        XCTAssertThrowsError(try EvidenceImage.prepare(Data([0, 1, 2])))
        let image = UIGraphicsImageRenderer(size: CGSize(width: 120, height: 60)).pngData { context in
            UIColor.systemRed.setFill()
            context.fill(CGRect(x: 0, y: 0, width: 120, height: 60))
        }
        let output = try EvidenceImage.prepare(image)
        XCTAssertTrue(output.starts(with: [0xff, 0xd8]))
        XCTAssertLessThan(output.count, EvidenceUpload.maximumBytes)
        XCTAssertNotNil(UIImage(data: output))
    }
}
