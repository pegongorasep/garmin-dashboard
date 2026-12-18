import Foundation

/// Build-time and launch-time configuration of the web container.
enum AppConfig {
    static let productionBase = "https://ahilallevas.com"

    /// Release always uses production. Debug can be pointed at a local server with `-AHI_BASE_URL http://localhost:8000`.
    static var baseURL: String {
        #if DEBUG
        if let i = CommandLine.arguments.firstIndex(of: "-AHI_BASE_URL"), i + 1 < CommandLine.arguments.count {
            return CommandLine.arguments[i + 1]
        }
        #endif
        return productionBase
    }

    static var version: String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0"
    }

    /// Debug-only self-check (plan: "Autorrevisión"): `-AHI_SELF_CHECK` logs the page metrics.
    static var selfCheck: Bool {
        #if DEBUG
        return CommandLine.arguments.contains("-AHI_SELF_CHECK")
        #else
        return false
        #endif
    }
}
