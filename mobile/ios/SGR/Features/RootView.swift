import SwiftUI

struct RootView: View {
    @ObservedObject var model: AppModel
    @State private var username = ""
    @State private var password = ""
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        VStack(spacing: 0) {
            if model.isDemo {
                Text("Demostración · Datos sintéticos")
                    .font(.footnote.bold())
                    .padding(8)
                    .frame(maxWidth: .infinity)
                    .background(Color.yellow.opacity(0.25))
                    .accessibilityIdentifier("demo")
            }
            if let profile = model.profile {
                TabView {
                    NavigationStack { DashboardView(model: model) }
                        .tabItem { Label("Panel", systemImage: "chart.bar.xaxis") }
                    NavigationStack { NoticesView(model: model) }
                        .tabItem { Label("Avisos", systemImage: "bell") }
                    if let api = model.operations, let caps = profile.capacidades {
                        if caps.leer_tubo {
                            NavigationStack { CommitmentsView(model: model, api: api, profile: profile, capabilities: caps) }
                                .tabItem { Label("Tubo", systemImage: "tray") }
                        }
                        if caps.leer_actividades {
                            NavigationStack { WorkList(model: model, api: api, profile: profile, capabilities: caps) }
                                .tabItem { Label("Actividades", systemImage: "checklist") }
                        }
                    }
                    NavigationStack { ProfileView(model: model, profile: profile) }
                        .tabItem { Label("Perfil", systemImage: "person.crop.circle") }
                }
                .id(model.sessionIdentity)
            } else {
                NavigationStack {
                    Form {
                        Section {
                            VStack(spacing: 10) {
                                Image("escudo_la_serena")
                                    .resizable()
                                    .scaledToFit()
                                    .frame(height: 72)
                                    .accessibilityHidden(true)
                                Text("Sistema de Gestión de Resultados").font(.title2.bold())
                                Text("Municipalidad de La Serena").foregroundStyle(.secondary)
                            }
                            .frame(maxWidth: .infinity)
                            .multilineTextAlignment(.center)
                        }
                        Section("Iniciar sesión") {
                            TextField("Usuario", text: $username)
                                .textContentType(.username)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                                .accessibilityIdentifier("login.username")
                            SecureField("Contraseña", text: $password)
                                .textContentType(.password)
                                .accessibilityIdentifier("login.password")
                            Button("Ingresar") {
                                let secret = password
                                password = ""
                                Task { await model.login(username: username.trimmingCharacters(in: .whitespacesAndNewlines), password: secret) }
                            }
                            .frame(minHeight: 44)
                            .disabled(model.busy || model.cleanupPending || password.isEmpty || username.trimmingCharacters(in: .whitespaces).isEmpty)
                            .accessibilityIdentifier("login.submit")
                            if model.busy { ProgressView("Conectando…") }
                            if let error = model.error { ErrorLabel(message: error) }
                            if model.canRetryRestore {
                                Button("Recuperar sesión") { Task { await model.restore(retry: true) } }
                                    .disabled(model.busy)
                            }
                            if model.cleanupPending {
                                Button("Reintentar cierre de sesión") { Task { await model.logout() } }
                                    .disabled(model.busy)
                            }
                        }
                    }
                    .navigationTitle("SGR")
                }
            }
        }
        .tint(colorScheme == .dark
              ? Color(red: 1, green: 0.62, blue: 0.62)
              : Color(red: 0.71, green: 0, blue: 0))
        .task { await model.restore() }
        .onChange(of: model.profile?.usuario) { value in
            if value == nil { username = ""; password = "" }
        }
    }
}

struct ErrorLabel: View {
    let message: String
    var body: some View {
        Label(message, systemImage: "exclamationmark.triangle")
            .font(.callout)
            .accessibilityIdentifier("sgr.error")
    }
}

struct DashboardView: View {
    @ObservedObject var model: AppModel

