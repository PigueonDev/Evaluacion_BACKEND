import SwiftUI

struct CommitmentsView: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    let capabilities: MobileCapabilities
    @State private var search = ""
    @State private var selectedState: CommitmentState?
    @State private var overdue = false
    @State private var dates = false
    @State private var from = Date()
    @State private var until = Date()
    @State private var responsible: Int?
    @State private var choices: [CatalogEntry] = []
    @State private var filters: [URLQueryItem] = []
    @State private var showFilters = false
    @StateObject private var state = OperationState()

    var body: some View {
        OperationList(model: model, api: api, path: "/api/compromisos/", filters: filters, label: "Tubo") { (record: Commitment) in
            NavigationLink {
                CommitmentDetail(model: model, api: api, profile: profile, capabilities: capabilities, id: record.id)
            } label: {
                VStack(alignment: .leading) {
                    Text(record.title).font(.headline)
                    Text("\(record.estado.title) · \(record.fecha_comprometida)")
                    if record.overdue { Label("Vencido", systemImage: "clock.badge.exclamationmark") }
                }
            }
        }
        .id(filters)
        .toolbar {
            ToolbarItemGroup(placement: .navigationBarTrailing) {
                Button { showFilters = true } label: { Label("Filtros", systemImage: "line.3.horizontal.decrease.circle") }
                if capabilities.publicar_tubo {
                    NavigationLink {
                        CommitmentEditor(model: model, api: api, profile: profile)
                    } label: { Label("Nuevo", systemImage: "plus") }
                }
            }
        }
        .sheet(isPresented: $showFilters) {
            NavigationStack {
                Form {
                    TextField("Buscar por código o solicitante", text: $search)
                    Picker("Estado", selection: $selectedState) {
                        Text("Todos").tag(CommitmentState?.none)
                        ForEach(CommitmentState.allCases) { Text($0.title).tag(Optional($0)) }
                    }
                    Toggle("Solo vencidos", isOn: $overdue)
                    Toggle("Filtrar por fecha comprometida", isOn: $dates)
                    if dates {
                        DatePicker("Desde", selection: $from, displayedComponents: .date)
                        DatePicker("Hasta", selection: $until, displayedComponents: .date)
                    }
                    if capabilities.filtrar_responsable {
                        CatalogPicker(title: "Responsable", items: choices, selection: $responsible)
                        OperationFeedback(state: state)
                        if state.error != nil { Button("Reintentar responsables", action: loadChoices) }
                    }
                    Button("Aplicar filtros", action: applyFilters)
                        .disabled(dates && CivilDate.string(from) > CivilDate.string(until))
                }
                .navigationTitle("Filtros del Tubo")
                .toolbar { Button("Cancelar") { showFilters = false } }
                .onAppear(perform: loadChoices)
                .onDisappear { state.cancel() }
            }
        }
    }

    private func loadChoices() {
        guard capabilities.filtrar_responsable, choices.isEmpty else { return }
        state.start(model) { choices = try await api.catalog("funcionarios") }
    }

    private func applyFilters() {
        let values: [(String, String?)] = [
            ("q", search.trimmingCharacters(in: .whitespacesAndNewlines)),
            ("estado", selectedState?.rawValue),
            ("vencidos", overdue ? "true" : nil),
            ("responsable", responsible.map(String.init)),
            ("desde", dates ? CivilDate.string(from) : nil),
            ("hasta", dates ? CivilDate.string(until) : nil),
        ]
        filters = values.compactMap { key, value in
            guard let value, !value.isEmpty else { return nil }
            return URLQueryItem(name: key, value: value)
        }
        showFilters = false
    }
}

