import Foundation
import XCTest
@testable import SGR

private final class StubProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let url = request.url, let status = Int(url.lastPathComponent),
              let response = HTTPURLResponse(url: url, statusCode: status, httpVersion: nil,
                                             headerFields: ["Content-Type": "text/html", "Retry-After": "2"]) else {
            client?.urlProtocol(self, didFailWithError: URLError(.badServerResponse))
            return
        }
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data("<html>Respuesta sintética</html>".utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

private struct TestTransport: Transport {
    let session: URLSession
    func data(for request: URLRequest) async throws -> (Data, URLResponse) { try await session.data(for: request) }
}

private struct CancelledTransport: Transport {
    func data(for request: URLRequest) async throws -> (Data, URLResponse) { throw URLError(.cancelled) }
}

final class NetworkTests: XCTestCase {
    func testNonJSONStatuses() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubProtocol.self]
        let session = URLSession(configuration: config, delegate: BlockRedirects(), delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        let api = try APIClient(base: XCTUnwrap(URL(string: "https://sgr-test.invalid")), transport: TestTransport(session: session))
        let cases: [(Int, APIError)] = [(400, .invalidRequest), (403, .denied), (404, .missing), (409, .conflict), (413, .tooLarge),
                                         (415, .unsupported), (429, .limited("2")), (503, .temporary)]
        for (status, expected) in cases {
            do { _ = try await api.send("/api/qa/\(status)"); XCTFail("Estado inesperado") }
            catch { XCTAssertEqual(error as? APIError, expected) }
        }
    }

    func testURLValidationAndCancellation() async throws {
        let api = try APIClient(base: XCTUnwrap(URL(string: "https://sgr-test.invalid")), transport: CancelledTransport())
        for path in ["http://sgr-test.invalid/api/yo/", "//ajeno.invalid/api/yo/", "/static/img/", "/api/%2e%2e/otro"] {
            XCTAssertThrowsError(try api.resolve(path))
        }
        do { _ = try await api.send("/api/yo/"); XCTFail("Solicitud no cancelada") }
        catch { XCTAssertTrue(error is CancellationError) }
    }

    func testJWTRejectsMissingOrWhitespaceCredentials() throws {
        for json in [#"{"access":"","refresh":"r"}"#, #"{"access":"a","refresh":"r r"}"#, #"{"access":"a"}"#] {
            XCTAssertThrowsError(try JSONDecoder().decode(Tokens.self, from: Data(json.utf8)).validated())
        }
    }

    func testOptionalPageAndPersonalConfiguration() throws {
        let json = #"{"total":1,"siguiente":null,"anterior":null,"resultados":[{"id":1,"nombre":"QA","fecha_inicio":"2026-01-01","fecha_termino":"2026-03-31","estado":"cerrado"}]}"#
        let page = try JSONDecoder().decode(Page<Period>.self, from: Data(json.utf8))
        XCTAssertNil(page.anterior)
        XCTAssertNil(page.siguiente)
        XCTAssertEqual(page.resultados.first?.fecha_termino, "2026-03-31")
        let jsonPanel = #"{"periodo":{"id":1,"nombre":"QA","fecha_inicio":"2026-01-01","fecha_termino":"2026-03-31","estado":"cerrado"},"total":null,"esperado":"50.0125","semaforo":"sin_metas","configuracion":"sin_metas","suma_ponderadores":null,"items_faltantes":[]}"#
        guard case .personal(let personal) = try JSONDecoder().decode(Dashboard.self, from: Data(jsonPanel.utf8))
        else { return XCTFail("Indicador personal esperado") }
        XCTAssertNil(personal.total)
        XCTAssertNil(personal.suma_ponderadores)
        XCTAssertEqual(personal.esperado.value, Decimal(string: "50.0125"))
        XCTAssertEqual(personal.semaforo.label, "Sin metas")
    }
}
