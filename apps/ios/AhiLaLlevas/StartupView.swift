import SwiftUI
import AhiCore

/// Minimal launch screen (I1). The web container arrives in I2.
struct StartupView: View {
    var body: some View {
        ZStack {
            Color(red: 0x11 / 255, green: 0x1a / 255, blue: 0x24 / 255).ignoresSafeArea()
            Text("Ahí la Llevas")
                .font(.title.bold())
                .foregroundStyle(.white)
                .accessibilityIdentifier("startup.title")
        }
    }
}
