package com.ahilallevas.app.outing

/**
 * Finds each split done. It is fed with (distance, time in movement) after every counted fix and places the
 * crossing by linear interpolation between the previous fix and the current one.
 */
class SplitTracker {
    private val splits = ArrayList<Split>()
    private var lastSplitAtMs = 0.0
    private var previousDistanceM = 0.0
    private var previousMovingMs = 0.0

    fun all(): List<Split> = ArrayList(splits)

    fun count(): Int = splits.size

    fun last(): Split? = if (splits.isEmpty()) null else splits[splits.size - 1]

    /** Returns the last split done with this fix, or null when none was done. */
    fun register(distanceM: Double, movingMs: Long): Split? {
        var latest: Split? = null
        var number = splits.size + 1
        while (distanceM >= number * OutingRules.SPLIT_M && distanceM > previousDistanceM) {
            val fraction = (number * OutingRules.SPLIT_M - previousDistanceM) / (distanceM - previousDistanceM)
            val crossingMs = previousMovingMs + fraction * (movingMs - previousMovingMs)
            var duration = (crossingMs - lastSplitAtMs).toLong()
            if (duration < 0) duration = 0
            latest = Split(number, duration)
            splits.add(latest)
            lastSplitAtMs = crossingMs
            number++
        }
        previousDistanceM = distanceM
        previousMovingMs = movingMs.toDouble()
        return latest
    }
}
