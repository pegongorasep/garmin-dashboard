package com.ahilallevas.app.outing

/**
 * The rules of an outing: GPS fixes and pauses in, distance, times, paces, splits, gait, GPS light and route out.
 * Pure logic, no platform code; the Swift version is a line by line port of this file.
 *
 * All times are milliseconds since the start of the outing. Fixes must arrive in order. The engine does not read
 * any clock: the caller says when a fix was received and what time it is now.
 */
class OutingEngine(private val rules: OutingRules = OutingRules()) {
    private val counted = ArrayList<Fix>()
    private var lastCounted: Fix? = null // anchor of the next step; null at the start and after a cut
    private var lastGood: Fix? = null // last fix with an acceptable accuracy, counted or not (for the speed)
    private val window = ArrayList<Fix>() // valid fixes of the last moving window (plus one before it)
    private val paceWindow = ArrayList<PaceSample>()
    private val splitTracker = SplitTracker()
    private val pauses = ArrayList<PauseSpan>()
    private var endedMs: Long? = null
    private val gapBefore = HashSet<Long>() // counted fixes whose link from the previous counted fix is a gap (dashed)
    private var gapPending = false // signal lost or a pause since the last counted fix

    private var lastFix: Fix? = null // last fix received, whatever its accuracy (for the GPS light)
    private var lastFixReceivedMs: Long? = null
    private var lastCountedReceivedMs: Long? = null
    private var liveLastSplit: Split? = null

    var distanceM = 0.0
        private set

    /** Time in movement: the time between valid fixes while the person moves (window rule), plus the plausible steps after a signal gap. */
    var movingMs = 0L
        private set

    val isPaused: Boolean
        get() = endedMs == null && pauses.isNotEmpty() && pauses[pauses.size - 1].endMs == null

    val lastSplit: Split? get() = liveLastSplit

    /** The fixes that counted, in order (the route before any drawing smoothing). */
    fun countedFixes(): List<Fix> = ArrayList(counted)

    /** Times of the counted fixes reached after a signal gap or a pause: the route is dashed up to each of them. */
    fun gapBeforeMs(): Set<Long> = HashSet(gapBefore)

    /**
     * A live fix, `receivedMs` being when it reached the app. Returns true when it counted.
     * While paused or after the end it only updates the GPS light.
     */
    fun add(fix: Fix, receivedMs: Long): Boolean {
        if (endedMs != null || fix.tMs < 0) return false
        lastFix = fix
        lastFixReceivedMs = receivedMs
        if (isPaused) return false
        val splitsBefore = splitTracker.count()
        val didCount = accept(fix)
        if (didCount) {
            lastCountedReceivedMs = receivedMs
            if (splitTracker.count() > splitsBefore) liveLastSplit = splitTracker.last()
        }
        return didCount
    }

    /** The person paused: no fix counts until `resume`. */
    fun pause(tMs: Long) {
        if (endedMs != null || isPaused) return
        pauses.add(PauseSpan(tMs, null))
    }

    /** The person continues: the first fix after a pause starts a new step (nothing is measured across the pause). */
    fun resume(tMs: Long) {
        if (!isPaused) return
        val open = pauses[pauses.size - 1]
        pauses[pauses.size - 1] = PauseSpan(open.startMs, maxOf(tMs, open.startMs))
        cutStep()
    }

    /** The outing is over: an open pause ends here and the clock stops. */
    fun finish(tMs: Long) {
        if (endedMs != null) return
        val end = maxOf(tMs, 0L)
        if (isPaused) {
            val open = pauses[pauses.size - 1]
            pauses[pauses.size - 1] = PauseSpan(open.startMs, maxOf(end, open.startMs))
        }
        endedMs = end
    }

    fun snapshot(nowMs: Long): OutingSnapshot {
        val recentPace = recentPaceSKm()
        return OutingSnapshot(
            distanceM = distanceM,
            movingMs = movingMs,
            elapsedMs = elapsedMs(nowMs),
            splits = splitTracker.all(),
            lastSplit = liveLastSplit,
            currentPaceSKm = currentPaceSKm(recentPace, nowMs),
            avgPaceSKm = avgPaceSKm(),
            gait = gaitOf(recentPace, nowMs),
            gpsStatus = gpsStatusAt(nowMs),
            trail = buildTrail(),
        )
    }

    /** Seconds per km of the whole outing (distance over time in movement), or null without reliable data. */
    fun avgPaceSKm(): Double? {
        if (distanceM < rules.avgMinDistM || movingMs < rules.avgMinMovingMs) return null
        return movingMs / 1000.0 / (distanceM / 1000.0)
    }

    /** The clock: time since the start minus the pauses (an open pause is cut at `nowMs`). */
    fun elapsedMs(nowMs: Long): Long {
        val end = endedMs ?: nowMs
        var total = end
        for (pause in pauses) {
            val start = maxOf(pause.startMs, 0L)
            val stop = minOf(pause.endMs ?: end, end)
            if (stop > start) total -= stop - start
        }
        return maxOf(total, 0L)
    }

