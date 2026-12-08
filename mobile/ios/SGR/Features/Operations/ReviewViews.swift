import SwiftUI
import UIKit

struct ReviewCenter: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    @State private var index: ReviewIndex?
    @StateObject private var state = OperationState()

    var body: some View {
        List {
            OperationFeedback(state: state)
            if let index {
                ForEach(ReviewKind.allCases) { kind in
                    if let counts = kind == .actividades ? index.actividades : index.evidencias {
                        NavigationLink {
                            ReviewQueue(model: model, api: api, kind: kind)
                        } label: {
                            LabeledContent(kind.title, value: "\(counts.pendientes) pendientes")
                        }
                    }
                }
            }
            if state.error != nil { Button("Reintentar") { load() } }
        }
        .navigationTitle("Aprobaciones")
        .onAppear(perform: load)
        .onDisappear { state.cancel() }
    }

    private func load() { state.start(model) { index = try await api.get("/api/aprobaciones/") } }
}

struct ReviewQueue: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let kind: ReviewKind
    @State private var status: String?
    var body: some View {
        OperationList(model: model, api: api, path: "/api/aprobaciones/\(kind.rawValue)/",
                      filters: status.map { [.init(name: "situacion", value: $0)] } ?? [], label: kind.title) { (row: ReviewItem) in
            NavigationLink {
                ReviewDetail(model: model, api: api, kind: kind, row: row)
            } label: {
                VStack(alignment: .leading) {
                    Text(row.fecha ?? row.cargada_en ?? kind.title).font(.headline)
                    Text("\(row.estado.capitalized) · \(row.situacion.capitalized)")
                }
            }
        }
        .id(status)
        .toolbar {
            Menu("Filtrar") {
                Button("Pendientes") { status = nil }
                Button("Revisables") { status = "revisable" }
                Button("Bloqueadas") { status = "bloqueada" }
                Button("Revisadas") { status = "revisada" }
            }
        }
    }
}

struct ReviewDetail: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let kind: ReviewKind
    let row: ReviewItem
    @State private var work: WorkItem?
    @State private var evidence: Evidence?
    @State private var image: UIImage?
    @State private var reason = ""
    @State private var confirmed = false
    @StateObject private var state = OperationState()

    var body: some View {
        Form {
            OperationFeedback(state: state)
            if let work {
                Text(work.descripcion).font(.headline)
                Text(work.accion)
                LabeledContent("Titular", value: work.funcionario_nombre)
                LabeledContent("Ítem", value: work.item_nombre)
            }
            if let evidence {
                Text(evidence.texto_tarea).font(.headline)
                if let image {
                    Image(uiImage: image).resizable().scaledToFit().accessibilityLabel("Fotografía de evidencia")
                } else {
                    Button("Ver fotografía privada") {
                        state.start(model) {
                            let data = try await api.photo(evidence)
                            guard let decoded = UIImage(data: data) else { throw APIError.unsupported }
                            image = decoded
                        }
                    }
                    .disabled(state.busy)
                }
            }
            if confirmed {
                Label("Revisión registrada", systemImage: "checkmark.circle")
            } else if row.situacion == "revisable", revisionRouteIsValid {
                TextField("Observación", text: $reason, axis: .vertical)
                FieldFeedback(state: state, field: kind == .evidencias ? "motivo" : "observacion")
                ForEach(row.decisiones.filter { ["aprobar", "rechazar", "solicitar"].contains($0) }, id: \.self) { decision in
                    Button(label(decision)) { review(decision) }
                        .disabled(state.busy || (decision != "aprobar" && reason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty))
                }
            }
        }
        .navigationTitle("Revisión")
        .onAppear(perform: load)
        .onDisappear { state.cancel(); image = nil }
    }

    private var detailPath: String { "/api/\(kind.rawValue)/\(row.id)/" }
    private var revisionRouteIsValid: Bool { row.url_revision == detailPath + "revision/" }

    private func label(_ decision: String) -> String {
        switch decision {
        case "aprobar": return kind == .evidencias ? "Aprobar evidencia" : "Aprobar actividad"
        case "rechazar": return "Rechazar"
        default: return "Solicitar antecedentes"
        }
    }

    private func load() {
        guard row.url_detalle == detailPath else { return }
        state.start(model) {
            if kind == .evidencias { evidence = try await api.get(detailPath) }
            else { work = try await api.get(detailPath) }
        }
    }

    private func review(_ decision: String) {
        guard revisionRouteIsValid, let route = row.url_revision, row.decisiones.contains(decision) else { return }
        state.start(model) {
            if kind == .evidencias {
                evidence = try await api.write(route, payload: ReviewInput(decision: decision, motivo: reason), as: Evidence.self)
            } else {
                work = try await api.write(route, payload: ReviewInput(decision: decision, observacion: reason), as: WorkItem.self)
            }
            confirmed = true
            model.invalidateIndicators()
        }
    }
}