struct CommitmentDetail: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    let capabilities: MobileCapabilities
    let id: Int
    @State private var record: Commitment?
    @State private var tag: String?
    @StateObject private var state = OperationState()

    var body: some View {
        List {
            OperationFeedback(state: state)
            if state.error != nil { Button("Actualizar detalle", action: load) }
            if let record {
                Section {
                    Text(record.title).font(.headline)
                    Text(record.descripcion)
                    LabeledContent("Origen", value: record.origen)
                    LabeledContent("Territorio", value: record.territorio)
                    LabeledContent("Fecha comprometida", value: record.fecha_comprometida)
                    LabeledContent("Estado", value: record.estado.title)
                    if record.overdue { Label("Vencido", systemImage: "clock.badge.exclamationmark") }
                    if !record.observacion.isEmpty { Text(record.observacion) }
                }
                Section("Seguimiento") {
                    NavigationLink("Historial") {
                        OperationList(model: model, api: api, path: "/api/compromisos/\(id)/historial/", label: "Historial") { (event: CommitmentHistory) in
                            VStack(alignment: .leading) {
                                Text("\(event.estado_anterior) → \(event.estado_nuevo)").font(.headline)
                                Text(event.fecha)
                                if !event.observacion.isEmpty { Text(event.observacion) }
                            }
                        }
                    }
                    if capabilities.leer_actividades {
                        NavigationLink("Actividades vinculadas") {
                            WorkList(model: model, api: api, profile: profile, capabilities: capabilities, link: record)
                        }
                    }
                    if capabilities.registrar_actividades, record.open {
                        NavigationLink("Registrar actividad vinculada") {
                            WorkEditor(model: model, api: api, profile: profile, capabilities: capabilities, link: record)
                        }
                    }
                    if let tag, record.open {
                        if capabilities.editar_tubo && (profile.es_administrador || profile.funcionario_id == record.responsable) {
                            NavigationLink("Editar compromiso") {
                                CommitmentEditor(model: model, api: api, profile: profile, record: record, tag: tag)
                            }
                        }
                        if capabilities.reasignar_tubo {
                            NavigationLink("Reasignar compromiso") {
                                CommitmentAssignment(model: model, api: api, record: record, tag: tag)
                            }
                        }
                    }
                }
            }
        }
        .navigationTitle("Compromiso")
        .onAppear(perform: load)
        .onDisappear { state.cancel() }
        .refreshable { load() }
    }

    private func load() {
        state.start(model) {
            let (details, etag) = try await api.commitment(id)
            record = details
            tag = etag
        }
    }
}

