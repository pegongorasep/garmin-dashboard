package com.ahilallevas.app.sources

import androidx.health.connect.client.records.SleepSessionRecord
import kotlinx.coroutines.CancellationException
import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.temporal.ChronoUnit

/** A sleep session as Health Connect stores it; no stages means only the start and end are known. */
data class HcSleep(val start: Instant, val end: Instant, val origin: String, val stages: List<HcStage>)

data class HcStage(val type: Int, val start: Instant, val end: Instant)

data class HcHrv(val time: Instant, val ms: Double)

/** One `sueno` entry of the body: `[tipo, start, end, app]`. */
data class SleepInterval(val type: String, val start: Long, val end: Long, val app: String)

/** The sleep part of the diagnostic. */
data class SleepStats(val sessions: Int, val types: List<String>, val origins: List<String>, val samples: Int)

/** The pure parts of the sleep and HRV upload (`POST /api/app/sueno`, docs/PLAN_SUENO.md). */
object SleepConverter {
    const val FIRST_DAYS = 30L
    const val NEXT_DAYS = 3L
    const val MAX_ITEMS = 6000
    const val MAX_APP = 80

    /** Start of the window: 30 days until one upload succeeded (all Health Connect lets a new app read), then 3. */
    fun from(now: Instant, sentBefore: Boolean): Instant =
        now.minus(Duration.ofDays(if (sentBefore) NEXT_DAYS else FIRST_DAYS)).truncatedTo(ChronoUnit.SECONDS)

    fun typeName(stage: Int): String = when (stage) {
        SleepSessionRecord.STAGE_TYPE_LIGHT -> "ligero"
        SleepSessionRecord.STAGE_TYPE_DEEP -> "profundo"
        SleepSessionRecord.STAGE_TYPE_REM -> "rem"
        SleepSessionRecord.STAGE_TYPE_AWAKE, SleepSessionRecord.STAGE_TYPE_AWAKE_IN_BED, SleepSessionRecord.STAGE_TYPE_OUT_OF_BED -> "despierto"
        else -> "dormido"
    }

    fun intervals(sessions: List<HcSleep>): List<SleepInterval> = sessions.flatMap { s ->
        val app = s.origin.take(MAX_APP)
        if (s.stages.isEmpty()) listOf(SleepInterval("dormido", s.start.epochSecond, s.end.epochSecond, app))
        else s.stages.map { SleepInterval(typeName(it.type), it.start.epochSecond, it.end.epochSecond, app) }
    }.filter { it.end > it.start }.sortedBy { it.start }

    fun hrv(samples: List<HcHrv>): List<Pair<Long, Double>> =
        samples.filter { it.ms > 0 }.map { it.time.epochSecond to Math.round(it.ms * 10) / 10.0 }.sortedBy { it.first }

    /**
     * The request body, or null when there is nothing to send. Past the server limit the oldest entries are left out and
     * `desde` moves forward, so it never claims a window that was not sent complete.
     */
    fun body(from: Instant, zone: ZoneId, sleep: List<SleepInterval>, hrv: List<Pair<Long, Double>>): JSONObject? {
        if (sleep.isEmpty() && hrv.isEmpty()) return null
        var since = from
        if (sleep.size > MAX_ITEMS) since = maxOf(since, Instant.ofEpochSecond(sleep[sleep.size - MAX_ITEMS].start))
        if (hrv.size > MAX_ITEMS) since = maxOf(since, Instant.ofEpochSecond(hrv[hrv.size - MAX_ITEMS].first))
        val cut = since > from
        val keptSleep = sleep.filter { !cut || it.start >= since.epochSecond }.takeLast(MAX_ITEMS)
        val keptHrv = hrv.filter { !cut || it.first >= since.epochSecond }.takeLast(MAX_ITEMS)
        return JSONObject()
            .put("fuente", "hc")
            .put("zona", zone.id)
            .put("desde", since.toString())
            .put("sueno", JSONArray(keptSleep.map { JSONArray().put(it.type).put(it.start).put(it.end).put(it.app) }))
            .put("vfc", JSONArray(keptHrv.map { JSONArray().put(it.first).put(it.second) }))
            .put("vfc_tipo", "rmssd")
    }

    fun stats(sessions: List<HcSleep>, intervals: List<SleepInterval>, samples: Int) = SleepStats(
        sessions.size,
        intervals.map { it.type }.distinct().sorted(),
        sessions.groupingBy { it.origin }.eachCount().entries.sortedByDescending { it.value }.take(5)
            .map { "${it.key.takeLast(70)}:${it.value}" },
        samples,
    )
}

/**
 * The sleep and HRV half of a sync run: reads the whole window every time (no changes token, the server ignores what it
 * already has) and uploads it. It never throws for its own failures, so it never stops the workouts.
 */
class SleepSync(
    private val hc: HcGateway,
    private val store: SyncStore,
    private val uploader: Uploader,
    private val zone: () -> ZoneId,
    private val now: () -> Instant,
) {
    /** [changed]: the server got data that differs from the last upload. */
    data class Outcome(val stats: SleepStats?, val changed: Boolean, val otherAccount: Boolean = false)

    suspend fun run(granted: Set<String>): Outcome {
        val t = now()
        val from = SleepConverter.from(t, store.sleepSent)
        var stats: SleepStats? = null
        return try {
            val sessions = if (Kind.SLEEP.permission in granted) hc.sleepSessions(from, t) else emptyList()
            val samples = if (Kind.HRV.permission in granted) hc.hrvSamples(from, t) else emptyList()
            val intervals = SleepConverter.intervals(sessions)
            val hrv = SleepConverter.hrv(samples)
            stats = SleepConverter.stats(sessions, intervals, hrv.size)
            val body = SleepConverter.body(from, zone(), intervals, hrv)
            if (body == null) {
                succeeded()
                Outcome(stats, false)
            } else when (val r = uploader.upload(body)) {
                is UploadResult.Ok -> {
                    val signature = "${body.getJSONArray("sueno")}${body.getJSONArray("vfc")}".hashCode().toString()
                    val changed = signature != store.sleepSignature
                    store.sleepSignature = signature
                    store.sleepSent = true
                    succeeded()
                    Outcome(stats, changed)
                }
                is UploadResult.Retry -> failed(r.code, stats)
                is UploadResult.Rejected -> failed(r.code, stats)
                UploadResult.OtherAccount -> Outcome(stats, false, otherAccount = true)
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            failed(SourceSync.errorCode(e), stats)
        }
    }

    private fun succeeded() {
        store.sleepError = null
        store.sleepLastSuccess = now()
    }

    private fun failed(code: String, stats: SleepStats?): Outcome {
        store.sleepError = code
        return Outcome(stats, false)
    }
}
