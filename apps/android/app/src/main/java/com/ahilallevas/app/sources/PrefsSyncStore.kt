package com.ahilallevas.app.sources

import android.content.Context
import com.ahilallevas.app.AlmacenSesion
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

/** [SyncStore] in app-private SharedPreferences. The Health Connect token is not a secret; the data it points to never leaves Health Connect. */
class PrefsSyncStore(context: Context) : SyncStore {
    private val prefs = context.getSharedPreferences("sources_hc", Context.MODE_PRIVATE)

    override var connected: Boolean
        get() = prefs.getBoolean("connected", false)
        set(v) = prefs.edit().putBoolean("connected", v).apply()
    override var token: String?
        get() = prefs.getString("token", null)
        set(v) = prefs.edit().putString("token", v).apply()
    override var tokenKinds: String?
        get() = prefs.getString("token_kinds", null)
        set(v) = prefs.edit().putString("token_kinds", v).apply()
    override var sentIds: List<String>
        get() = prefs.getString("sent_ids", null)?.let { s -> JSONArray(s).let { a -> List(a.length()) { a.getString(it) } } } ?: emptyList()
        set(v) = prefs.edit().putString("sent_ids", JSONArray(v).toString()).apply()
    override var rescanSince: Instant?
        get() = instant("rescan_since")
        set(v) = putInstant("rescan_since", v)
    override var rescanAll: Boolean
        get() = prefs.getBoolean("rescan_all", false)
        set(v) = prefs.edit().putBoolean("rescan_all", v).apply()
    override var rescanId: Int?
        get() = if (prefs.contains("rescan_id")) prefs.getInt("rescan_id", 0) else null
        set(v) = prefs.edit().apply { if (v == null) remove("rescan_id") else putInt("rescan_id", v) }.apply()
    /** The numbers survive a disconnect and an account change: they are the server's, not the person's. */
    override var syncConfig: SyncConfig
        get() = try {
            prefs.getString("sync_config", null)?.let { SyncConfig.parse(JSONObject().put("fuentes", JSONObject(it))) } ?: SyncConfig()
        } catch (e: org.json.JSONException) {
            SyncConfig()
        }
        set(v) = prefs.edit().putString("sync_config", v.toJson().toString()).apply()
    override var diagnosticId: Int?
        get() = if (prefs.contains("diagnostic_id")) prefs.getInt("diagnostic_id", 0) else null
        set(v) = prefs.edit().apply { if (v == null) remove("diagnostic_id") else putInt("diagnostic_id", v) }.apply()
    override var lastSuccess: Instant?
        get() = instant("last_success")
        set(v) = putInstant("last_success", v)
    override var lastError: String?
        get() = prefs.getString("last_error", null)
        set(v) = prefs.edit().putString("last_error", v).apply()
    override var lastReportedError: String?
        get() = prefs.getString("last_reported_error", null)
        set(v) = prefs.edit().putString("last_reported_error", v).apply()

    override var connectedAt: Instant?
        get() = instant("connected_at")
        set(v) = putInstant("connected_at", v)
    override var origins: List<String>
        get() = prefs.getString("origins", null)?.let { s -> JSONArray(s).let { a -> List(a.length()) { a.getString(it) } } } ?: emptyList()
        set(v) = prefs.edit().putString("origins", JSONArray(v).toString()).apply()
    /** The connection key is a credential for uploads: stored encrypted like the session. */
    private val keyStore = AlmacenSesion(context.applicationContext, "sources_key", "valor", "ahi_conexion")
    override var connectionKey: String?
        get() = keyStore.leer()
        set(v) = if (v == null) keyStore.borrar() else keyStore.guardar(v)

    /** The «Connect your watch» offer was already shown for this account. Not part of the sync state: survives a plain disconnect. */
    override var offered: Boolean
        get() = prefs.getBoolean("offered", false)
        set(v) = prefs.edit().putBoolean("offered", v).apply()

    override var sleepSent: Boolean
        get() = prefs.getBoolean("sleep_sent", false)
        set(v) = prefs.edit().putBoolean("sleep_sent", v).apply()
    override var sleepKinds: String?
        get() = prefs.getString("sleep_kinds", null)
        set(v) = prefs.edit().putString("sleep_kinds", v).apply()
    override var sleepSignature: String?
        get() = prefs.getString("sleep_signature", null)
        set(v) = prefs.edit().putString("sleep_signature", v).apply()
    override var sleepDiagnostic: String?
        get() = prefs.getString("sleep_diagnostic", null)
        set(v) = prefs.edit().putString("sleep_diagnostic", v).apply()
    override var sleepLastSuccess: Instant?
        get() = instant("sleep_last_success")
        set(v) = putInstant("sleep_last_success", v)
    override var sleepError: String?
        get() = prefs.getString("sleep_error", null)
        set(v) = prefs.edit().putString("sleep_error", v).apply()

    override var reportedPermissions: String?
        get() = prefs.getString("reported_permissions", null)
        set(v) = prefs.edit().putString("reported_permissions", v).apply()

    private fun instant(key: String): Instant? = if (prefs.contains(key)) Instant.ofEpochMilli(prefs.getLong(key, 0)) else null
    private fun putInstant(key: String, v: Instant?) =
        prefs.edit().apply { if (v == null) remove(key) else putLong(key, v.toEpochMilli()) }.apply()
}
