import SwiftUI
import WebKit
import AhiCore

/// Which screen shows (entry or web) and the saved session. `AhiApp.sesionCerrada()`, a 401 or the web's `/entrar`
/// all end in `signOut()`.
@MainActor
final class AppModel: ObservableObject {
    static let shared = AppModel()

    @Published private(set) var screen: Screen
    private(set) var session: String?

    private init() {
        let saved = SessionStore.read()
        session = saved
        screen = Startup.initialScreen(savedSession: saved)
    }

    func signIn(_ s: Session) {
        SessionStore.save(s.value)
        session = s.value
        screen = .web
        PushManager.start()
    }

    /// Deletes the saved session and the web's cookies, then shows the entry screen.
    func signOut() {
        guard screen == .web else { return }
        if let session { PushManager.unregister(session: session) }   // while the session still works
        let key = Sources.currentKey
        Sources.signOut()   // the next person on this phone starts with nothing connected and is offered the watch
        if let session { Task { await Sources.revokeKey(key, session: session) } }   // best effort, with the session still valid
        SessionStore.delete()
        session = nil
        let store = WKWebsiteDataStore.default()
        store.fetchDataRecords(ofTypes: WKWebsiteDataStore.allWebsiteDataTypes()) { records in
            store.removeData(ofTypes: WKWebsiteDataStore.allWebsiteDataTypes(), for: records) {}
        }
        screen = .entry
    }
}

struct RootView: View {
    @ObservedObject var model = AppModel.shared

    var body: some View {
        switch model.screen {
        case .entry: EntryView()
        case .web: WebContainer(session: model.session ?? "")
        }
    }
}