struct DelegationResult: Decodable, Identifiable {
    struct Delegation: Decodable, Identifiable { let id: Int; let nombre: String }
    let delegacion: Delegation?
    let promedio: APIDecimal?
    let semaforo: TrafficLight
    let periodo: Period
    var id: Int { delegacion?.id ?? 0 }
}

struct OperationalHome: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let capabilities: MobileCapabilities

    var body: some View {
        NavigationLink("Metas") {
            OperationList(model: model, api: api, path: "/api/metas/", label: "Metas") { (goal: Goal) in
                VStack(alignment: .leading) {
                    Text(goal.item.nombre).font(.headline)
                    LabeledContent("Meta ajustada", value: goal.meta_ajustada.value.formatted())
                    LabeledContent("Ponderador", value: goal.ponderador.percent)
                }
            }
        }
        if capabilities.indicadores_colectivos {
            NavigationLink("Indicadores por delegación") {
                OperationList(model: model, api: api, path: "/api/indicadores/delegaciones/", label: "Delegaciones") { (result: DelegationResult) in
                    NavigationLink {
                        IndicatorPeople(model: model, api: api, delegation: result.delegacion?.id)
                    } label: {
                        VStack(alignment: .leading) {
                            Text(result.delegacion?.nombre ?? "Municipio").font(.headline)
                            Text("\(result.promedio?.percent ?? "Sin metas") · \(result.semaforo.label)")
                        }
                    }
                }
            }
        }
        if capabilities.revisar {
            NavigationLink("Aprobaciones") { ReviewCenter(model: model, api: api) }
        }
    }
}

struct IndicatorPeople: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let delegation: Int?

    var body: some View {
        OperationList(model: model, api: api, path: "/api/catalogos/funcionarios/",
                      filters: delegation.map { [.init(name: "delegacion", value: String($0))] } ?? [],
                      label: "Funcionarios") { (person: CatalogEntry) in
            NavigationLink(person.nombre) { IndividualResult(model: model, api: api, id: person.id) }
        }
    }
}

struct IndividualResult: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let id: Int
    @State private var result: Dashboard.Personal?
    @StateObject private var state = OperationState()

    var body: some View {
        List {
            OperationFeedback(state: state)
            if let result {
                LabeledContent("Período", value: result.periodo.nombre)
                LabeledContent("Cumplimiento", value: result.total?.percent ?? "Sin metas")
                LabeledContent("Semáforo", value: result.semaforo.label)
                if result.configuracion == "incompleta" { Text("Configuración incompleta") }
            }
        }
        .navigationTitle("Cumplimiento")
        .onAppear {
            state.start(model) {
                let dashboard: Dashboard = try await api.get("/api/indicadores/funcionarios/\(id)/")
                if case .personal(let details) = dashboard { result = details }
            }
        }
        .onDisappear { state.cancel() }
    }
}
