import SwiftUI

@MainActor
final class AppModel: ObservableObject {
    @Published private(set) var profile: Profile?
    @Published private(set) var dashboard: Dashboard?
    @Published private(set) var personal: Dashboard?
    @Published private(set) var periods: [Period] = []
    @Published private(set) var notices: [Notice] = []
    @Published private(set) var error: String?
    @Published private(set) var busy = false
    @Published private(set) var loadingDashboard = false
    @Published private(set) var dashboardError: String?
    @Published private(set) var noticesError: String?
    @Published private(set) var personalError: String?
    @Published private(set) var periodsError: String?
    @Published private(set) var loadingPeriods = false
    @Published private(set) var nextPeriod: String?
    @Published private(set) var canRetryRestore = false
    @Published private(set) var cleanupPending = false
    @Published private(set) var loadingNotices = false
    @Published private(set) var next: String?
    @Published private(set) var selectedPeriod: Int?
    let isDemo: Bool
    private let repository: (any MobileRepository)?
    var operations: (any OperationsRepository)? { repository as? any OperationsRepository }
    var sessionIdentity: Int { sessionGeneration }

    func reportOperation(_ failure: Error) {
        if failure as? APIError == .expired { handle(failure, current: sessionGeneration) }
    }
    private var sessionGeneration = 0
    private var dashboardGeneration = 0
    private var restored = false

    init(repository: (any MobileRepository)?, isDemo: Bool = false) {
        self.repository = repository
        self.isDemo = isDemo
    }

    func restore(retry: Bool = false) async {
        guard (!restored || retry), !busy, !cleanupPending else { return }
        canRetryRestore = false
        error = nil
        restored = true
        guard let repository else {
            error = APIError.configuration.localizedDescription
            return
        }
        busy = true
        let current = sessionGeneration
        defer { if current == sessionGeneration { busy = false } }
        do {
            let restoredProfile = try await repository.restore()
            if current == sessionGeneration { profile = restoredProfile }
        } catch is CancellationError {
            restored = false
        } catch {
            guard current == sessionGeneration else { return }
            switch error as? APIError {
            case .offline, .temporary, .limited, .unexpected: canRetryRestore = true
            default: break
            }
            handle(error, current: current)
        }
    }

    func login(username: String, password: String) async {
        guard !busy, !cleanupPending else { return }
        guard let repository else { error = APIError.configuration.localizedDescription; return }
        clearPrivate()
        restored = true
        let current = sessionGeneration
        busy = true
        defer { if current == sessionGeneration { busy = false } }
        do {
            let authenticated = try await repository.signIn(Login(username: username, password: password))
            if current == sessionGeneration { profile = authenticated }
        } catch is CancellationError {} catch { handle(error, current: current) }
    }

    func logout() async {
        guard !busy else { return }
        clearPrivate()
        busy = true
        defer { busy = false }
        do {
            try await repository?.signOut()
            cleanupPending = false
        } catch {
            cleanupPending = true
            self.error = "No se pudo confirmar el borrado de credenciales. Reintenta el cierre de sesión."
        }
    }

    func invalidateIndicators() {
        dashboardGeneration += 1
        dashboard = nil
        personal = nil
        loadingDashboard = false
        notices = []
        next = nil
    }

    func loadDashboard(period: Int? = nil) async {
        guard let repository, profile != nil else { return }
        let current = sessionGeneration
        dashboardGeneration += 1
        let request = dashboardGeneration
        selectedPeriod = period
        dashboard = nil
        personal = nil
        dashboardError = nil
        personalError = nil
        loadingDashboard = true
        defer { if request == dashboardGeneration { loadingDashboard = false } }
        do {
            let main = try await repository.overview(period: period)
            guard request == dashboardGeneration, current == sessionGeneration else { return }
            dashboard = main
            // A collective result describes this session's scope, not a guessed role.
            // The server decides whether a personal result exists for the same session.
            if case .collective = main {
                do {
                    let own = try await repository.personal(period: period)
                    guard request == dashboardGeneration, current == sessionGeneration else { return }
                    personal = own
                } catch APIError.missing {
                    return
                } catch APIError.denied {
                    return
                } catch is CancellationError {
                    return
                } catch {
                    guard request == dashboardGeneration, current == sessionGeneration else { return }
                    if error as? APIError == .expired { throw error }
                    personalError = error.localizedDescription
                }
            }
        } catch is CancellationError {} catch {
            guard current == sessionGeneration, request == dashboardGeneration else { return }
            if error as? APIError == .expired { handle(error, current: current) }
            else if error as? APIError == .missing {
                dashboardError = "No hay un indicador disponible para el período."
            } else { dashboardError = error.localizedDescription }
        }
    }

    func loadPeriods(more: Bool = false) async {
        guard let repository, profile != nil, !loadingPeriods, !more || nextPeriod != nil else { return }
        let current = sessionGeneration
        loadingPeriods = true
        periodsError = nil
        defer { if current == sessionGeneration { loadingPeriods = false } }
        do {
            let page = try await repository.periods(next: more ? nextPeriod : nil)
            guard current == sessionGeneration else { return }
            var seen = Set<Int>()
            periods = ((more ? periods : []) + page.resultados).filter { seen.insert($0.id).inserted }
            nextPeriod = page.siguiente
        } catch is CancellationError {} catch {
            guard current == sessionGeneration else { return }
            if error as? APIError == .expired { handle(error, current: current) }
            else { periodsError = error.localizedDescription }
        }
    }

    func loadNotices(more: Bool = false) async {
        guard let repository, profile != nil, !loadingNotices, !more || next != nil else { return }
        let current = sessionGeneration
        loadingNotices = true
        noticesError = nil
        defer { if current == sessionGeneration { loadingNotices = false } }
        do {
            let page = try await repository.notices(next: more ? next : nil)
            guard current == sessionGeneration else { return }
            var seen = Set<String>()
            notices = ((more ? notices : []) + page.resultados).filter { seen.insert($0.id).inserted }
            next = page.siguiente
        } catch is CancellationError {} catch {
            guard current == sessionGeneration else { return }
            if error as? APIError == .expired { handle(error, current: current) }
            else { noticesError = error.localizedDescription }
        }
    }

    private func handle(_ error: Error, current: Int) {
        guard current == sessionGeneration else { return }
        if error as? APIError == .expired { clearPrivate() }
        self.error = error.localizedDescription
    }

    private func clearPrivate() {
        sessionGeneration += 1
        dashboardGeneration += 1
        profile = nil
        dashboard = nil
        personal = nil
        periods = []
        notices = []
        next = nil
        nextPeriod = nil
        canRetryRestore = false
        loadingPeriods = false
        periodsError = nil
        personalError = nil
        selectedPeriod = nil
        loadingNotices = false
        loadingDashboard = false
        busy = false
        error = nil
        dashboardError = nil
        noticesError = nil
    }
}
