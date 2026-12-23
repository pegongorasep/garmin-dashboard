package com.ahilallevas.app.sources

import android.content.Context
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.changes.DeletionChange
import androidx.health.connect.client.changes.UpsertionChange
import androidx.health.connect.client.records.DistanceRecord
import androidx.health.connect.client.records.ExerciseSegment
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.HeartRateVariabilityRmssdRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.RestingHeartRateRecord
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.metadata.DataOrigin
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.request.ChangesTokenRequest
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Duration
import java.time.Instant
import kotlin.reflect.KClass

/** Health Connect behind [HcGateway]: availability, granted permissions, changes token, and the per-session reads. */
class HealthConnectSource(private val context: Context) : HcGateway {
    private val client: HealthConnectClient by lazy { HealthConnectClient.getOrCreate(context) }

    override fun available(): Boolean = status(context) == HealthConnectClient.SDK_AVAILABLE

    override suspend fun granted(): Set<String> = client.permissionController.getGrantedPermissions()

    override suspend fun newToken(kinds: Set<Kind>): String =
        client.getChangesToken(ChangesTokenRequest(kinds.map { recordClass(it) }.toSet()))

    override suspend fun changes(token: String): ChangesPage {
        val r = client.getChanges(token)
        if (r.changesTokenExpired) return ChangesPage(emptyList(), token, false, expired = true)
        val out = r.changes.mapNotNull { c ->
            when (c) {
                is DeletionChange -> HcChange.Deleted(c.recordId)
                is UpsertionChange -> when (val rec = c.record) {
                    is ExerciseSessionRecord -> HcChange.SessionUpsert(session(rec))
                    is HeartRateRecord -> HcChange.SeriesUpsert(rec.metadata.dataOrigin.packageName, rec.startTime, rec.endTime)
                    is DistanceRecord -> HcChange.SeriesUpsert(rec.metadata.dataOrigin.packageName, rec.startTime, rec.endTime)
                    is RestingHeartRateRecord -> HcChange.RestingUpsert(HcResting(rec.time, rec.zoneOffset, rec.beatsPerMinute))
                    else -> null
                }
                else -> null
            }
        }
        return ChangesPage(out, r.nextChangesToken, r.hasMore)
    }

    override suspend fun distanceM(s: HcSession): Double? =
        client.aggregate(
            AggregateRequest(setOf(DistanceRecord.DISTANCE_TOTAL), TimeRangeFilter.between(s.start, s.end), setOf(DataOrigin(s.origin))),
        )[DistanceRecord.DISTANCE_TOTAL]?.inMeters

    override suspend fun heartSamples(s: HcSession): List<HrSample> =
        readAll(HeartRateRecord::class, TimeRangeFilter.between(s.start, s.end), setOf(DataOrigin(s.origin)))
            .flatMap { r -> r.samples.map { HrSample(it.time, it.beatsPerMinute) } }

    override suspend fun sessionsOverlapping(origin: String, from: Instant, to: Instant): List<HcSession> =
        readAll(ExerciseSessionRecord::class, TimeRangeFilter.between(from, to), setOf(DataOrigin(origin))).map(::session)

    override suspend fun sessionsBetween(from: Instant, to: Instant): List<HcSession> =
        readAll(ExerciseSessionRecord::class, TimeRangeFilter.between(from, to), emptySet()).map(::session)

    override suspend fun sessionsModifiedSince(since: Instant, now: Instant): List<HcSession> =
        readAll(ExerciseSessionRecord::class, TimeRangeFilter.between(now.minus(Duration.ofDays(RESCAN_DAYS)), now), emptySet())
            .filter { !it.metadata.lastModifiedTime.isBefore(since) }.map(::session)

    override suspend fun restingSince(since: Instant, now: Instant): List<HcResting> =
        readAll(RestingHeartRateRecord::class, TimeRangeFilter.between(since, now), emptySet())
            .map { HcResting(it.time, it.zoneOffset, it.beatsPerMinute) }

    override suspend fun sleepSessions(from: Instant, to: Instant): List<HcSleep> =
        readAll(SleepSessionRecord::class, TimeRangeFilter.between(from, to), emptySet()).map { r ->
            HcSleep(r.startTime, r.endTime, r.metadata.dataOrigin.packageName, r.stages.map { HcStage(it.stage, it.startTime, it.endTime) })
        }

    override suspend fun hrvSamples(from: Instant, to: Instant): List<HcHrv> =
        readAll(HeartRateVariabilityRmssdRecord::class, TimeRangeFilter.between(from, to), emptySet())
            .map { HcHrv(it.time, it.heartRateVariabilityMillis) }

    private suspend fun <T : Record> readAll(type: KClass<T>, range: TimeRangeFilter, origins: Set<DataOrigin>): List<T> {
        val all = mutableListOf<T>()
        var page: String? = null
        do {
            val r = client.readRecords(ReadRecordsRequest(type, range, origins, pageSize = 1000, pageToken = page))
            all += r.records
            page = r.pageToken.takeIf { r.records.isNotEmpty() }
        } while (page != null)
        return all
    }

    private fun session(r: ExerciseSessionRecord): HcSession {
        val pauses = r.segments.filter { it.segmentType == ExerciseSegment.EXERCISE_SEGMENT_TYPE_PAUSE }.map { it.startTime to it.endTime }
        return HcSession(
            r.metadata.id, r.startTime, r.endTime, r.startZoneOffset, r.endZoneOffset, r.exerciseType, r.metadata.dataOrigin.packageName,
            pausedS = StandardConverter.pausedSeconds(r.startTime, r.endTime, pauses), pauseSegments = pauses.size, segments = r.segments.size, pauses = pauses,
        )
    }

    private fun recordClass(k: Kind): KClass<out Record> = when (k) {
        Kind.SESSION -> ExerciseSessionRecord::class
        Kind.DISTANCE -> DistanceRecord::class
        Kind.HEART_RATE -> HeartRateRecord::class
        Kind.RESTING -> RestingHeartRateRecord::class
        Kind.SLEEP -> SleepSessionRecord::class
        Kind.HRV -> HeartRateVariabilityRmssdRecord::class
    }

    companion object {
        private const val RESCAN_DAYS = 30L

        fun status(context: Context): Int = HealthConnectClient.getSdkStatus(context)
    }
}
