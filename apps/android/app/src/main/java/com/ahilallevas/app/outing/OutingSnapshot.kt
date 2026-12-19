package com.ahilallevas.app.outing

/** A kilometer (or other split) done: its number (1, 2, ...) and how long it took, in time in movement. */
data class Split(val number: Int, val ms: Long)

/** What the person is doing, for the runner figure. */
enum class Gait { STILL, WALK, RUN }

/** GPS light next to the clock. */
enum class GpsStatus { GOOD, WEAK, NONE }

enum class TrailKind { MOVING, GAP }

/**
 * A run of the drawn route. `MOVING`: consecutive counted fixes. `GAP`: counted fixes that are far apart in time
 * (no signal, a pause or a long stop). Neighbor runs share the fix where they meet.
 */
data class TrailSegment(val kind: TrailKind, val fixes: List<Fix>)

/** Everything the screen shows about the outing at one moment. A null pace means "no pace to show". */
data class OutingSnapshot(
    val distanceM: Double,
    /** Time in movement: the sum of the steps that added distance. */
    val movingMs: Long,
    /** The running clock: elapsed time without pauses. */
    val elapsedMs: Long,
    val splits: List<Split>,
    /** The split completed by the last live fix (not the ones of an outing that was replayed). */
    val lastSplit: Split?,
    val currentPaceSKm: Double?,
    val avgPaceSKm: Double?,
    val gait: Gait,
    val gpsStatus: GpsStatus,
    val trail: List<TrailSegment>,
)
