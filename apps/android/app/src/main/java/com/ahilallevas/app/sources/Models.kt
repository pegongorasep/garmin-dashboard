package com.ahilallevas.app.sources

import java.time.Instant
import java.time.ZoneOffset

/** The Health Connect record kinds the sync cares about (one changes token covers the granted ones with [inToken]; sleep and HRV are read by window instead). */
enum class Kind(val permission: String, val inToken: Boolean = true) {
    SESSION("android.permission.health.READ_EXERCISE"),
    DISTANCE("android.permission.health.READ_DISTANCE"),
    HEART_RATE("android.permission.health.READ_HEART_RATE"),
    RESTING("android.permission.health.READ_RESTING_HEART_RATE"),
    SLEEP("android.permission.health.READ_SLEEP", inToken = false),
    HRV("android.permission.health.READ_HEART_RATE_VARIABILITY", inToken = false),
}

object Permissions {
    const val BACKGROUND = "android.permission.health.READ_HEALTH_DATA_IN_BACKGROUND"

    /** What the connect screen asks for (all recommended; any of [USEFUL] is enough to work). */
    val ALL: Set<String> = Kind.entries.map { it.permission }.toSet() + BACKGROUND

    /** The permissions that give something to sync on their own (heart rate and distance only add to workouts). */
    val USEFUL: Set<String> = setOf(Kind.SESSION.permission, Kind.SLEEP.permission, Kind.HRV.permission)

    fun kindsOf(granted: Set<String>): Set<Kind> = Kind.entries.filter { it.permission in granted }.toSet()
}

/** An exercise session as Health Connect stores it (plain data, no Android types). */
data class HcSession(
    val id: String,
    val start: Instant,
    val end: Instant,
    val startOffset: ZoneOffset?,
    val endOffset: ZoneOffset?,
    val exerciseType: Int,
    val origin: String,
    /** Seconds paused (pause segments clipped to the session, overlaps counted once); Health Connect cannot tell manual from automatic. */
    val pausedS: Long = 0,
    /** How many pause segments and how many segments of any type the record carried (diagnostic only). */
    val pauseSegments: Int = 0,
    val segments: Int = 0,
    /** The pause segments as read (start, end); [StandardConverter.pauseList] clips and merges them for the upload. */
    val pauses: List<Pair<Instant, Instant>> = emptyList(),
)

data class HrSample(val time: Instant, val bpm: Long)

data class HcResting(val time: Instant, val offset: ZoneOffset?, val bpm: Long)

/** One entry of a changes page. */
sealed class HcChange {
    data class SessionUpsert(val session: HcSession) : HcChange()
    /** Heart rate or distance changed in this window: the session it falls in must be sent again. */
    data class SeriesUpsert(val origin: String, val from: Instant, val to: Instant) : HcChange()
    data class RestingUpsert(val resting: HcResting) : HcChange()
    data class Deleted(val recordId: String) : HcChange()
}

data class ChangesPage(val changes: List<HcChange>, val next: String, val hasMore: Boolean, val expired: Boolean = false)

/** What Health Connect gives us; the real one is [HealthConnectSource], tests use a fake. */
interface HcGateway {
    fun available(): Boolean
    suspend fun granted(): Set<String>
    suspend fun newToken(kinds: Set<Kind>): String
    suspend fun changes(token: String): ChangesPage
    /** Distance of the session from its own data origin only; null if there is none. */
    suspend fun distanceM(s: HcSession): Double?
    /** Heart rate samples inside the session from its own data origin only, any order. */
    suspend fun heartSamples(s: HcSession): List<HrSample>
    suspend fun sessionsOverlapping(origin: String, from: Instant, to: Instant): List<HcSession>
    /** Every session that overlaps the window, modified or not (the server-requested re-read). */
    suspend fun sessionsBetween(from: Instant, to: Instant): List<HcSession>
    suspend fun sessionsModifiedSince(since: Instant, now: Instant): List<HcSession>
    suspend fun restingSince(since: Instant, now: Instant): List<HcResting>
    suspend fun sleepSessions(from: Instant, to: Instant): List<HcSleep>
    suspend fun hrvSamples(from: Instant, to: Instant): List<HcHrv>
}
