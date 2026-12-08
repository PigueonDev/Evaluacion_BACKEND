import Foundation

struct MobileCapabilities: Decodable, Sendable {
    let leer_tubo, publicar_tubo, filtrar_responsable, editar_tubo, reasignar_tubo: Bool
    let leer_actividades, registrar_actividades, editar_actividades, marcar_tareas: Bool
    let leer_evidencias, cargar_evidencias, revisar, indicadores_colectivos: Bool
}

struct CatalogEntry: Decodable, Hashable, Identifiable {
    let id: Int
    let nombre: String
    var delegacion: Int?
    var territorio: Int?
}

enum CommitmentState: String, CaseIterable, Identifiable, Codable {
    case ingresado, pendiente, proceso, realizado
    var id: String { rawValue }

    var title: String {
        switch self {
        case .ingresado: return "Ingresado"
        case .pendiente: return "Pendiente"
        case .proceso: return "En proceso"
        case .realizado: return "Realizado"
        }
    }
}

struct Commitment: Decodable, Identifiable {
    let id: Int
    let codigo: String?
    let delegacion, responsable: Int
    let origen, solicitante, territorio, descripcion: String
    let fecha_comprometida: String
    let estado: CommitmentState
    let activo: Bool
    let ambito, fecha_solicitud, observacion: String
    let area_apoyo: Int?

    var title: String { codigo.map { "\($0) · \(solicitante)" } ?? solicitante }
    var open: Bool { activo && estado != .realizado }
    var overdue: Bool { open && fecha_comprometida < CivilDate.string(Date()) }
}

struct CommitmentHistory: Decodable, Identifiable {
    let id: Int
    let estado_anterior, estado_nuevo, observacion, fecha: String
}

struct CommitmentInput: Encodable {
    var delegacion: Int?
    var responsable: Int?
    var origen = ""
    var solicitante = ""
    var territorio = ""
    var descripcion = ""
    var ambito = "externo"
    var fecha_comprometida = ""
    var observacion = ""
    var estado: CommitmentState?
    var observacion_cambio: String?
    var area_apoyo: Int?
}

struct AssignmentInput: Encodable { let responsable: Int; let motivo: String }

struct WorkItem: Decodable, Identifiable {
    let id, funcionario, periodo, item: Int
    let compromiso: Int?
    let fecha, descripcion, accion, solicitante, estado, estado_texto: String
    let funcionario_nombre, item_nombre, observacion_revision: String
    let tareas: [WorkTask]
    let motivos_sin_puntaje: [String]?
    let motivo_ingreso_tardio: String?

    var open: Bool { ["pendiente", "antecedentes"].contains(estado) }
}

struct WorkTask: Decodable, Identifiable {
    let id: Int
    let descripcion: String
    let realizada: Bool
}

struct WorkInput: Encodable {
    struct TaskInput: Encodable { let descripcion: String }
    var fecha = ""
    var periodo: Int?
    var item: Int?
    var funcionario: Int?
    var compromiso: Int?
    var solicitante = ""
    var descripcion = ""
    var accion = ""
    var telefono: String?
    var motivo_ingreso_tardio: String?
    var tareas: [TaskInput]?
}

struct MarkTask: Encodable { let realizada: Bool }

struct Evidence: Decodable, Identifiable {
    let id, actividad: Int
    let tarea: Int?
    let texto_tarea, estado, observacion, cargada_en, archivo: String
}

struct ReviewIndex: Decodable {
    struct Counts: Decodable { let pendientes: Int }
    let actividades: Counts?
    let evidencias: Counts?
}

struct ReviewItem: Decodable, Identifiable {
    let id: Int
    let situacion, estado: String
    let decisiones: [String]
    let url_detalle, url_revision: String?
    let fecha, cargada_en: String?
    let actividad: Int?
}

enum ReviewKind: String, CaseIterable, Identifiable {
    case actividades, evidencias
    var id: String { rawValue }
    var title: String { rawValue.capitalized }
}

struct ReviewInput: Encodable {
    let decision: String
    var observacion: String?
    var motivo: String?
}

struct Goal: Decodable, Identifiable {
    struct Item: Decodable { let nombre: String }
    let id: Int
    let item: Item
    let meta_ajustada, ponderador: APIDecimal
}

enum CivilDate {
    static func string(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "America/Santiago")
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter.string(from: date)
    }

    static func parse(_ date: String) -> Date? {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "America/Santiago")
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter.date(from: date)
    }
}
