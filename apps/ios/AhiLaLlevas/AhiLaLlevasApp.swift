import SwiftUI
import GoogleSignIn

@main
struct AhiLaLlevasApp: App {
    @UIApplicationDelegateAdaptor(PushAppDelegate.self) private var appDelegate
    @Environment(\.scenePhase) private var scenePhase

    init() { Sources.launch() }

    var body: some Scene {
        WindowGroup {
            RootView().onOpenURL { _ = GIDSignIn.sharedInstance.handle($0) }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { Sources.onAppOpen(); PushManager.start() }
        }
    }
}
