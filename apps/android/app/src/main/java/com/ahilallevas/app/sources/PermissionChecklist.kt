package com.ahilallevas.app.sources

import kotlinx.coroutines.CancellationException
import java.time.Instant
import java.time.ZoneId

/** What the test read found in the last [DAYS] days. It stays on the phone: nothing of it is uploaded. */
data class TestRead(
    val workouts: Int = 0,
    val workoutsWithHeart: Int = 0,
    val restingDays: Int = 0,
    val nights: Int = 0,
    val hrvNights: Int = 0,
) {
    companion object {
        const val DAYS = 30L

        /** Reads only what was granted; a type that cannot be read counts as nothing found. */
        suspend fun run(hc: HcGateway, granted: Set<String>, now: Instant, zone: ZoneId): TestRead {
            val from = now.minusSeconds(DAYS * 86_400)
            suspend fun <T> read(kind: Kind, block: suspend () -> List<T>): List<T> {
                if (kind.permission !in granted) return emptyList()
                return try {
                    block()
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    emptyList()
                }
            }
            // Every session of the last 30 days: the same read the rescan uses, with no «modified since».
            val sessions = read(Kind.SESSION) { hc.sessionsModifiedSince(Instant.EPOCH, now) }
            val withHeart = sessions.count { s -> read(Kind.HEART_RATE) { hc.heartSamples(s) }.isNotEmpty() }
            val resting = read(Kind.RESTING) { hc.restingSince(from, now) }
            return TestRead(
                workouts = sessions.size,
                workoutsWithHeart = withHeart,
                restingDays = resting.map { it.time.atZone(zone).toLocalDate() }.distinct().size,
                nights = nights(read(Kind.SLEEP) { hc.sleepSessions(from, now) }, zone),
                hrvNights = hrvNights(read(Kind.HRV) { hc.hrvSamples(from, now) }, zone),
            )
        }

        /**
         * Nights with sleep, with the server's rule (dashboard/metricas/noches.py): the night of the local date of start + 6 h,
         * only for sleep that starts between 18:00 and 12:00 (the rest are naps).
         */
        fun nights(sessions: List<HcSleep>, zone: ZoneId): Int = SleepConverter.intervals(sessions)
            .filter { it.type != "despierto" }
            .map { Instant.ofEpochSecond(it.start) }
            .filter { hourOf(it, zone).let { h -> h >= 18 || h < 12 } }
            .map { nightOf(it, zone) }.distinct().size

        /** Nights with at least one HRV sample between 22:00 and 08:00. */
        fun hrvNights(samples: List<HcHrv>, zone: ZoneId): Int = samples
            .filter { it.ms > 0 && hourOf(it.time, zone).let { h -> h >= 22 || h < 8 } }
            .map { nightOf(it.time, zone) }.distinct().size

        private fun hourOf(t: Instant, zone: ZoneId): Int = t.atZone(zone).hour

        private fun nightOf(t: Instant, zone: ZoneId) = t.atZone(zone).plusHours(6).toLocalDate()
    }
}

enum class RowMark {
    /** Permission missing: empty circle and its button. */
    NOT_GIVEN,
    /** Given, the test read is running. */
    READING,
    FOUND,
    /** Heart rate only: no workouts to compare with, but resting days arrived. */
    FOUND_RESTING,
    /** Given, nothing there yet. */
    NO_DATA,
    /** Given, there are workouts but this kind has nothing: the watch does not share it. */
    NOT_SHARED,
    ;

    val isFound: Boolean get() = this == FOUND || this == FOUND_RESTING
}

/** [count] is what was found; [total] is only used by heart rate (the workouts it was looked for in). */
data class RowState(val mark: RowMark, val count: Int = 0, val total: Int = 0)

/** The pure part of the permission checklist on the connect screen. */
object PermissionChecklist {
    fun rowState(group: PermissionGroup, granted: Set<String>, read: TestRead?): RowState {
        if (group.missing(granted).isNotEmpty()) return RowState(RowMark.NOT_GIVEN)
        if (group == PermissionGroup.BACKGROUND) return RowState(RowMark.FOUND)
        if (read == null) return RowState(RowMark.READING)
        val nothing = RowState(if (read.workouts > 0) RowMark.NOT_SHARED else RowMark.NO_DATA)
        fun found(count: Int) = if (count > 0) RowState(RowMark.FOUND, count) else nothing
        return when (group) {
            PermissionGroup.WORKOUTS -> if (read.workouts > 0) RowState(RowMark.FOUND, read.workouts) else RowState(RowMark.NO_DATA)
            PermissionGroup.HEART_RATE -> when {
                read.workoutsWithHeart > 0 -> RowState(RowMark.FOUND, read.workoutsWithHeart, read.workouts)
                read.workouts > 0 -> nothing
                read.restingDays > 0 -> RowState(RowMark.FOUND_RESTING, read.restingDays)
                else -> nothing
            }
            PermissionGroup.SLEEP -> found(read.nights)
            else -> found(read.hrvNights)
        }
    }
}
