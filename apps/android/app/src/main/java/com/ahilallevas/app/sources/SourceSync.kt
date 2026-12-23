package com.ahilallevas.app.sources

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.time.ZoneId

/** A new visible run or walk the server reported in the upload response (`avisar`). */
data class NewActivity(val type: String, val km: Double)

/** The server asked to read the last [days] days again; [id] only grows, each app obeys every id once. */
data class RescanRequest(val id: Int, val days: Int)

sealed class UploadResult {
    data class Ok(val notices: List<NewActivity>, val rescan: RescanRequest? = null, val config: SyncConfig? = null) : UploadResult()
    /** Network, server, rate limit or expired session: try again later, keep everything. */
    data class Retry(val code: String) : UploadResult()
    /** The server refused this body (4xx other than 401/429). */
    data class Rejected(val code: String) : UploadResult()
    /** 409 `otra_cuenta`: the connection key belongs to another account (or was revoked). Nothing was stored. */
    object OtherAccount : UploadResult()
}

fun interface Uploader {
    suspend fun upload(body: JSONObject): UploadResult
}

fun interface Notifier {
    fun show(items: List<NewActivity>)
}

/** What survives between runs. The real one is [PrefsSyncStore]. */
interface SyncStore {
    var connected: Boolean
    var token: String?
    /** The record kinds the stored token was taken for. */
    var tokenKinds: String?
    var sentIds: List<String>
    /** Re-read sessions modified since this instant (set after an expired token or a permission change). */
    var rescanSince: Instant?
    /** The pending [rescanSince] must re-read every session of the window, not only the ones modified since (a server request). */
    var rescanAll: Boolean
    /** The last server rescan id obeyed (or seen on the first connection); null = none yet. */
    var rescanId: Int?
    /** The last sync config the server sent (the compiled defaults until it does). */
    var syncConfig: SyncConfig
    /** The last server diagnostic id obeyed (or seen on the first connection); null = none yet. */
    var diagnosticId: Int?
    var lastSuccess: Instant?
    var lastError: String?
    var lastReportedError: String?
    /** When the person connected (shown on the connect screen). */
    var connectedAt: Instant?
    /** Packages (data origins) of the apps whose sessions were uploaded, newest last (shown on the connect screen). */
    var origins: List<String>
    /** Connection key of this phone's Health connection (sent as `X-Ahi-Conexion`); null until the server gave one. */
    var connectionKey: String?
    /** The first-start watch offer was shown for this account. Survives a plain disconnect; cleared on logout / other account. */
    var offered: Boolean

    /** A sleep upload got a 2xx since the sleep or HRV permission was (re)granted: from then on the window is short. */
    var sleepSent: Boolean
    /** The sleep/HRV permissions seen on the last run. */
    var sleepKinds: String?
    var sleepSignature: String?
    /** What the last delivered diagnostic said about sleep. */
    var sleepDiagnostic: String?
    var sleepLastSuccess: Instant?
    var sleepError: String?
    /** The granted permissions of the last diagnostic the server accepted (null = none yet). */
    var reportedPermissions: String?

    fun reset() {
        reportedPermissions = null
        sleepSent = false; sleepKinds = null; sleepSignature = null; sleepDiagnostic = null; sleepLastSuccess = null; sleepError = null
        connectionKey = null
        token = null; tokenKinds = null; sentIds = emptyList(); rescanSince = null; rescanAll = false; rescanId = null; diagnosticId = null; lastSuccess = null; lastError = null; lastReportedError = null
        connectedAt = null; origins = emptyList()
    }
}

data class DeviceInfo(val appVersion: String, val android: Int, val model: String)

sealed class RunResult {
    object NotConnected : RunResult()
    data class Failed(val code: String) : RunResult()
    /** The server said the key is of another account: the connection was dropped. */
    object OtherAccount : RunResult()
    /** The server's kill switch is on: nothing was read and nothing was uploaded. */
    object Paused : RunResult()
    data class Done(val sent: Int, val deleted: Int, val resting: Int, val sleep: Boolean = false) : RunResult()
}

/**
 * One sync run (docs/PLAN_FUENTES.md, F4): read what changed in Health Connect since the stored token, convert it and upload.
 * The token only moves forward after every batch got a 2xx, so a failed run reads the same changes again (the server is idempotent).
 * Workouts and sleep/HRV ([SleepSync]) each run when their own permission is there.
 */
