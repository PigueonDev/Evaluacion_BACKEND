import SwiftUI

struct WorkList: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    let capabilities: MobileCapabilities
    var link: Commitment?

    var body: some View {
        OperationList(model: model, api: api,
                      path: link.map { "/api/compromisos/\($0.id)/actividades/" } ?? "/api/actividades/",
                      filters: link == nil && profile.funcionario_id != nil ? [.init(name: "propias", value: "true")] : [],
                      label: link == nil ? "Actividades" : "Actividades vinculadas") { (work: WorkItem) in
            NavigationLink {
                WorkDetail(model: model, api: api, profile: profile, capabilities: capabilities, id: work.id)
            } label: {
                VStack(alignment: .leading) {
                    Text(work.descripcion).font(.headline)
                    Text("\(work.estado_texto) · \(work.fecha)")
                }
            }
        }
        .toolbar {
            if capabilities.registrar_actividades && (link?.open ?? true) {
                ToolbarItem(placement: .navigationBarTrailing) {
                    NavigationLink {
                        WorkEditor(model: model, api: api, profile: profile, capabilities: capabilities, link: link)
                    } label: { Label("Registrar actividad", systemImage: "plus") }
                }
            }
        }
    }
}

struct WorkDetail: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    let capabilities: MobileCapabilities
    let id: Int
    @State private var work: WorkItem?
    @StateObject private var state = OperationState()

    var body: some View {
        List {
            OperationFeedback(state: state)
            if state.error != nil { Button("Actualizar actividad", action: load) }
            if let work {
                let owns = profile.es_administrador || profile.funcionario_id == work.funcionario
                Section(work.estado_texto) {
                    Text(work.descripcion).font(.headline)
                    Text(work.accion)
                    LabeledContent("Fecha", value: work.fecha)
                    LabeledContent("Ítem", value: work.item_nombre)
                    if !work.observacion_revision.isEmpty {
                        LabeledContent("Observación de revisión", value: work.observacion_revision)
                    }
                    if let reasons = work.motivos_sin_puntaje, !reasons.isEmpty {
                        ForEach(reasons, id: \.self) { Label($0, systemImage: "info.circle") }
                    }
                }
                Section("Tareas preparatorias") {
                    ForEach(work.tareas) { task in
                        HStack {
                            Label(task.descripcion, systemImage: task.realizada ? "checkmark.circle" : "circle")
                            Spacer()
                            if owns && work.open && capabilities.marcar_tareas {
                                Button(task.realizada ? "Desmarcar" : "Marcar realizada") {
                                    state.start(model) {
                                        _ = try await api.write("/api/actividades/\(work.id)/tareas/\(task.id)/",
                                            method: .put, payload: MarkTask(realizada: !task.realizada), as: WorkTask.self)
                                        self.work = try await api.get("/api/actividades/\(id)/")
                                    }
                                }
                                .disabled(state.busy)
                            }
                        }
                    }
                }
                if capabilities.leer_evidencias {
                    NavigationLink("Evidencias") {
                        EvidenceList(model: model, api: api, activity: work,
                                     canUpload: owns && work.open && capabilities.cargar_evidencias)
                    }
                }
                if owns && work.open && capabilities.editar_actividades {
                    NavigationLink("Corregir actividad") {
                        WorkEditor(model: model, api: api, profile: profile, capabilities: capabilities, existing: work)
                    }
                }
            }
        }
        .navigationTitle("Actividad")
        .onAppear(perform: load)
        .onDisappear { state.cancel() }
        .refreshable { load() }
    }

    private func load() { state.start(model) { work = try await api.get("/api/actividades/\(id)/") } }
}

