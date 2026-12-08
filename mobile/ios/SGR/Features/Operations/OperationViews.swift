import SwiftUI

@MainActor
final class OperationState: ObservableObject {
    @Published private(set) var busy = false
    @Published private(set) var error: String?
    @Published private(set) var fields: [String] = []
    private var running: Task<Void, Never>?

    func start(_ model: AppModel, _ body: @escaping @MainActor () async throws -> Void) {
        guard !busy else { return }
        busy = true
        error = nil
        fields = []
        let session = model.sessionIdentity
        running = Task {
            defer { busy = false; running = nil }
            do { try await body() }
            catch is CancellationError {}
            catch {
                guard model.sessionIdentity == session, !Task.isCancelled else { return }
                model.reportOperation(error)
                self.error = error.localizedDescription
                if case .fieldValidation(let names) = error as? APIError { fields = names }
            }
        }
    }

    func cancel() { running?.cancel() }
}

struct OperationFeedback: View {
    @ObservedObject var state: OperationState
    var body: some View {
        if state.busy { ProgressView("Procesando…") }
        if let error = state.error { ErrorLabel(message: error) }
    }
}

struct FieldFeedback: View {
    @ObservedObject var state: OperationState
    let field: String
    var body: some View {
        if state.fields.contains(field) {
            Label("Revisa este campo.", systemImage: "exclamationmark.circle").font(.footnote)
        }
    }
}

struct CatalogPicker: View {
    let title: String
    let items: [CatalogEntry]
    @Binding var selection: Int?

    var body: some View {
        Picker(title, selection: $selection) {
            Text("Seleccionar").tag(Int?.none)
            ForEach(items) { Text($0.nombre).tag(Optional($0.id)) }
        }
        .disabled(items.isEmpty)
    }
}

struct OperationList<Row: Decodable & Identifiable, Cell: View>: View {
    @ObservedObject var model: AppModel
    let api: any OperationsRepository
    let path: String
    var filters: [URLQueryItem] = []
    let label: String
    @ViewBuilder let cell: (Row) -> Cell
    @StateObject private var state = OperationState()
    @State private var entries: [Row] = []
    @State private var next: String?

    var body: some View {
        List {
            OperationFeedback(state: state)
            if entries.isEmpty && !state.busy && state.error == nil {
                Text("No hay registros para mostrar.").foregroundStyle(.secondary)
            }
            ForEach(entries, content: cell)
            if next != nil {
                Button("Cargar más") { reload(more: true) }.disabled(state.busy)
            }
            if state.error != nil {
                Button("Reintentar") { reload() }.disabled(state.busy)
            }
        }
        .navigationTitle(label)
        .onAppear { reload() }
        .onDisappear { state.cancel() }
        .refreshable {
            do { try await load(more: false) }
            catch is CancellationError {}
            catch { state.start(model) { throw error } }
        }
    }

    private func reload(more: Bool = false) { state.start(model) { try await load(more: more) } }

    @MainActor private func load(more: Bool) async throws {
        let session = model.sessionIdentity
        let page: Page<Row> = try await api.page(path, next: more ? next : nil, filters: filters)
        try Task.checkCancellation()
        guard model.sessionIdentity == session else { return }
        var known = Set<Row.ID>()
        entries = ((more ? entries : []) + page.resultados).filter { known.insert($0.id).inserted }
        next = page.siguiente
    }
}
