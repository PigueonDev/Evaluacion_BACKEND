import Foundation

struct Login: Encodable {
    let username: String
    let password: String
}

struct Refresh: Encodable {
    let refresh: String
}

struct Tokens: Codable, Equatable, Sendable {
    let access: String
    let refresh: String

    func validated() throws -> Tokens {
        guard [access, refresh].allSatisfy({ !$0.isEmpty && !$0.unicodeScalars.contains(where: {
            CharacterSet.whitespacesAndNewlines.union(.controlCharacters).contains($0)
        }) }) else { throw APIError.invalidResponse }
        return self
    }
}

struct Profile: Decodable, Sendable {
    let usuario: String
    let nombre: String
    let perfil: String
    let es_administrador: Bool
    let delegacion: String?
    let cargo: String?
    let ve_datos_sensibles: Bool
    private(set) var capacidades: MobileCapabilities?
    private(set) var funcionario_id: Int?
    private(set) var delegacion_id: Int?

    // The API resolves permissions. Profile labels alone grant no action.
    var displayName: String { nombre.isEmpty ? usuario : nombre }
}

struct Page<Item: Decodable>: Decodable {
    let total: Int
    let siguiente: String?
    let anterior: String?
    let resultados: [Item]
}

struct APIDecimal: Decodable, Equatable {
    let value: Decimal

    init(from decoder: Decoder) throws {
        let field = try decoder.singleValueContainer()
        if let raw = try? field.decode(String.self) {
            guard raw.range(of: #"^-?[0-9]+(?:\.[0-9]+)?$"#, options: .regularExpression) != nil,
                  let number = Decimal(string: raw, locale: Locale(identifier: "en_US_POSIX")) else {
                throw DecodingError.dataCorruptedError(in: field, debugDescription: "Decimal inválido")
            }
            value = number
        } else {
            value = try field.decode(Decimal.self)
        }
    }

    var percent: String { value.formatted(.number.locale(Locale(identifier: "es_CL"))) + " %" }
}

struct Period: Decodable, Identifiable {
    let id: Int
    let nombre: String
    let fecha_inicio: String
    let fecha_termino: String
    let estado: String
}

struct TrafficLight: Decodable, Equatable {
    let rawValue: String

    init(from decoder: Decoder) throws {
        rawValue = try decoder.singleValueContainer().decode(String.self)
    }

    var label: String {
        switch rawValue {
        case "verde": return "Verde"
        case "ambar": return "Ámbar"
        case "rojo": return "Rojo"
        case "sin_metas": return "Sin metas"
        default: return "Estado no reconocido"
        }
    }
}

enum Dashboard: Decodable {
    case personal(Personal)
    case collective(Collective)

    struct Personal: Decodable {
        let periodo: Period
        let total: APIDecimal?
        let esperado: APIDecimal
        let semaforo: TrafficLight
        let configuracion: String
        let suma_ponderadores: APIDecimal?
        let items_faltantes: [String]
    }

    struct Collective: Decodable {
        let periodo: Period
        let ambito: String
        let promedio: APIDecimal?
        let esperado: APIDecimal
        let semaforo: TrafficLight
        let colaboradores: Int
        let colaboradores_con_metas: Int
    }

    private enum Keys: String, CodingKey { case ambito }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Keys.self)
        if container.contains(.ambito) {
            self = .collective(try Collective(from: decoder))
        } else {
            self = .personal(try Personal(from: decoder))
        }
    }
}

struct Notice: Decodable, Hashable, Identifiable {
    let tipo: String
    let recurso: String
    let recurso_id: Int
    let url: String
    let titulo: String
    let fecha: String
    let periodo: Int?
    let estado: String?
    let semaforo: String?

    var id: String { "\(tipo):\(recurso):\(recurso_id):\(periodo ?? 0)" }
}