class SourceSync(
    private val hc: HcGateway,
    private val store: SyncStore,
    private val uploader: Uploader,
    private val notifier: Notifier,
    private val device: DeviceInfo,
    private val zone: () -> ZoneId = { ZoneId.systemDefault() },
    private val now: () -> Instant = { Instant.now() },
    private val sleepUploader: Uploader? = null,
) {
    /** The sleep part of this run, for the diagnostic. */
    private class SleepRun(val stats: SleepStats, val signature: String, val error: String?, val changed: Boolean)

    private class Pending(
        val sessions: LinkedHashMap<String, HcSession> = LinkedHashMap(),
        val series: MutableList<HcChange.SeriesUpsert> = mutableListOf(),
        val resting: MutableList<HcResting> = mutableListOf(),
        val deleted: LinkedHashSet<String> = LinkedHashSet(),
    )

    /** Set when an answer carried a higher rescan id than the one obeyed: the run repeats once to re-read right away. */
    private var rescanRequested = false
    /** [SyncStore.rescanAll] as this run found it: one that turns on meanwhile came from the version check and is still to be done. */
    private var fullRescanAtStart = false
    /** The diagnostic id the server asked for during this run (or before it, learned by the version check); sent once the run is over. */
    private var diagnosticWanted: Int? = null
    private var sendingDiagnostic = false

    suspend fun run(): RunResult = lock.withLock { runLocked() }

    /** Only the diagnostic, and only when the granted permissions differ from what the web has; reads no health data. */
    suspend fun reportPermissions(): RunResult = lock.withLock {
        if (!store.connected) return@withLock RunResult.NotConnected
        if (!store.syncConfig.activa) return@withLock RunResult.Paused
        try {
            sendPermissionsIfChanged()
            RunResult.Done(0, 0, 0)
        } catch (e: CancellationException) {
            throw e
        } catch (e: OtherAccountException) {
            ConnectionLifecycle.signOut(store)
            RunResult.OtherAccount
        } catch (e: Exception) {
            RunResult.Failed(errorCode(e))
        }
    }

    /** The web decides its «missing permission» warnings from the last list it got, also when there is nothing to upload. */
    private suspend fun sendPermissionsIfChanged() {
        if (!hc.available()) return
        val granted = hc.granted()
        if (Diagnostics.permissions(granted).joinToString(",") == store.reportedPermissions) return
        val diag = diagnostic(granted, emptyList(), store.lastError, null)
        send(JSONObject().put("fuente", "hc").put("diagnostico", JSONObject(diag)))
    }

    private suspend fun runLocked(): RunResult {
        if (!store.connected) return RunResult.NotConnected
        if (!store.syncConfig.activa) return RunResult.Paused
        val previousError = store.lastError
        store.syncConfig.diagnosticId?.let { observeDiagnostic(it, connecting = store.token == null) }
        var result = try {
            attempt(previousError)
        } catch (e: OtherAccountException) {
            RunResult.OtherAccount
        } catch (e: Exception) {
            RunResult.Failed(errorCode(e))
        }
        if (result is RunResult.Done && rescanRequested) {   // the server asked for a re-read during this run: do it now, once
            rescanRequested = false
            result = try {
                attempt(store.lastError)
            } catch (e: OtherAccountException) {
                RunResult.OtherAccount
            } catch (e: Exception) {
                RunResult.Failed(errorCode(e))
            }
        }
        val outcome = result
        if (outcome is RunResult.Failed) store.lastError = outcome.code
        if (outcome !is RunResult.OtherAccount) {
            try {
                sendWantedDiagnostic()
                sendPermissionsIfChanged()
            } catch (e: CancellationException) {
                throw e
            } catch (e: OtherAccountException) {
                result = RunResult.OtherAccount
            } catch (e: Exception) {
                // not stored as reported: the next run tries again; the run's own result stands
            }
        }
        if (result is RunResult.OtherAccount) ConnectionLifecycle.signOut(store)   // after this, no run uploads anything
        return result
    }

    private suspend fun attempt(previousError: String?): RunResult {
        if (!store.syncConfig.activa) return RunResult.Paused   // the server turned it off during this run
        if (!hc.available()) return RunResult.Failed("hc_unavailable")
        val granted = hc.granted()
        if (granted.none { it in Permissions.USEFUL }) return RunResult.Failed("no_permission")
        val sleep = syncSleep(granted)
        var result: RunResult = if (Kind.SESSION.permission in granted) {
            syncWorkouts(previousError, granted, sleep)
        } else {
            RunResult.Done(0, 0, 0)
        }
        if (result !is RunResult.Done) return result
        if (sleep != null) {
            reportSleep(granted, sleep)
            result = result.copy(sleep = sleep.changed)
        }
        return result
    }

    private suspend fun syncSleep(granted: Set<String>): SleepRun? {
        val kinds = Permissions.kindsOf(granted).filter { !it.inToken }.map { it.name }.sorted()
        val before = store.sleepKinds?.split(",").orEmpty()
        if (kinds.any { it !in before }) store.sleepSent = false   // newly granted: read the whole history again
        store.sleepKinds = kinds.joinToString(",")
        val uploader = sleepUploader
        if (kinds.isEmpty() || uploader == null) {
            store.sleepError = null
            return null
        }
        val out = SleepSync(hc, store, uploader, zone, now).run(granted)
        if (out.otherAccount) throw OtherAccountException()
        val stats = out.stats ?: SleepStats(0, emptyList(), emptyList(), 0)
        val apps = stats.origins.map { it.substringBeforeLast(':') }.sorted()
        val signature = listOf(granted.sorted(), stats.types, apps, store.sleepError).joinToString("|")
        return SleepRun(stats, signature, store.sleepError, out.changed)
    }

    /** A diagnostic on its own when what it says about sleep changed and no workout upload carried it. */
    private suspend fun reportSleep(granted: Set<String>, sleep: SleepRun) {
        if (store.sleepDiagnostic == sleep.signature) return
        val diag = diagnostic(granted, emptyList(), store.lastError, sleep)
        if (send(JSONObject().put("fuente", "hc").put("diagnostico", JSONObject(diag))) is UploadResult.Ok) {
            store.sleepDiagnostic = sleep.signature
        }
    }

    private fun diagnostic(granted: Set<String>, activities: List<StdActivity>, error: String?, sleep: SleepRun?) =
        Diagnostics.build(device, granted, Permissions.BACKGROUND in granted, activities, error ?: sleep?.error, sleep?.stats)

    private suspend fun syncWorkouts(previousError: String?, granted: Set<String>, sleep: SleepRun?): RunResult {
        val config = store.syncConfig   // frozen for this run
        val kinds = Permissions.kindsOf(granted).filter { it.inToken }.toSet()
        val t = now()
        val kindsKey = kinds.map { it.name }.sorted().joinToString(",")
        val stored = store.token
        if (stored == null) {   // first run after connecting: from now on only, no history
            store.token = hc.newToken(kinds)
            store.tokenKinds = kindsKey
            store.lastSuccess = t
            store.rescanSince = null
            store.rescanAll = false
            val diag = diagnostic(granted, emptyList(), previousError, sleep)
            val r = send(JSONObject().put("fuente", "hc").put("diagnostico", JSONObject(diag)), connecting = true)
            if (r is UploadResult.Ok) store.sleepDiagnostic = sleep?.signature
            return RunResult.Done(0, 0, 0)
        }
        var token: String = stored
        var rescan = store.rescanSince
        val rescanAll = store.rescanAll
        fullRescanAtStart = rescanAll
        val since = store.lastSuccess ?: t
        if (store.tokenKinds != kindsKey) {   // permissions changed: the old token does not cover the new kinds
            rescan = rescan ?: since
            token = hc.newToken(kinds)
            store.token = token; store.tokenKinds = kindsKey; store.rescanSince = rescan
        }
        val pending = Pending()
        var pages = 0
        while (pages++ < MAX_PAGES) {
            val page = hc.changes(token)
            if (page.expired) {   // the gap is lost: new token now, and sessions modified since the last good run are re-read
                rescan = rescan ?: since
                token = hc.newToken(kinds)
                store.token = token; store.tokenKinds = kindsKey; store.rescanSince = rescan
                break
            }
            collect(page.changes, pending)
            token = page.next
            if (!page.hasMore) break
        }
        if (rescan != null) {
            var from = maxOf(rescan, t.minus(Duration.ofDays(config.maxRescanDays.toLong())))
            if (rescanAll) {   // asked by the server: the sessions were not modified, so read them all, but never from before connecting
                store.connectedAt?.let { from = maxOf(from, it) }
                hc.sessionsBetween(from, t).forEach { pending.sessions[it.id] = it }
            } else {
                hc.sessionsModifiedSince(from, t).forEach { pending.sessions[it.id] = it }
            }
            if (Kind.RESTING in kinds) pending.resting += hc.restingSince(from, t)
        }
        for (s in pending.series.flatMap { hc.sessionsOverlapping(it.origin, it.from, it.to) }) pending.sessions[s.id] = s
        pending.deleted.removeAll(pending.sessions.keys)

        val z = zone()
        val activities = pending.sessions.values.sortedBy { it.start }.mapNotNull { s ->
            val distance = if (Kind.DISTANCE in kinds) hc.distanceM(s) else null
            val samples = if (Kind.HEART_RATE in kinds) hc.heartSamples(s) else emptyList()
            StandardConverter.activity(s, distance, samples, z, t, config.minBpm.toLong(), config.maxBpm.toLong())
        }
        val sent = store.sentIds.toSet()
        val deleted = pending.deleted.filter { it in sent }
        val resting = StandardConverter.resting(pending.resting, z, config.minBpm.toLong(), config.maxBpm.toLong()).takeLast(MAX_RESTING)

        val errorChanged = previousError != null && previousError != store.lastReportedError
        if (activities.isEmpty() && deleted.isEmpty() && resting.isEmpty() && !errorChanged) {
            finish(token, emptyList(), emptyList())
            return RunResult.Done(0, 0, 0)
        }
        val diag = diagnostic(granted, activities, previousError, sleep)
        var uploaded = emptyList<StdActivity>()
        var first = true
        val chunks = activities.chunked(config.batch).ifEmpty { listOf(emptyList()) }
        for (chunk in chunks) {
            val body = JSONObject().put("fuente", "hc").put("actividades", JSONArray(chunk.map { it.json() }))
            if (first) {
                body.put("borradas", JSONArray(deleted)).put("reposo", JSONArray(resting)).put("diagnostico", JSONObject(diag))
                first = false
            }
            when (val r = send(body)) {
                is UploadResult.Ok -> uploaded = uploaded + chunk
                is UploadResult.Retry -> return RunResult.Failed(r.code)
                UploadResult.OtherAccount -> throw OtherAccountException()
                is UploadResult.Rejected -> {
                    // One bad item must not block the rest forever: send them one by one and drop the refused ones.
                    store.lastError = r.code
                    if (chunk.size > 1) {
                        for (one in chunk) {
                            when (val r1 = send(JSONObject().put("fuente", "hc").put("actividades", JSONArray().put(one.json())))) {
                                is UploadResult.Ok -> uploaded = uploaded + one
                                is UploadResult.Retry -> return RunResult.Failed(r1.code)
                                is UploadResult.Rejected -> store.lastError = r1.code
                                UploadResult.OtherAccount -> throw OtherAccountException()
                            }
                        }
                    }
                }
            }
        }
        store.lastReportedError = store.lastError ?: previousError
        store.sleepDiagnostic = sleep?.signature
        finish(token, uploaded, deleted)
        return RunResult.Done(uploaded.size, deleted.size, resting.size)
    }

    private fun collect(changes: List<HcChange>, p: Pending) {
        for (c in changes) when (c) {
            is HcChange.SessionUpsert -> p.sessions[c.session.id] = c.session
            is HcChange.SeriesUpsert -> p.series += c
            is HcChange.RestingUpsert -> p.resting += c.resting
            is HcChange.Deleted -> p.deleted += c.recordId
        }
    }

    private class OtherAccountException : Exception()

    /** [connecting]: the first run after connecting, which only remembers the server's rescan id (there is no history to re-read). */
    private suspend fun send(body: JSONObject, connecting: Boolean = false): UploadResult {
        val r = uploader.upload(body)
        if (r is UploadResult.OtherAccount) throw OtherAccountException()
        if (r is UploadResult.Ok) r.config?.takeIf { it.fromServer }?.let {
            store.syncConfig = it
            it.diagnosticId?.let { id -> observeDiagnostic(id, connecting) }
        }
        if (r is UploadResult.Ok) r.rescan?.let { obey(it, connecting) }
        if (r is UploadResult.Ok) body.optJSONObject("diagnostico")?.getJSONArray("permisos")?.let { sent ->
            store.reportedPermissions = List(sent.length()) { sent.getString(it) }.joinToString(",")
        }
        if (r is UploadResult.Ok && r.notices.isNotEmpty()) notifier.show(r.notices)   // right away: a retry will not report them again
        return r
    }

    private fun observeDiagnostic(id: Int, connecting: Boolean) {
        if (!sendingDiagnostic && DiagnosticRule.observe(store, id, connecting)) diagnosticWanted = id
    }

    /** The server asked for a diagnostic: one upload with no activities, reusing the usual builder. The id is kept only if it got through. */
    private suspend fun sendWantedDiagnostic() {
        val id = diagnosticWanted ?: return
        diagnosticWanted = null
        if (!hc.available()) return
        val diag = diagnostic(hc.granted(), emptyList(), store.lastError, null)
        sendingDiagnostic = true
        try {
            val sent = send(JSONObject().put("fuente", "hc").put("actividades", JSONArray()).put("diagnostico", JSONObject(diag)))
            if (sent is UploadResult.Ok) store.diagnosticId = maxOf(store.diagnosticId ?: id, id)
        } finally {
            sendingDiagnostic = false
        }
    }

    private fun obey(request: RescanRequest, connecting: Boolean) {
        if (connecting || store.token == null) {
            RescanRule.remember(store, request)
            return
        }
        if (RescanRule.apply(store, request, now())) rescanRequested = true
    }

    /** Everything went through: move the token forward (it is already in `store` when it was just taken). */
    private fun finish(token: String, uploaded: List<StdActivity>, deleted: List<String>) {
        store.token = token
        store.sentIds = (store.sentIds.filter { it !in deleted } + uploaded.map { it.id }).distinct().takeLast(MAX_SENT)
        val arrivedMeanwhile = store.rescanAll && !fullRescanAtStart   // obeyed by the version check while this run was working
        if (!rescanRequested && !arrivedMeanwhile) {   // a rescan the server just asked for during this run is still to be done
            store.rescanSince = null
            store.rescanAll = false
        }
        store.lastSuccess = now()
        store.origins = (store.origins + uploaded.map { it.app }).distinct().takeLast(MAX_ORIGINS)
        if (store.lastError != null && store.lastError == store.lastReportedError) store.lastError = null
    }

    companion object {
        fun errorCode(e: Exception): String = when (e) {
            is SecurityException -> "security"
            is java.io.IOException -> "io"
            else -> e.javaClass.simpleName.take(40).ifEmpty { "error" }
        }

        const val MAX_PAGES = 50
        const val MAX_RESTING = 400
        const val MAX_SENT = 1000
        const val MAX_ORIGINS = 10
        private val lock = Mutex()   // the periodic worker and the «app opened» run never overlap
    }
}

