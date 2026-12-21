package com.ahilallevas.app.sources

/** What happens to the Health connection around accounts, free of Android so the JVM tests cover it. */
object ConnectionLifecycle {
    /** Stop syncing and forget the token and the key (the first-start offer stays marked). */
    fun disconnect(store: SyncStore) {
        store.reset()
        store.connected = false
    }

    /** Logout or «key of another account»: disconnect and let the next (or current) account be offered the connection. */
    fun signOut(store: SyncStore) {
        disconnect(store)
        store.offered = false
    }

    /** The key to upload with; connected phones from an older version get one now. Null = could not (offline): do not upload. */
    suspend fun ensureKey(store: SyncStore, fetch: suspend () -> String?): String? {
        store.connectionKey?.let { return it }
        val key = fetch() ?: return null
        store.connectionKey = key
        return key
    }
}
