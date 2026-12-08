import SwiftUI

@main
@MainActor
struct SGRApp: App {
    @StateObject private var model: AppModel

    init() {
        #if DEBUG
        if ProcessInfo.processInfo.arguments.contains("--demo") {
            _model = StateObject(wrappedValue: AppModel(repository: DemoRepository(), isDemo: true))
            return
        }
        #endif
        let raw = Bundle.main.object(forInfoDictionaryKey: "SGRBaseURL") as? String
        let api = raw.flatMap(URL.init(string:)).flatMap { try? APIClient(base: $0, transport: SessionTransport()) }
        let repository = api.map { SessionRepository(api: $0, store: KeychainStore(account: $0.originID)) }
        _model = StateObject(wrappedValue: AppModel(repository: repository))
    }

    var body: some Scene {
        WindowGroup {
            RootView(model: model)
                .environment(\.locale, Locale(identifier: "es_CL"))
        }
    }
}
