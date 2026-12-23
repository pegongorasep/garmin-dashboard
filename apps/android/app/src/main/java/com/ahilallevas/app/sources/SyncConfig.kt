package com.ahilallevas.app.sources

import com.ahilallevas.app.ApiApp
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

/**
 * What the server decides about the sync (`fuentes` in the version check and in every upload answer, docs/PLAN_APP_OBEDECE.md).
 * Every number is clamped to a safe range; a missing or malformed one is the compiled default, unknown keys are ignored.
 */
data class SyncConfig(
    /** false = the kill switch: read nothing from Health Connect and upload nothing. */
    val activa: Boolean = true,
    val maxRescanDays: Int = DEFAULT_RESCAN_DAYS,
    val batch: Int = DEFAULT_BATCH,
    val periodicMinutes: Int = DEFAULT_PERIODIC_MINUTES,
    val minBpm: Int = DEFAULT_MIN_BPM,
    val maxBpm: Int = DEFAULT_MAX_BPM,
    /** Metadata names the server wants; Health Connect has no metadata bag, so Android keeps the list and sends none. */
    val extras: List<String> = emptyList(),
    /** The «read the last days again» order: `fuentes.releer`, else the top-level `releer`. Not stored with the numbers. */
    val rescan: RescanRequest? = null,
    /** The «send a diagnostic now» order id. Not stored with the numbers. */
    val diagnosticId: Int? = null,
    /** The answer carried a `fuentes` object (false = old server or an answer without it: keep what was stored). */
    val fromServer: Boolean = false,
) {
    /** The part that is kept between runs, in the same shape the server sends it (the diagnostic id too: a version check may learn it, a run obeys it). */
    fun toJson(): JSONObject = JSONObject()
        .put("activa", activa)
        .put("max_dias_releer", maxRescanDays)
        .put("lote", batch)
        .put("cada_min", periodicMinutes)
        .put("fc_min", minBpm)
        .put("fc_max", maxBpm)
        .put("extras", JSONArray(extras))
        .apply { diagnosticId?.let { put("diagnostico", JSONObject().put("id", it)) } }

    companion object {
        const val DEFAULT_RESCAN_DAYS = 30
        const val DEFAULT_BATCH = 20
        const val DEFAULT_PERIODIC_MINUTES = 15
        const val DEFAULT_MIN_BPM = 25
        const val DEFAULT_MAX_BPM = 250
        private const val MAX_EXTRAS = 20
        private const val MAX_EXTRA_NAME = 80

        /** [root] is a whole answer body: `fuentes` inside it, `releer` at the top as the fallback. */
        fun parse(root: JSONObject): SyncConfig {
            val f = root.optJSONObject("fuentes")
            val rescan = (f?.let { ApiApp.releerDe(it) } ?: ApiApp.releerDe(root))?.let { RescanRequest(it.first, it.second) }
            if (f == null) return SyncConfig(rescan = rescan)
            var minBpm = number(f, "fc_min", DEFAULT_MIN_BPM, 20, 260)
            var maxBpm = number(f, "fc_max", DEFAULT_MAX_BPM, 20, 260)
            if (minBpm >= maxBpm) {
                minBpm = DEFAULT_MIN_BPM
                maxBpm = DEFAULT_MAX_BPM
            }
            return SyncConfig(
                activa = f.opt("activa") as? Boolean ?: true,
                maxRescanDays = number(f, "max_dias_releer", DEFAULT_RESCAN_DAYS, 1, 90),
                batch = number(f, "lote", DEFAULT_BATCH, 1, 50),
                periodicMinutes = number(f, "cada_min", DEFAULT_PERIODIC_MINUTES, 15, 1440),
                minBpm = minBpm,
                maxBpm = maxBpm,
                extras = names(f.optJSONArray("extras")),
                rescan = rescan,
                diagnosticId = (f.optJSONObject("diagnostico")?.opt("id") as? Number)?.toInt()?.takeIf { it >= 0 },
                fromServer = true,
            )
        }

        private fun number(o: JSONObject, key: String, default: Int, min: Int, max: Int): Int =
            ((o.opt(key) as? Number)?.toDouble()?.toInt() ?: default).coerceIn(min, max)

        private fun names(a: JSONArray?): List<String> {
            if (a == null) return emptyList()
            val all = List(a.length()) { a.opt(it) }.filterIsInstance<String>()
            return all.filter { it.isNotEmpty() && it.length <= MAX_EXTRA_NAME }.take(MAX_EXTRAS)
        }
    }
}

/** What the version check does with the `fuentes` of its answer: keep the numbers, remember or obey the orders. */
object VersionOrders {
    /** True = a sync should start now (a re-read or a diagnostic is pending, and the kill switch is off). Not connected = only the numbers are kept. */
    fun fromVersionBody(store: SyncStore, body: String, now: Instant): Boolean {
        val config = try {
            SyncConfig.parse(JSONObject(body))
        } catch (e: org.json.JSONException) {
            return false
        }
        if (config.fromServer) store.syncConfig = config
        if (!store.connected || store.token == null) return false
        var start = config.rescan?.let { RescanRule.apply(store, it, now) } ?: false
        if (config.diagnosticId?.let { DiagnosticRule.observe(store, it, connecting = false) } == true) start = true
        return start && store.syncConfig.activa
    }
}

/** The one rule for a server «send a diagnostic now» order: same shape as [RescanRule], shared by the upload answer and the version check. */
object DiagnosticRule {
    /**
     * True = this id is higher than the one obeyed, the phone is connected and a diagnostic is due. The id is only stored by the sync, once
     * the diagnostic went out. A first connection ([connecting] or no token yet) only remembers the id: there is nothing to report on.
     */
    fun observe(store: SyncStore, id: Int, connecting: Boolean): Boolean {
        if (connecting || store.token == null) {
            val seen = store.diagnosticId
            if (seen == null || id > seen) store.diagnosticId = id
            return false
        }
        val seen = store.diagnosticId
        return seen == null || id > seen
    }
}
