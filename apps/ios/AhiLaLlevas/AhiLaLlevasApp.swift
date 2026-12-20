import SwiftUI
import GoogleSignIn
import AhiCore

@main
struct AhiLaLlevasApp: App {
    @UIApplicationDelegateAdaptor(PushAppDelegate.self) private var appDelegate
    @Environment(\.scenePhase) private var scenePhase

    init() { Sources.launch() }

    var body: some Scene {
        WindowGroup {
            RootView()
                .updateGate()
                .onOpenURL { url in if !GIDSignIn.sharedInstance.handle(url) { PushManager.openLink(url) } }
                .onContinueUserActivity(NSUserActivityTypeBrowsingWeb) { activity in
                    if let url = activity.webpageURL { PushManager.openLink(url) }
                }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { Sources.onAppOpen(); PushManager.start() }
        }
    }
}