    var body: some View {
        List {
            if !model.periods.isEmpty {
                Picker("Período", selection: Binding(
                    get: { model.selectedPeriod },
                    set: { period in Task { await model.loadDashboard(period: period) } }
                )) {
                    Text("Período actual").tag(Int?.none)
                    ForEach(model.periods) { Text($0.nombre).tag(Optional($0.id)) }
                }
            }
            if model.loadingPeriods { ProgressView("Cargando períodos…") }
            if let error = model.periodsError {
                ErrorLabel(message: error)
                Button("Reintentar períodos") { Task { await model.loadPeriods(more: model.nextPeriod != nil) } }
            } else if model.nextPeriod != nil {
                Button("Cargar más períodos") { Task { await model.loadPeriods(more: true) } }
                    .disabled(model.loadingPeriods)
            }
            if model.loadingDashboard { ProgressView("Cargando cumplimiento…") }
            if let error = model.dashboardError {
                ErrorLabel(message: error)
                Button("Reintentar") { Task { await model.loadDashboard(period: model.selectedPeriod) } }
            }
            if let api = model.operations, let caps = model.profile?.capacidades {
                OperationalHome(model: model, api: api, capabilities: caps)
            }
            if let dashboard = model.dashboard { summary(dashboard) }
            if let personal = model.personal { summary(personal) }
            if let error = model.personalError {
                Section("Cumplimiento personal") {
                    ErrorLabel(message: error)
                    Button("Reintentar indicador personal") {
                        Task { await model.loadDashboard(period: model.selectedPeriod) }
                    }
                }
            }
        }
        .navigationTitle("Panel")
        .task { if model.dashboard == nil { await model.loadDashboard(period: model.selectedPeriod) } }
        .task { if model.periods.isEmpty { await model.loadPeriods() } }
        .refreshable { await model.loadDashboard(period: model.selectedPeriod) }
    }

    @ViewBuilder
    private func summary(_ dashboard: Dashboard) -> some View {
        switch dashboard {
        case .personal(let details):
            Section("Cumplimiento personal") {
                LabeledContent("Período", value: details.periodo.nombre)
                LabeledContent("Cumplimiento", value: details.total?.percent ?? "Sin metas")
                LabeledContent("Esperado", value: details.esperado.percent)
                LabeledContent("Semáforo", value: details.semaforo.label)
                if details.configuracion == "incompleta" {
                    Label("Configuración incompleta", systemImage: "exclamationmark.circle")
                }
                if let weights = details.suma_ponderadores {
                    LabeledContent("Ponderadores", value: weights.percent)
                }
                if !details.items_faltantes.isEmpty {
                    LabeledContent("Ítems faltantes", value: details.items_faltantes.joined(separator: ", "))
                }
            }
        case .collective(let details):
            Section(details.ambito == "municipal" ? "Cumplimiento municipal" : "Cumplimiento de la delegación") {
                LabeledContent("Período", value: details.periodo.nombre)
                LabeledContent("Promedio", value: details.promedio?.percent ?? "Sin metas")
                LabeledContent("Esperado", value: details.esperado.percent)
                LabeledContent("Semáforo", value: details.semaforo.label)
                LabeledContent("Colaboradores con metas", value: "\(details.colaboradores_con_metas) de \(details.colaboradores)")
            }
        }
    }
}

struct NoticesView: View {
    @ObservedObject var model: AppModel
    var body: some View {
        List {
            if model.loadingNotices { ProgressView("Cargando avisos…") }
            if let error = model.noticesError {
                ErrorLabel(message: error)
                Button("Reintentar") { Task { await model.loadNotices() } }
            }
            if model.notices.isEmpty && !model.loadingNotices && model.noticesError == nil {
                Text("No hay avisos para mostrar.").foregroundStyle(.secondary)
            }
            ForEach(model.notices) { notice in
                VStack(alignment: .leading, spacing: 4) {
                    Text(notice.titulo).font(.headline)
                    Text(notice.fecha).font(.caption).foregroundStyle(.secondary)
                }
                .accessibilityElement(children: .combine)
            }
            if model.next != nil {
                Button("Cargar más avisos") { Task { await model.loadNotices(more: true) } }
                    .disabled(model.loadingNotices)
            }
        }
        .navigationTitle("Avisos")
        .task { if model.notices.isEmpty { await model.loadNotices() } }
        .refreshable { await model.loadNotices() }
    }
}

struct ProfileView: View {
    @ObservedObject var model: AppModel
    let profile: Profile
    var body: some View {
        List {
            LabeledContent("Nombre", value: profile.displayName)
            LabeledContent("Perfil", value: profile.perfil)
            if let cargo = profile.cargo { LabeledContent("Cargo", value: cargo) }
            if let delegacion = profile.delegacion { LabeledContent("Delegación", value: delegacion) }
            Button("Cerrar sesión", role: .destructive) { Task { await model.logout() } }
                .frame(minHeight: 44)
                .accessibilityIdentifier("profile.logout")
        }
        .navigationTitle("Perfil")
    }
}