/** The one rule for a server «read the last days again» order, shared by the upload answer and the version check. */
object RescanRule {
    /** Only remember the id (first connection: there is no history to re-read). */
    fun remember(store: SyncStore, request: RescanRequest) {
        val seen = store.rescanId
        if (seen == null || request.id > seen) store.rescanId = request.id
    }

    /** Connected and the id is higher than the one obeyed: schedule the full-window re-read and store the id. True = obeyed. */
    fun apply(store: SyncStore, request: RescanRequest, now: Instant): Boolean {
        val seen = store.rescanId
        if (seen != null && request.id <= seen) return false
        val start = now.minus(Duration.ofDays(request.days.toLong()))
        store.rescanSince = store.rescanSince?.let { minOf(it, start) } ?: start
        store.rescanAll = true
        store.rescanId = request.id
        return true
    }

    /** The `releer` of a `GET /api/app/version` body. True = a re-read is now pending and a sync should start. Not connected = nothing. */
    fun fromVersionBody(store: SyncStore, body: String, now: Instant): Boolean {
        if (!store.connected || store.token == null) return false
        val parsed = try {
            com.ahilallevas.app.ApiApp.releerDe(JSONObject(body))
        } catch (e: org.json.JSONException) {
            null
        } ?: return false
        return apply(store, RescanRequest(parsed.first, parsed.second), now)
    }
}
