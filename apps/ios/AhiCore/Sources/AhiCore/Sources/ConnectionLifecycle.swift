import Foundation

/// What happens to the Health connection around accounts, free of UIKit so the package tests cover it
/// (port of Android `ConnectionLifecycle`).
public enum ConnectionLifecycle {
    /// Stop syncing and forget the token and the key (the first-start offer stays marked).
    public static func disconnect(_ store: SyncStore) {
        store.reset()
        store.connected = false
    }

    /// Logout or «key of another account»: disconnect and let the next (or current) account be offered the connection.
    public static func signOut(_ store: SyncStore) {
        disconnect(store)
        store.offered = false
    }

    /// The key to upload with; connected phones from an older version get one now. Nil = could not (offline): do not upload.
    public static func ensureKey(_ store: SyncStore, fetch: () async -> String?) async -> String? {
        if let key = store.connectionKey { return key }
        guard let key = await fetch() else { return nil }
        store.connectionKey = key
        return key
    }
}
