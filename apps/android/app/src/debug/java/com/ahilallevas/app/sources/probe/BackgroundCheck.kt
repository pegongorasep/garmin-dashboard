package com.ahilallevas.app.sources.probe

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.changes.DeletionChange
import androidx.health.connect.client.changes.UpsertionChange
import androidx.health.connect.client.HealthConnectFeatures
import androidx.health.connect.client.records.DistanceRecord
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.request.ChangesTokenRequest
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.io.File
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.concurrent.TimeUnit

/**
 * Experiment E3 (debug only): does the app learn about new sessions by itself, in the background?
 * Uses the Health Connect changes API and appends one line per run to a private log file.
 */
class BackgroundCheckWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val zone = ZoneId.systemDefault()
        val ran = Instant.now()
        val prefix = "${ran.atZone(zone).format(STAMP)}"
        try {
            if (HealthConnectClient.getSdkStatus(ctx) != HealthConnectClient.SDK_AVAILABLE) {
                BackgroundLog.append(ctx, "$prefix  ERROR Health Connect not available")
                return Result.success()
            }
            val client = HealthConnectClient.getOrCreate(ctx)
            val granted = client.permissionController.getGrantedPermissions()
            val bg = BACKGROUND_PERMISSION in granted
            val head = "$prefix  background read ${if (bg) "ALLOWED" else "NOT allowed"} (feature ${featureStatus(client)})"
            val prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            val saved = prefs.getString(KEY_TOKEN, null)
            if (saved == null) {
                prefs.edit().putString(KEY_TOKEN, newToken(client)).apply()
                BackgroundLog.append(ctx, "$head | first run: token taken, nothing to compare yet")
                return Result.success()
            }
            var token: String = saved
            val lines = mutableListOf<String>()
            var expired = false
            var guard = 0
            while (guard++ < 20) {
                val page = client.getChanges(token)
                if (page.changesTokenExpired) {
                    token = newToken(client)
                    expired = true
                    break
                }
                for (change in page.changes) {
                    when (change) {
                        is DeletionChange -> lines += "deleted ${change.recordId.take(8)}"
                        is UpsertionChange -> {
                            val r = change.record
                            if (r is ExerciseSessionRecord) lines += upsert(ctx, client, r, ran, zone)
                        }
                    }
                }
                token = page.nextChangesToken
                if (!page.hasMore) break
            }
            prefs.edit().putString(KEY_TOKEN, token).apply()
            val suffix = buildString {
                if (expired) append(" | token expired, new one taken (changes in the gap are lost)")
                append(if (lines.isEmpty()) " | no changes" else " | ${lines.size} change(s)")
            }
            BackgroundLog.append(ctx, head + suffix)
            lines.forEach { BackgroundLog.append(ctx, "    $it") }
            return Result.success()
        } catch (e: Exception) {
            BackgroundLog.append(ctx, "$prefix  ERROR ${e.javaClass.simpleName}: ${e.message}")
            return Result.success()
        }
    }

    private suspend fun newToken(client: HealthConnectClient): String =
        client.getChangesToken(ChangesTokenRequest(setOf(ExerciseSessionRecord::class)))

    private fun featureStatus(client: HealthConnectClient): String = try {
        val s = client.features.getFeatureStatus(HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_IN_BACKGROUND)
        if (s == HealthConnectFeatures.FEATURE_STATUS_AVAILABLE) "available" else "unavailable"
    } catch (e: Throwable) {
        "unknown: ${e.javaClass.simpleName}"
    }

    private suspend fun upsert(
        ctx: Context, client: HealthConnectClient, s: ExerciseSessionRecord, ran: Instant, zone: ZoneId,
    ): String {
        val type = HealthConnectProbe.exerciseTypeName(s.exerciseType)
        val source = s.metadata.dataOrigin.packageName
        val meters = try {
            client.aggregate(AggregateRequest(setOf(DistanceRecord.DISTANCE_TOTAL), androidx.health.connect.client.time.TimeRangeFilter.between(s.startTime, s.endTime)))[DistanceRecord.DISTANCE_TOTAL]?.inMeters
        } catch (e: Exception) { null }
        val minutes = Duration.between(s.endTime, ran).toMinutes()
        val line = formatUpsert(type, source, s.startTime.atZone(zone).format(STAMP), s.endTime.atZone(zone).format(STAMP), meters, minutes)
        notify(ctx, source, type, meters, minutes)
        return line
    }

    private fun notify(ctx: Context, source: String, type: String, meters: Double?, minutes: Long) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "Prueba Health Connect", NotificationManager.IMPORTANCE_DEFAULT))
        val text = notificationText(source, type, meters, minutes)
        val n = NotificationCompat.Builder(ctx, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Prueba Health Connect")
            .setContentText(text)
            .setAutoCancel(true)
            .build()
        nm.notify((System.currentTimeMillis() % Int.MAX_VALUE).toInt(), n)
    }

    companion object {
        const val BACKGROUND_PERMISSION = "android.permission.health.READ_HEALTH_DATA_IN_BACKGROUND"
        private const val PREFS = "hc_probe_background"
        private const val KEY_TOKEN = "changes_token"
        private const val CHANNEL = "hc_probe"
        private const val UNIQUE = "hc_probe_periodic"
        private val STAMP = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")

        fun enablePeriodic(ctx: Context) {
            val req = PeriodicWorkRequestBuilder<BackgroundCheckWorker>(15, TimeUnit.MINUTES).build()
            WorkManager.getInstance(ctx).enqueueUniquePeriodicWork(UNIQUE, ExistingPeriodicWorkPolicy.KEEP, req)
        }

        fun runNow(ctx: Context) {
            WorkManager.getInstance(ctx).enqueue(OneTimeWorkRequestBuilder<BackgroundCheckWorker>().build())
        }

        fun friendlySource(pkg: String): String = if (pkg.startsWith("com.garmin")) "Garmin" else pkg

        fun distanceText(meters: Double?): String = if (meters == null) "no distance" else "%.1f km".format(meters / 1000.0)

        fun notificationText(source: String, type: String, meters: Double?, minutes: Long): String =
            "${friendlySource(source)} · $type · ${distanceText(meters)} · detectada $minutes min después de terminar"

        fun formatUpsert(type: String, source: String, start: String, end: String, meters: Double?, minutes: Long): String =
            "upsert $type  $source  $start -> $end  ${distanceText(meters)}  detected $minutes min after session end"
    }
}

/** Plain-text log in app-private storage, trimmed to the last [MAX_LINES] lines. */
object BackgroundLog {
    const val MAX_LINES = 300
    private const val FILE = "hc_probe_background.log"

    @Synchronized
    fun append(ctx: Context, line: String) {
        val file = File(ctx.filesDir, FILE)
        val old = if (file.exists()) file.readLines() else emptyList()
        file.writeText(trim(old + line.lines()).joinToString("\n") + "\n")
    }

    /** Newest first. */
    @Synchronized
    fun readNewestFirst(ctx: Context): String {
        val file = File(ctx.filesDir, FILE)
        if (!file.exists()) return "(empty)"
        return file.readLines().asReversed().joinToString("\n")
    }

    fun trim(lines: List<String>): List<String> = lines.takeLast(MAX_LINES)
}
