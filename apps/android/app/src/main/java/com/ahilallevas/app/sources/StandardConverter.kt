package com.ahilallevas.app.sources

import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit

/** One activity in the standard upload format (web/sources/standard.py). */
data class StdActivity(
    val id: String,
    val start: String,
    val end: String,
    val zone: String,
    val type: String,
    val distanceM: Long?,
    val durationS: Long,
    val app: String,
    val hrAvg: Int?,
    val hrMax: Int?,
    /** (seconds since the start, bpm). */
    val hr: List<Pair<Long, Int>>,
    /** Seconds paused, 0 = none known (the key is then left out). */
    val pausedS: Long = 0,
    val pauseSegments: Int = 0,
    val segments: Int = 0,
    /** The platform's own exercise type code (Health Connect `exerciseType`); `type` is our reading of it. */
    val rawType: Int = 0,
    /** Pauses as (from_s, to_s) seconds from the start: clipped, merged, sorted, at most [StandardConverter.MAX_PAUSES]. */
    val pauseList: List<Pair<Long, Long>> = emptyList(),
) {
    fun json(): JSONObject = JSONObject().apply {
        put("id", id)
        put("inicio", start)
        put("fin", end)
        put("zona", zone)
        put("tipo", type)
        put("distancia_m", distanceM ?: JSONObject.NULL)
        put("duracion_s", durationS)
        put("app", app)
        put("tipo_origen", rawType)
        if (pauseList.isNotEmpty()) put("pausas", JSONArray().also { a -> pauseList.forEach { (from, to) -> a.put(JSONArray().put("pausa").put(from).put(to)) } })
        if (pausedS > 0) put("pausa_s", pausedS)
        put("fc_prom", hrAvg ?: JSONObject.NULL)
        put("fc_max", hrMax ?: JSONObject.NULL)
        if (hr.isNotEmpty()) put("fc", JSONArray().also { a -> hr.forEach { (t, b) -> a.put(JSONArray().put(t).put(b)) } })
    }

    /** Heart rate samples per minute of the session (for the diagnostic). */
    fun hrPerMinute(): Double? =
        if (hr.isEmpty() || durationS <= 0) null else hr.size / (durationS / 60.0)
}

/** Pure conversion from Health Connect data to the standard format. Every rule mirrors the server validation: one bad item would reject the batch. */
object StandardConverter {
    const val MAX_SAMPLES = 20_000
    const val MIN_BPM = 25L
    const val MAX_BPM = 250L
    const val MAX_DURATION_S = 24 * 3600L
    const val MAX_DISTANCE_M = 1_000_000.0
    const val MAX_APP = 100
    const val MAX_ID = 128
    private val NEEDS_DISTANCE = setOf("correr", "caminar")

    /** Null = the session cannot be sent (no distance for a run/walk, absurd length, future...). */
    fun activity(
        s: HcSession, distanceM: Double?, samples: List<HrSample>, zone: ZoneId, now: Instant, minBpm: Long = MIN_BPM, maxBpm: Long = MAX_BPM,
    ): StdActivity? {
        val span = Duration.between(s.start, s.end).seconds
        if (span <= 0 || span > MAX_DURATION_S || s.start.isAfter(now.plus(Duration.ofHours(23))) || s.id.isBlank() || s.id.length > MAX_ID) return null
        val type = ExerciseTypes.typeKey(s.exerciseType)
        val distance = distanceM?.takeIf { it > 0 && it <= MAX_DISTANCE_M }?.let { Math.round(it) }
        if (type in NEEDS_DISTANCE && (distance == null || distance <= 0)) return null
        val points = heartPoints(samples, s.start, s.end, minBpm, maxBpm)
        val bpm = points.map { it.second }
        return StdActivity(
            id = s.id,
            start = iso(s.start, s.startOffset, zone),
            end = iso(s.end, s.endOffset, zone),
            zone = zone.id,
            type = type,
            distanceM = distance,
            durationS = span,
            app = s.origin.take(MAX_APP),
            hrAvg = if (bpm.isEmpty()) null else Math.round(bpm.average()).toInt(),
            hrMax = bpm.maxOrNull(),
            hr = points,
            pausedS = s.pausedS.coerceIn(0, span),
            pauseSegments = s.pauseSegments,
            segments = s.segments,
            rawType = s.exerciseType,
            pauseList = pauseList(s.start, s.end, s.pauses),
        )
    }

    const val MAX_PAUSES = 200

    /** Pauses as whole seconds from the start: clipped to the session, overlapping or touching ones merged, sorted, from < to. */
    fun pauseList(start: Instant, end: Instant, pauses: List<Pair<Instant, Instant>>): List<Pair<Long, Long>> {
        val merged = mutableListOf<Pair<Instant, Instant>>()
        for ((a, b) in pauses.map { maxOf(it.first, start) to minOf(it.second, end) }.filter { it.second.isAfter(it.first) }.sortedBy { it.first }) {
            val last = merged.lastOrNull()
            if (last != null && !a.isAfter(last.second)) merged[merged.size - 1] = last.first to maxOf(last.second, b) else merged += a to b
        }
        return merged
            .map { Duration.between(start, it.first).seconds to Duration.between(start, it.second).seconds }
            .filter { it.first < it.second }
            .take(MAX_PAUSES)
    }

    /** Seconds covered by [pauses] inside [start, end]: each clipped to the session, overlaps counted once. */
    fun pausedSeconds(start: Instant, end: Instant, pauses: List<Pair<Instant, Instant>>): Long {
        var total = 0L
        var coveredUntil = start
        for ((a, b) in pauses.sortedBy { it.first }) {
            val from = maxOf(a, coveredUntil)
            val to = minOf(b, end)
            if (to.isAfter(from)) {
                total += Duration.between(from, to).seconds
                coveredUntil = to
            }
        }
        return total
    }

    /** Samples inside the session, valid bpm only, sorted, one per second at most, thinned to the server limit. */
    fun heartPoints(
        samples: List<HrSample>, start: Instant, end: Instant, minBpm: Long = MIN_BPM, maxBpm: Long = MAX_BPM,
    ): List<Pair<Long, Int>> {
        val inside = samples.asSequence()
            .filter { it.bpm in minBpm..maxBpm && !it.time.isBefore(start) && !it.time.isAfter(end) }
            .map { Duration.between(start, it.time).seconds to it.bpm.toInt() }
            .sortedBy { it.first }
            .distinctBy { it.first }
            .toList()
        if (inside.size <= MAX_SAMPLES) return inside
        val step = (inside.size + MAX_SAMPLES - 1) / MAX_SAMPLES
        return inside.filterIndexed { i, _ -> i % step == 0 }
    }

    /** Daily resting heart rate: the last valid reading of each local day. */
    fun resting(records: List<HcResting>, zone: ZoneId, minBpm: Long = MIN_BPM, maxBpm: Long = MAX_BPM): List<JSONObject> =
        records.filter { it.bpm in minBpm..maxBpm }
            .groupBy { it.time.atZone(it.offset ?: zone.rules.getOffset(it.time)).toLocalDate() }
            .map { (day, list) -> JSONObject().put("fecha", day.toString()).put("bpm", list.maxByOrNull { it.time }!!.bpm) }
            .sortedBy { it.getString("fecha") }

    fun iso(t: Instant, offset: ZoneOffset?, zone: ZoneId): String =
        t.truncatedTo(ChronoUnit.SECONDS).atOffset(offset ?: zone.rules.getOffset(t)).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)
}
