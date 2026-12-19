package com.ahilallevas.app.sources.probe

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.DistanceRecord
import androidx.health.connect.client.records.ExerciseRouteResult
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.RestingHeartRateRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.records.TotalCaloriesBurnedRecord
import androidx.health.connect.client.records.metadata.Metadata
import androidx.health.connect.client.aggregate.AggregateMetric
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlin.reflect.KClass

/**
 * Reads Health Connect and returns a plain-text report (experiment E1, docs/REQUISITOS_FUENTES.md).
 * Android-view free on purpose, so it can move to src/main/.../sources later.
 */
class HealthConnectProbe(
    private val client: HealthConnectClient,
    private val zone: ZoneId = ZoneId.systemDefault(),
    private val now: () -> Instant = { Instant.now() },
) {
    suspend fun report(sessionDays: Long = 60, restingDays: Long = 14): String {
        val out = StringBuilder()
        val granted = client.permissionController.getGrantedPermissions()
        out.appendLine("PERMISSIONS (${granted.size}/${PERMISSIONS.size} granted)")
        PERMISSIONS.forEach { out.appendLine("  ${if (it in granted) "OK " else "NO "} ${it.substringAfterLast('.')}") }
        out.appendLine()
        val end = now()
        out.appendLine("EXERCISE SESSIONS (last $sessionDays days, newest first)")
        out.appendLine(attempt { sessions(end.minus(Duration.ofDays(sessionDays)), end) })
        out.appendLine()
        out.appendLine("RESTING HEART RATE (last $restingDays days)")
        out.appendLine(attempt { resting(end.minus(Duration.ofDays(restingDays)), end) })
        return out.toString()
    }

    private suspend fun attempt(block: suspend () -> String): String =
        try { block() } catch (e: Exception) { "ERROR: ${e.javaClass.simpleName}: ${e.message}" }

    private suspend fun <T : androidx.health.connect.client.records.Record> readAll(
        type: KClass<T>, from: Instant, to: Instant,
    ): List<T> {
        val all = mutableListOf<T>()
        var token: String? = null
        do {
            val page = client.readRecords(ReadRecordsRequest(type, TimeRangeFilter.between(from, to), pageSize = 1000, pageToken = token))
            all += page.records
            token = page.pageToken.takeIf { page.records.isNotEmpty() }
        } while (token != null)
        return all
    }

    private suspend fun sessions(from: Instant, to: Instant): String {
        val list = readAll(ExerciseSessionRecord::class, from, to).sortedByDescending { it.startTime }
        if (list.isEmpty()) return "(no sessions)"
        val out = StringBuilder("${list.size} sessions\n")
        for (s in list) out.appendLine(describe(s))
        return out.toString().trimEnd()
    }

    private suspend fun describe(s: ExerciseSessionRecord): String {
        val window = TimeRangeFilter.between(s.startTime, s.endTime)
        val distance = attempt {
            val r = client.aggregate(AggregateRequest(setOf(DistanceRecord.DISTANCE_TOTAL), window))
            r[DistanceRecord.DISTANCE_TOTAL]?.inMeters?.let { "%.0f m".format(it) } ?: "none"
        }
        val hr = attempt { heartRate(s.startTime, s.endTime) }
        val route = when (val r = s.exerciseRouteResult) {
            is ExerciseRouteResult.Data -> "yes, ${r.exerciseRoute.route.size} points"
            is ExerciseRouteResult.ConsentRequired -> "consent required"
            else -> "no"
        }
        val delay = Duration.between(s.endTime, s.metadata.lastModifiedTime)
        val title = s.title ?: "-"
        return buildString {
            appendLine("- ${local(s.startTime)} -> ${local(s.endTime, timeOnly = true)}  " +
                "${exerciseTypeName(s.exerciseType)}  \"$title\"")
            appendLine("    source: ${s.metadata.dataOrigin.packageName}  recording: ${recordingMethod(s.metadata.recordingMethod)}")
            appendLine("    distance: $distance")
            appendLine("    heart rate: $hr")
            appendLine("    route: $route")
            append("    end -> lastModified delay: ${formatDelay(delay)}")
        }
    }

    private suspend fun heartRate(from: Instant, to: Instant): String {
        val samples = readAll(HeartRateRecord::class, from, to)
            .flatMap { it.samples }
            .filter { !it.time.isBefore(from) && !it.time.isAfter(to) }
            .sortedBy { it.time }
        return summarizeHeartRate(samples.map { it.time to it.beatsPerMinute })
    }

    private suspend fun resting(from: Instant, to: Instant): String {
        val list = readAll(RestingHeartRateRecord::class, from, to).sortedByDescending { it.time }
        if (list.isEmpty()) return "(none)"
        return list.joinToString("\n") {
            "- ${it.time.atZone(zone).toLocalDate()}  ${it.beatsPerMinute} bpm  ${it.metadata.dataOrigin.packageName}"
        }
    }

    private fun local(t: Instant, timeOnly: Boolean = false): String =
        t.atZone(zone).format(if (timeOnly) TIME else DATE_TIME)

    companion object {
        private val DATE_TIME = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")
        private val TIME = DateTimeFormatter.ofPattern("HH:mm:ss")

        /** Permissions the probe asks for; the two newest are plain strings so older clients still compile. */
        val PERMISSIONS: Set<String> = setOf(
            HealthPermission.getReadPermission(ExerciseSessionRecord::class),
            "android.permission.health.READ_EXERCISE_ROUTES",
            HealthPermission.getReadPermission(DistanceRecord::class),
            HealthPermission.getReadPermission(HeartRateRecord::class),
            HealthPermission.getReadPermission(RestingHeartRateRecord::class),
            HealthPermission.getReadPermission(StepsRecord::class),
            HealthPermission.getReadPermission(TotalCaloriesBurnedRecord::class),
            "android.permission.health.READ_HEALTH_DATA_HISTORY",
            BackgroundCheckWorker.BACKGROUND_PERMISSION,
        )

        /** Samples are (time, bpm), sorted by time. Pure, so it is unit-testable. */
        fun summarizeHeartRate(samples: List<Pair<Instant, Long>>): String {
            if (samples.isEmpty()) return "0 samples"
            val bpm = samples.map { it.second }
            val gap = samples.zipWithNext { a, b -> Duration.between(a.first, b.first).seconds }.maxOrNull() ?: 0L
            return "${samples.size} samples, min ${bpm.min()} / avg ${"%.0f".format(bpm.average())} / max ${bpm.max()}, largest gap ${gap} s"
        }

        fun formatDelay(d: Duration): String {
            val s = d.seconds
            return when {
                s < 0 -> "${s} s (modified before end)"
                s < 120 -> "$s s"
                s < 7200 -> "${s / 60} min"
                else -> "%.1f h".format(s / 3600.0)
            }
        }

        /** The library map is restricted API, so the constants come from public fields by reflection. */
        fun exerciseTypeName(type: Int): String =
            ExerciseSessionRecord::class.java.fields
                .firstOrNull { it.name.startsWith("EXERCISE_TYPE_") && it.type == Int::class.javaPrimitiveType && it.getInt(null) == type }
                ?.name?.removePrefix("EXERCISE_TYPE_") ?: "UNKNOWN($type)"

        fun recordingMethod(m: Int): String = when (m) {
            Metadata.RECORDING_METHOD_ACTIVELY_RECORDED -> "actively recorded"
            Metadata.RECORDING_METHOD_AUTOMATICALLY_RECORDED -> "automatically recorded"
            Metadata.RECORDING_METHOD_MANUAL_ENTRY -> "manual entry"
            else -> "unknown"
        }
    }
}
