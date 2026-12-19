import SwiftUI
import GoogleSignIn

@main
struct AhiLaLlevasApp: App {
    var body: some Scene {
        WindowGroup {
            RootView().onOpenURL { _ = GIDSignIn.sharedInstance.handle($0) }
        }
    }
}
