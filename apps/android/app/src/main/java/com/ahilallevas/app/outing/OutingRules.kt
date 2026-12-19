package com.ahilallevas.app.outing

/**
 * Every number the outing rules use, in one place (see docs/PLAN_GPS.md, section 2).
 * The values are today's Android behavior. Times are in milliseconds, distances in meters, paces in seconds per km.
 */
object OutingRules {
    /** A fix with a worse accuracy (or with no accuracy) is ignored. */
    const val MAX_ACCURACY_M = 20.0

    /** GPS light: green needs an accuracy up to this value... */
    const val GOOD_ACCURACY_M = 10.0

    /** ...and a fix no older than this; yellow needs MAX_ACCURACY_M and WEAK_FIX_AGE_MS. */
    const val GOOD_FIX_AGE_MS = 3_000L
    const val WEAK_FIX_AGE_MS = 10_000L

    /** Faster than this between two fixes is a jump, not a person. */
    const val MAX_SPEED_MPS = 12.0

    /** Slower than this between two fixes is standing still. */
    const val MIN_MOVING_SPEED_MPS = 0.5

    /** A fix closer than this to the last one that counted does not count. */
    const val MIN_STEP_M = 5.0

    /** Time in movement only grows with steps between fixes that are at most this far apart in time. */
    const val MOVING_TIME_MAX_STEP_MS = 15_000L

    /** The drawn route is dashed (a gap) when two counted fixes are more than this far apart in time. */
    const val TRAIL_GAP_MS = 10_000L

    /** Pace "right now": the last PACE_WINDOW_MS of counted fixes, at least this long and this far. */
    const val PACE_WINDOW_MS = 30_000L
    const val PACE_MIN_SPAN_MS = 10_000L
    const val PACE_MIN_DIST_M = 5.0

    /** The pace is hidden without a counted fix in the last PACE_STALE_MS, or when slower than SLOWEST_PACE_S_KM. */
    const val PACE_STALE_MS = 10_000L
    const val SLOWEST_PACE_S_KM = 1_800.0

    /** The runner figure stands still without a counted fix in the last GAIT_STALE_MS. */
    const val GAIT_STALE_MS = 6_000L

    /** Running when the pace is faster than this (9:00 per km). */
    const val RUN_PACE_S_KM = 540.0

    /** The average pace needs this much distance and time in movement. */
    const val AVG_MIN_DIST_M = 50.0
    const val AVG_MIN_MOVING_MS = 10_000L

    /** Distance of one split. */
    const val SPLIT_M = 1_000.0

    const val EARTH_RADIUS_M = 6_371_000.0
}