    // ---------- Fix rules ----------

    /** The rules for one fix, in order. Returns true when the fix counted as a point of the route. */
    private fun accept(fix: Fix): Boolean {
        if (fix.accuracyM > rules.maxAccuracyM || fix.accuracyM < 0) return false
        val good = lastGood
        if (good != null && fix.tMs <= good.tMs) return false
        if (good != null && fix.tMs - good.tMs > rules.signalGapMs) return acceptAfterGap(good, fix)
        val anchor = lastCounted
        if (good == null || anchor == null) {
            // First fix of the outing, or the first after a cut: it only starts the route.
            startWindow(fix)
            lastGood = fix
            recordCounted(fix)
            return true
        }
        val anchorSeconds = (fix.tMs - anchor.tMs) / 1000.0
        val step = Geo.distanceM(anchor, fix)
        if (step / anchorSeconds > rules.maxSpeedMps) return false // a jump: ignored, not even part of the window
        lastGood = fix
        window.add(fix)
        while (window.size > 2 && window[1].tMs <= fix.tMs - rules.movingWindowMs) window.removeAt(0)
        if (!isMoving()) return false
        val seconds = (fix.tMs - good.tMs) / 1000.0
        if (Geo.distanceM(good, fix) / seconds <= rules.maxSpeedMps) movingMs += fix.tMs - good.tMs
        if (step < rules.minStepM) return false
        distanceM += step
        splitTracker.register(distanceM, movingMs)
        recordCounted(fix)
        return true
    }

    /** The fix becomes the last point of the route; a gap or pause since the previous one marks the link as dashed. */
    private fun recordCounted(fix: Fix) {
        if (gapPending && counted.isNotEmpty()) gapBefore.add(fix.tMs)
        gapPending = false
        lastCounted = fix
        counted.add(fix)
        paceWindow.add(PaceSample(fix.tMs, distanceM))
        while (paceWindow.size > 1 && paceWindow[0].tMs < fix.tMs - rules.paceWindowMs) paceWindow.removeAt(0)
    }

    /**
     * Rule 5: the signal was lost (no valid fix for more than `signalGapMs`). The step from the last valid fix to this
     * one counts distance and time together when its speed is believable, else nothing: a too fast fix is ignored
     * like any jump (the next one is judged against the same last fix), a too slow one only moves the reference.
     */
    private fun acceptAfterGap(good: Fix, fix: Fix): Boolean {
        gapPending = true
        val ms = fix.tMs - good.tMs
        val step = Geo.distanceM(good, fix)
        val speed = step / (ms / 1000.0)
        if (speed > rules.maxSpeedMps) return false
        lastGood = fix
        startWindow(fix) // the window starts over after a gap
        if (speed < rules.minMovingSpeedMps) return false
        distanceM += step
        movingMs += ms
        splitTracker.register(distanceM, movingMs)
        recordCounted(fix)
        return true
    }

    /**
     * Rule 3: moving or standing, decided over the last `movingWindowMs` and not from one fix to the next. The mean
     * position of the first fixes of the window against the mean of the last ones (so the GPS dancing in place does
     * not look like walking) must have moved at least `minMovingSpeedMps` times the window. With less than half a
     * window of data (the start, after a cut or a gap) the person gets the benefit of the doubt.
     */
    private fun isMoving(): Boolean {
        val n = window.size
        val spanMs = window[n - 1].tMs - window[0].tMs
        if (n < 3 || spanMs < rules.movingWindowMs / 2) return true
        val group = maxOf(1, minOf(3, n / 3))
        val first = mean(window.subList(0, group))
        val last = mean(window.subList(n - group, n))
        return Geo.distanceM(first.first, first.second, last.first, last.second) >= rules.minMovingSpeedMps * rules.movingWindowMs / 1000.0
    }

    private fun mean(fixes: List<Fix>): Pair<Double, Double> =
        Pair(fixes.sumOf { it.lat } / fixes.size, fixes.sumOf { it.lon } / fixes.size)

    private fun startWindow(fix: Fix) {
        window.clear()
        window.add(fix)
    }

    /** The next fix does not measure a step from the previous one. */
    private fun cutStep() {
        gapPending = true
        lastCounted = null
        lastGood = null
        window.clear()
        paceWindow.clear()
    }

    // ---------- Paces and gait ----------

    /** Seconds per km of the last 30 s, or null without enough data. Not limited by the slowest pace. */
    private fun recentPaceSKm(): Double? {
        if (paceWindow.size < 2) return null
        val first = paceWindow[0]
        val last = paceWindow[paceWindow.size - 1]
        val seconds = (last.tMs - first.tMs) / 1000.0
        val meters = last.distanceM - first.distanceM
        if (seconds < rules.paceMinSpanMs / 1000.0 || meters < rules.paceMinDistM) return null
        return seconds / (meters / 1000.0)
    }