struct WorkEditor: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    let capabilities: MobileCapabilities
    var link: Commitment?
    var existing: WorkItem?
    @State private var input = WorkInput()
    @State private var date = Date()
    @State private var periods: [Period] = []
    @State private var items: [CatalogEntry] = []
    @State private var officials: [CatalogEntry] = []
    @State private var commitments: [CatalogEntry] = []
    @State private var taskTexts = [""]
    @State private var phone = ""
    @State private var reason = ""
    @State private var ready = false
    @State private var confirmed: WorkItem?
    @State private var itemsError: String?
    @StateObject private var state = OperationState()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            OperationFeedback(state: state)
            if state.error != nil && !ready { Button("Reintentar catálogos", action: load) }
            if let itemsError { ErrorLabel(message: itemsError) }
            Section("Registro") {
                DatePicker("Fecha", selection: $date, in: ...Date(), displayedComponents: .date)
                    .disabled(existing != nil)
                FieldFeedback(state: state, field: "fecha")
                Picker("Período", selection: $input.periodo) {
                    Text("Seleccionar").tag(Int?.none)
                    ForEach(periods) { Text($0.nombre).tag(Optional($0.id)) }
                }
                .disabled(existing != nil)
                if profile.es_administrador, existing == nil {
                    CatalogPicker(title: "Funcionario", items: officials, selection: $input.funcionario)
                    FieldFeedback(state: state, field: "funcionario")
                }
                CatalogPicker(title: "Ítem del cargo", items: items, selection: $input.item)
                FieldFeedback(state: state, field: "item")
                if let link {
                    LabeledContent("Compromiso", value: link.title)
                } else {
                    CatalogPicker(title: "Compromiso opcional", items: commitments, selection: $input.compromiso)
                }
                FieldFeedback(state: state, field: "compromiso")
                TextField("Solicitante", text: $input.solicitante)
                TextField("Descripción", text: $input.descripcion, axis: .vertical).accessibilityIdentifier("work.description")
                FieldFeedback(state: state, field: "descripcion")
                TextField("Acción realizada", text: $input.accion, axis: .vertical).accessibilityIdentifier("work.action")
                FieldFeedback(state: state, field: "accion")
                TextField("Teléfono del solicitante", text: $phone).keyboardType(.phonePad).accessibilityIdentifier("work.phone")
                FieldFeedback(state: state, field: "telefono")
                if existing == nil && CivilDate.string(date) < CivilDate.string(Date()) {
                    TextField("Motivo de ingreso tardío", text: $reason, axis: .vertical)
                    FieldFeedback(state: state, field: "motivo_ingreso_tardio")
                }
            }
            if existing == nil {
                Section("Tareas preparatorias") {
                    ForEach(taskTexts.indices, id: \.self) { index in
                        TextField("Tarea \(index + 1)", text: $taskTexts[index])
                    }
                    Button("Agregar tarea") { taskTexts.append("") }.disabled(taskTexts.count >= 10)
                    if taskTexts.count > 1 { Button("Quitar última tarea") { _ = taskTexts.popLast() } }
                    FieldFeedback(state: state, field: "tareas")
                }
            }
            if let confirmed {
                Label("Actividad guardada", systemImage: "checkmark.circle")
                NavigationLink("Abrir actividad") {
                    WorkDetail(model: model, api: api, profile: profile, capabilities: capabilities, id: confirmed.id)
                }
                Button("Volver") { dismiss() }
            } else {
                Button("Guardar actividad", action: save)
                    .disabled(!valid || state.busy)
            }
        }
        .navigationTitle(existing == nil ? "Registrar actividad" : "Corregir actividad")
        .onAppear(perform: load)
        .onDisappear { state.cancel() }
        .task(id: input.funcionario) {
            guard ready, profile.es_administrador, let id = input.funcionario, existing == nil else { return }
            do {
                let choices = try await api.catalog("items", filters: [.init(name: "funcionario", value: String(id))])
                guard input.funcionario == id else { return }
                items = choices
                itemsError = nil
                if !items.contains(where: { $0.id == input.item }) { input.item = nil }
            } catch is CancellationError {}
            catch { model.reportOperation(error); itemsError = error.localizedDescription }
        }
    }

    private var valid: Bool {
        ready && input.periodo != nil && input.item != nil &&
        (!profile.es_administrador || existing != nil || input.funcionario != nil) &&
        !input.descripcion.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !input.accion.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        (existing != nil || !taskTexts.allSatisfy { $0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty })
    }

    private func load() {
        guard !ready else { return }
        state.start(model) {
            let all: Page<Period> = try await api.get("/api/periodos/", filters: [.init(name: "estado", value: "abierto")])
            periods = all.resultados
            if let existing {
                input = WorkInput(fecha: existing.fecha, periodo: existing.periodo, item: existing.item,
                                  compromiso: existing.compromiso, solicitante: existing.solicitante,
                                  descripcion: existing.descripcion, accion: existing.accion)
                date = CivilDate.parse(existing.fecha) ?? Date()
                if !periods.contains(where: { $0.id == existing.periodo }) {
                    let period: Period = try await api.get("/api/periodos/\(existing.periodo)/")
                    periods.append(period)
                }
            } else {
                let current: Page<Period> = try await api.get("/api/periodos/", filters: [.init(name: "vigente", value: "true")])
                input.periodo = current.resultados.first?.id
                input.compromiso = link?.id
                input.solicitante = link?.solicitante ?? ""
            }
            if profile.es_administrador && existing == nil {
                officials = try await api.catalog("funcionarios")
            } else {
                let filters: [URLQueryItem] = profile.es_administrador && existing != nil
                    ? [.init(name: "funcionario", value: String(existing!.funcionario))] : []
                items = try await api.catalog("items", filters: filters)
            }
            if link == nil {
                var next: String?
                var visited = Set<String>()
                repeat {
                    let page: Page<Commitment> = try await api.page("/api/compromisos/", next: next, filters: [.init(name: "tamano", value: "100")])
                    commitments += page.resultados.filter(\.open).map { CatalogEntry(id: $0.id, nombre: $0.title) }
                    next = page.siguiente
                    if let next, !visited.insert(next).inserted { throw APIError.invalidResponse }
                } while next != nil
                if let id = existing?.compromiso, !commitments.contains(where: { $0.id == id }) {
                    let record: Commitment = try await api.get("/api/compromisos/\(id)/")
                    commitments.append(CatalogEntry(id: id, nombre: record.title))
                }
            }
            ready = true
            if profile.es_administrador && existing == nil { input.funcionario = profile.funcionario_id }
        }
    }

    private func save() {
        state.start(model) {
            var payload = input
            payload.fecha = CivilDate.string(date)
            payload.telefono = phone.isEmpty ? nil : phone
            if let existing {
                confirmed = try await api.write("/api/actividades/\(existing.id)/", method: .put, payload: payload, as: WorkItem.self)
            } else {
                payload.motivo_ingreso_tardio = reason
                payload.tareas = taskTexts.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
                    .filter { !$0.isEmpty }.map { WorkInput.TaskInput(descripcion: $0) }
                confirmed = try await api.write("/api/actividades/", payload: payload, as: WorkItem.self)
            }
            model.invalidateIndicators()
        }
    }
}
