package com.ahilallevas.app.outing

/** The accuracy given to a fix when the phone gave none; it is worse than any limit, so the fix is ignored. */
const val NO_ACCURACY_M = 999.0

/**
 * One GPS fix. `tMs` is milliseconds since the start of the outing. `accuracyM` is the horizontal accuracy in
 * meters, or [NO_ACCURACY_M] when the phone gave none. `altM` is the altitude in meters, when known.
 */
data class Fix(val tMs: Long, val lat: Double, val lon: Double, val accuracyM: Double, val altM: Double?)

/** A pause, in milliseconds since the start of the outing. `endMs` is null while the pause is still open. */
data class PauseSpan(val startMs: Long, val endMs: Long?)
