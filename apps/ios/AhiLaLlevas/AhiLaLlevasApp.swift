import SwiftUI

@main
struct AhiLaLlevasApp: App {
    var body: some Scene {
        WindowGroup {
            // I2: straight to the web container (its own email entry). The native entry screen (StartupView) returns in I3.
            WebContainer()
        }
    }
}
