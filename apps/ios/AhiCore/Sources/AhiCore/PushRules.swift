import Foundation

/// Pure push logic (port of Android `Push`).
public enum PushRules {
    /// Where to go when a notification is tapped. nil = no `url` (normal launch).
    /// Only same-site paths; anything else goes to the base.
    public static func destination(_ url: String?, base: String) -> String? {
        guard let url else { return nil }
        let clean = url.trimmingCharacters(in: .whitespacesAndNewlines)
        var b = base
        while b.hasSuffix("/") { b.removeLast() }
        if clean.hasPrefix("/") && !clean.hasPrefix("//") && !clean.contains("\\") {
            return URLComponents(string: b + clean) != nil ? b + clean : b
        }
        if AppURLs.isInternal(clean, base: base), let s = URLComponents(string: clean)?.scheme?.lowercased(),
           s == "http" || s == "https" { return clean }
        return b
    }

    /// Notifications with the same `tag` replace each other; without a tag each is new.
    public static func tag(_ data: [String: String]) -> String? {
        guard let t = data["tag"], !t.trimmingCharacters(in: .whitespaces).isEmpty else { return nil }
        return t
    }

    /// Title and body of the notification; nil if there is nothing to show.
    public static func text(title: String?, body: String?) -> (title: String, body: String)? {
        if (title ?? "").trimmingCharacters(in: .whitespaces).isEmpty
            && (body ?? "").trimmingCharacters(in: .whitespaces).isEmpty { return nil }
        return (title ?? "", body ?? "")
    }
}