struct CommitmentEditor: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let profile: Profile
    var record: Commitment?
    var tag: String?
    @State private var input = CommitmentInput()
    @State private var due = Date()
    @State private var delegations: [CatalogEntry] = []
    @State private var officials: [CatalogEntry] = []
    @State private var territories: [CatalogEntry] = []
    @State private var organizations: [CatalogEntry] = []
    @State private var units: [CatalogEntry] = []
    @State private var territory: Int?
    @State private var loaded = false
    @State private var confirmed: Commitment?
    @StateObject private var state = OperationState()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            OperationFeedback(state: state)
            if !loaded && state.error != nil { Button("Recargar catálogos", action: load) }
            Section("Solicitud") {
                TextField("Origen", text: $input.origen).accessibilityIdentifier("commitment.origin")
                FieldFeedback(state: state, field: "origen")
                TextField("Solicitante", text: $input.solicitante)
                FieldFeedback(state: state, field: "solicitante")
                if !organizations.isEmpty {
                    Menu("Elegir organización") {
                        ForEach(organizations) { option in
                            Button(option.nombre) { input.solicitante = option.nombre }
                        }
                    }
                }
                TextField("Descripción", text: $input.descripcion, axis: .vertical).accessibilityIdentifier("commitment.description")
                FieldFeedback(state: state, field: "descripcion")
                TextField("Observación", text: $input.observacion, axis: .vertical)
                Picker("Ámbito", selection: $input.ambito) {
                    Text("Externo").tag("externo")
                    Text("Interno").tag("interno")
                }
                DatePicker("Fecha comprometida", selection: $due, displayedComponents: .date)
                FieldFeedback(state: state, field: "fecha_comprometida")
            }
            Section("Asignación") {
                CatalogPicker(title: "Delegación", items: delegations, selection: $input.delegacion)
                FieldFeedback(state: state, field: "delegacion")
                CatalogPicker(title: "Responsable", items: officials, selection: $input.responsable)
                    .disabled(record != nil && !profile.es_administrador)
                FieldFeedback(state: state, field: "responsable")
                CatalogPicker(title: "Territorio", items: territories, selection: $territory)
                TextField("Territorio o sector", text: $input.territorio).accessibilityIdentifier("commitment.territory")
                FieldFeedback(state: state, field: "territorio")
                CatalogPicker(title: "Área de apoyo", items: units, selection: $input.area_apoyo)
            }
            if let record {
                Picker("Estado", selection: $input.estado) {
                    Text(record.estado.title).tag(Optional(record.estado))
                    ForEach(transitionChoices(from: record.estado)) { Text($0.title).tag(Optional($0)) }
                }
                TextField("Motivo del cambio de estado", text: Binding(
                    get: { input.observacion_cambio ?? "" }, set: { input.observacion_cambio = $0 }
                ))
            }
            if let confirmed {
                Text("Guardado: \(confirmed.title)").font(.headline)
                Button("Volver") { dismiss() }
            } else {
                Button("Guardar compromiso", action: save).disabled(!canSave || state.busy)
                if record != nil && state.error == APIError.conflict.localizedDescription {
                    Text("Vuelve al detalle y actualiza antes de editar de nuevo.").font(.footnote)
                }
            }
        }
        .navigationTitle(record == nil ? "Nuevo compromiso" : "Editar compromiso")
        .onAppear(perform: load)
        .onDisappear { state.cancel() }
        .onChange(of: territory) { id in
            if let row = territories.first(where: { $0.id == id }) { input.territorio = row.nombre }
        }
        .task(id: input.delegacion) {
            guard loaded, let delegation = input.delegacion else { return }
            await loadOfficials(delegation)
        }
    }

    private var canSave: Bool {
        loaded && input.delegacion != nil && input.responsable != nil &&
        [input.origen, input.solicitante, input.territorio, input.descripcion].allSatisfy {
            !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
    }

    private func transitionChoices(from state: CommitmentState) -> [CommitmentState] {
        switch state {
        case .ingresado: return [.pendiente]
        case .pendiente: return [.proceso]
        case .proceso: return [.realizado]
        case .realizado: return []
        }
    }

    private func load() {
        guard !loaded else { return }
        state.start(model) {
            if let record {
                input = CommitmentInput(delegacion: record.delegacion, responsable: record.responsable, origen: record.origen,
                    solicitante: record.solicitante, territorio: record.territorio, descripcion: record.descripcion,
                    ambito: record.ambito, fecha_comprometida: record.fecha_comprometida, observacion: record.observacion,
                    estado: record.estado, area_apoyo: record.area_apoyo)
                due = CivilDate.parse(record.fecha_comprometida) ?? Date()
            }
            async let d = api.catalog("delegaciones")
            async let t = api.catalog("territorios")
            async let u = api.catalog("unidades-municipales")
            let data = try await (d, t, u)
            delegations = data.0
            territories = data.1
            units = data.2
            do { organizations = try await api.catalog("organizaciones") }
            catch APIError.denied {} catch APIError.missing {}
            loaded = true
            if input.delegacion == nil {
                input.delegacion = profile.delegacion_id ?? (delegations.count == 1 ? delegations.first?.id : nil)
            } else if let id = input.delegacion {
                await loadOfficials(id)
            }
        }
    }

    private func loadOfficials(_ delegation: Int) async {
        do {
            let choices = try await api.catalog("funcionarios", filters: [.init(name: "delegacion", value: String(delegation))])
            guard input.delegacion == delegation else { return }
            officials = choices
            if !choices.contains(where: { $0.id == input.responsable }) {
                input.responsable = choices.first(where: { $0.id == profile.funcionario_id })?.id
            }
        } catch is CancellationError {}
        catch { model.reportOperation(error); officials = [] }
    }

    private func save() {
        state.start(model) {
            input.fecha_comprometida = CivilDate.string(due)
            var payload = input
            if let record, !profile.es_administrador {
                payload.delegacion = nil
                payload.responsable = nil
                if payload.estado == record.estado { payload.estado = nil }
            }
            if let record {
                guard let tag else { throw APIError.conflict }
                confirmed = try await api.write("/api/compromisos/\(record.id)/", method: .patch, payload: payload, etag: tag, as: Commitment.self)
            } else {
                confirmed = try await api.write("/api/compromisos/", payload: payload, as: Commitment.self)
            }
        }
    }
}

struct CommitmentAssignment: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let record: Commitment
    let tag: String
    @State private var choices: [CatalogEntry] = []
    @State private var newOfficial: Int?
    @State private var reason = ""
    @StateObject private var state = OperationState()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            CatalogPicker(title: "Nuevo responsable", items: choices, selection: $newOfficial)
            TextField("Motivo", text: $reason, axis: .vertical)
            FieldFeedback(state: state, field: "motivo")
            OperationFeedback(state: state)
            Button("Confirmar reasignación") {
                guard let newOfficial else { return }
                state.start(model) {
                    _ = try await api.write("/api/compromisos/\(record.id)/reasignar/",
                        payload: AssignmentInput(responsable: newOfficial, motivo: reason), etag: tag, as: Commitment.self)
                    dismiss()
                }
            }
            .disabled(state.busy || newOfficial == nil || reason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || reason.count > 280)
        }
        .navigationTitle("Reasignar")
        .onAppear {
            state.start(model) {
                choices = try await api.catalog("funcionarios", filters: [.init(name: "delegacion", value: String(record.delegacion))])
                    .filter { $0.id != record.responsable }
            }
        }
        .onDisappear { state.cancel() }
    }
}