    private fun lastCountedAgeMs(nowMs: Long): Long? {
        val received = lastCountedReceivedMs
        if (received == null) return null
        return nowMs - received
    }

    private fun isStale(nowMs: Long, limitMs: Long): Boolean {
        val age = lastCountedAgeMs(nowMs)
        return age == null || age > limitMs
    }

    /** The pace to show now: hidden when paused, without data, without a recent fix or slower than 30:00 per km. */
    private fun currentPaceSKm(recentPace: Double?, nowMs: Long): Double? {
        if (isPaused || recentPace == null) return null
        if (isStale(nowMs, rules.staleMs)) return null
        if (recentPace > rules.slowestPaceSKm) return null
        return recentPace
    }

    private fun gaitOf(recentPace: Double?, nowMs: Long): Gait {
        if (isPaused || recentPace == null) return Gait.STILL
        if (isStale(nowMs, rules.staleMs)) return Gait.STILL
        if (recentPace < rules.runPaceSKm) return Gait.RUN
        return Gait.WALK
    }

    // ---------- GPS light ----------

    private fun gpsStatusAt(nowMs: Long): GpsStatus {
        val fix = lastFix
        val received = lastFixReceivedMs
        if (fix == null || received == null) return GpsStatus.NONE
        return gpsStatus(fix.accuracyM, nowMs - received, rules)
    }

    // ---------- Route ----------

    /** The counted fixes as runs of moving and gap; neighbor runs share the fix where they meet. */
    private fun buildTrail(): List<TrailSegment> {
        val segments = ArrayList<TrailSegment>()
        if (counted.size < 2) return segments
        var runKind = linkKind(counted[0], counted[1])
        var runFixes = ArrayList<Fix>()
        runFixes.add(counted[0])
        runFixes.add(counted[1])
        for (i in 1 until counted.size - 1) {
            val kind = linkKind(counted[i], counted[i + 1])
            if (kind == runKind) {
                runFixes.add(counted[i + 1])
            } else {
                segments.add(TrailSegment(runKind, runFixes))
                runKind = kind
                runFixes = ArrayList()
                runFixes.add(counted[i])
                runFixes.add(counted[i + 1])
            }
        }
        segments.add(TrailSegment(runKind, runFixes))
        return segments
    }

    private fun linkKind(a: Fix, b: Fix): TrailKind {
        return if (b.tMs in gapBefore || b.tMs <= a.tMs) TrailKind.GAP else TrailKind.MOVING
    }

    private class PaceSample(val tMs: Long, val distanceM: Double)

    companion object {
        /**
         * GPS light: good = accuracy up to `goodAccuracyM` and a fix in the last `goodFixAgeMs`; weak = up to
         * `maxAccuracyM` and `weakFixAgeMs`; none otherwise, or with no fix at all (`accuracyM` or `ageMs` null).
         */
        fun gpsStatus(accuracyM: Double?, ageMs: Long?, rules: OutingRules = OutingRules()): GpsStatus {
            if (accuracyM == null || ageMs == null || accuracyM < 0) return GpsStatus.NONE
            if (accuracyM > rules.maxAccuracyM || ageMs > rules.weakFixAgeMs) return GpsStatus.NONE
            if (accuracyM <= rules.goodAccuracyM && ageMs <= rules.goodFixAgeMs) return GpsStatus.GOOD
            return GpsStatus.WEAK
        }

        /**
         * Rebuilds an outing from its saved fixes and pauses (the app came back, or the summary is shown).
         * A fix inside a pause is skipped; a pause between two fixes, or after the last one, cuts the step. It sets no GPS light data.
         */
        fun replay(fixes: List<Fix>, pauses: List<PauseSpan>, rules: OutingRules = OutingRules()): OutingEngine {
            val engine = OutingEngine(rules)
            engine.pauses.addAll(pauses)
            var previousMs = Long.MIN_VALUE
            for (fix in fixes) {
                if (isInsideAPause(fix.tMs, pauses)) {
                    previousMs = fix.tMs
                    continue
                }
                if (hasPauseStartBetween(previousMs, fix.tMs, pauses)) engine.cutStep()
                engine.accept(fix)
                previousMs = fix.tMs
            }
            // A pause after the last fix (the app came back after dying) cuts the step to the next live fix.
            if (hasPauseStartBetween(previousMs, Long.MAX_VALUE, pauses)) engine.cutStep()
            return engine
        }

        private fun isInsideAPause(tMs: Long, pauses: List<PauseSpan>): Boolean {
            for (pause in pauses) {
                val end = pause.endMs ?: Long.MAX_VALUE
                if (tMs >= pause.startMs && tMs < end) return true
            }
            return false
        }

        private fun hasPauseStartBetween(afterMs: Long, upToMs: Long, pauses: List<PauseSpan>): Boolean {
            for (pause in pauses) {
                if (pause.startMs >= afterMs && pause.startMs < upToMs) return true
            }
            return false
        }
    }
}
