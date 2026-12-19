package com.ahilallevas.app.outing

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class OutingEngineTest {
    // 0.0001 degree of latitude = about 11.12 m
    private fun fix(tMs: Long, lat: Double, lon: Double = -99.0, accuracy: Double = 5.0) = Fix(tMs, lat, lon, accuracy, null)

    /** A route going north at `speed` m/s, one fix per second; each fix reaches the app when it is taken. */
    private fun addRoute(engine: OutingEngine, speed: Double, seconds: Int, fromMs: Long = 0, lat0: Double = 19.0) {
        for (s in 0..seconds) engine.add(fix(fromMs + s * 1000L, lat0 + speed * s / 111_195.0), fromMs + s * 1000L)
    }

    private fun addAt(engine: OutingEngine, f: Fix): Boolean = engine.add(f, f.tMs)

    @Test fun haversineKnownDistance() {
        assertEquals(1112.0, Geo.distanceM(19.0, -99.0, 19.01, -99.0), 5.0)
    }

    @Test fun distanceOfASyntheticRoute() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 100)
        assertEquals(300.0, engine.distanceM, 6.0) // goes up in steps of 5 m: loses less than one step
    }

    @Test fun ignoresBadAccuracy() {
        val engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        assertFalse(addAt(engine, fix(1000, 19.001, accuracy = 25.0)))
        assertEquals(0.0, engine.distanceM, 0.0)
        assertTrue(addAt(engine, fix(2000, 19.00005)))
        assertEquals(5.6, engine.distanceM, 0.5)
    }

    @Test fun accuracyAbove20IsDroppedAndExactly20Counts() {
        val engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        assertFalse(addAt(engine, fix(5_000, 19.001, accuracy = 21.0)))
        assertTrue(addAt(engine, fix(10_000, 19.001, accuracy = 20.0)))
    }

    @Test fun ignoresImpossibleJumps() {
        val engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        assertFalse(addAt(engine, fix(1000, 19.01))) // 1.1 km in 1 s
        assertEquals(0.0, engine.distanceM, 0.0)
        assertTrue(addAt(engine, fix(2000, 19.00006)))
    }

    @Test fun ignoresTimeThatDoesNotAdvance() {
        val engine = OutingEngine()
        addAt(engine, fix(1000, 19.0))
        assertFalse(addAt(engine, fix(1000, 19.00001)))
        assertFalse(addAt(engine, fix(500, 19.00001)))
    }

    @Test fun aFixFiveMetersAwayDoesNotCount() {
        val engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        assertFalse(addAt(engine, fix(5_000, 19.00003))) // 3.3 m
        assertTrue(addAt(engine, fix(8_000, 19.00008))) // 8.9 m from the last one that counted (more than 0.5 m/s over the window)
        assertEquals(2, engine.countedFixes().size)
    }

    @Test fun slowDriftIsStandingStill() {
        val engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        assertFalse(addAt(engine, fix(20_000, 19.00006))) // 6.7 m in 20 s = 0.33 m/s
    }

    @Test fun standingStillAddsNothing() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        val distance = engine.distanceM
        val count = engine.countedFixes().size
        // 5 minutes standing with noise of about 1 m
        for (s in 1..300) addAt(engine, fix(10_000L + s * 1000L, 19.0 + 30.0 / 111_195.0 + (s % 2) * 0.00001))
        assertEquals(distance, engine.distanceM, 0.0)
        assertEquals(count, engine.countedFixes().size)
    }

    @Test fun movingTimeAndSplits() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 400) // 1200 m
        assertEquals(400_000.0, engine.movingMs.toDouble(), 3_000.0)
        val snapshot = engine.snapshot(400_000)
        assertEquals(1, snapshot.splits.size)
        assertEquals(333_000.0, snapshot.splits[0].ms.toDouble(), 6_000.0)
        assertEquals(333.0, snapshot.avgPaceSKm!!, 8.0)
    }

    @Test fun standingStillAddsNoMovingTime() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 20)
        val before = engine.movingMs
        for (s in 21..80) addAt(engine, fix(s * 1000L, 19.0 + 60.0 / 111_195.0))
        // The moving window needs a few seconds to see the person stopped: that is the natural respite of rule 3.
        assertEquals(before.toDouble(), engine.movingMs.toDouble(), 12_000.0)
    }

    @Test fun splitCrossingIsInterpolated() {
        val tracker = SplitTracker()
        assertNull(tracker.register(0.0, 0))
        assertNull(tracker.register(990.0, 330_000))
        val first = tracker.register(1010.0, 336_000)!! // 10 of 20 m: halfway
        assertEquals(1, first.number)
        assertEquals(333_000.0, first.ms.toDouble(), 50.0)
        val second = tracker.register(2005.0, 666_000)!!
        assertEquals(2, second.number)
        assertTrue(second.ms in 320_000L..340_000L)
    }

    @Test fun oneFixCanCompleteSeveralSplits() {
        val tracker = SplitTracker()
        tracker.register(0.0, 0)
        assertEquals(3, tracker.register(3100.0, 1_000_000)!!.number)
        assertEquals(3, tracker.count())
    }

    @Test fun averagePaceNeedsDistanceAndTime() {
        val engine = OutingEngine()
        assertNull(engine.avgPaceSKm())
        addRoute(engine, 3.0, 60)
        assertEquals(333.0, engine.avgPaceSKm()!!, 10.0)
    }

    @Test fun currentPaceWalking() {
        val engine = OutingEngine()
        addRoute(engine, 1.4, 60) // 1.4 m/s = about 714 s/km
        assertEquals(714.0, engine.snapshot(60_000).currentPaceSKm!!, 15.0) // walking pace is kept
    }

    @Test fun currentPaceRunning() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 60) // 3 m/s = about 333 s/km
        assertEquals(333.0, engine.snapshot(60_000).currentPaceSKm!!, 10.0)
    }

    @Test fun currentPaceUsesOnlyTheLast30Seconds() {
        val engine = OutingEngine()
        addRoute(engine, 1.0, 60)
        val lat0 = 19.0 + 60 / 111_195.0
        for (s in 1..40) addAt(engine, fix(60_000L + s * 1000L, lat0 + 4.0 * s / 111_195.0)) // now at 4 m/s
        assertEquals(250.0, engine.snapshot(100_000).currentPaceSKm!!, 10.0)
    }

    @Test fun currentPaceWithoutEnoughData() {
        val engine = OutingEngine()
        assertNull(engine.snapshot(0).currentPaceSKm)
        addAt(engine, fix(0, 19.0))
        addAt(engine, fix(3000, 19.00003))
        assertNull(engine.snapshot(3000).currentPaceSKm) // less than 10 s
    }

    @Test fun currentPaceIsHiddenWhenPausedStaleOrTooSlow() {
        val engine = OutingEngine()
        addRoute(engine, 1.4, 60)
        assertNotNull(engine.snapshot(65_000).currentPaceSKm)
        assertNull(engine.snapshot(71_000).currentPaceSKm) // no counted fix for more than 10 s
        engine.pause(61_000)
        assertNull(engine.snapshot(62_000).currentPaceSKm)

        val slow = OutingEngine()
        for (k in 0..6) addAt(slow, fix(k * 10_000L, 19.0 + 5.5 * k / 111_195.0)) // 0.55 m/s = 1818 s/km
        assertNull(slow.snapshot(60_000).currentPaceSKm) // ...but slower than 30:00 per km
        assertEquals(Gait.WALK, slow.snapshot(60_000).gait)
    }

    @Test fun gait() {
        val running = OutingEngine()
        addRoute(running, 3.0, 30)
        assertEquals(Gait.RUN, running.snapshot(31_000).gait)
        assertEquals(Gait.STILL, running.snapshot(37_000).gait) // no counted fix for more than 6 s

        val walking = OutingEngine()
        addRoute(walking, 1.2, 30)
        assertEquals(Gait.WALK, walking.snapshot(31_000).gait)
        walking.pause(31_000)
        assertEquals(Gait.STILL, walking.snapshot(32_000).gait)

        assertEquals(Gait.STILL, OutingEngine().snapshot(0).gait)
    }

    @Test fun gpsLight() {
        assertEquals(GpsStatus.GOOD, OutingEngine.gpsStatus(5.0, 1_000))
        assertEquals(GpsStatus.GOOD, OutingEngine.gpsStatus(10.0, 3_000))
        assertEquals(GpsStatus.WEAK, OutingEngine.gpsStatus(10.1, 1_000))
        assertEquals(GpsStatus.WEAK, OutingEngine.gpsStatus(5.0, 3_001))
        assertEquals(GpsStatus.WEAK, OutingEngine.gpsStatus(20.0, 10_000))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(20.1, 1_000))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(5.0, 10_001))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(null, null))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(5.0, null))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(-1.0, 100))
    }

    @Test fun gpsLightUsesTheLastFixEvenWhenItDidNotCountOrWhenPaused() {
        val engine = OutingEngine()
        assertEquals(GpsStatus.NONE, engine.snapshot(0).gpsStatus)
        addAt(engine, fix(1000, 19.0, accuracy = 5.0))
        assertEquals(GpsStatus.GOOD, engine.snapshot(2_000).gpsStatus)
        addAt(engine, fix(2000, 19.0, accuracy = 40.0)) // does not count, but it is what the GPS says
        assertEquals(GpsStatus.NONE, engine.snapshot(2_500).gpsStatus)
        engine.pause(3_000)
        addAt(engine, fix(4000, 19.0, accuracy = 8.0))
        assertEquals(GpsStatus.GOOD, engine.snapshot(4_500).gpsStatus)
        assertEquals(GpsStatus.WEAK, engine.snapshot(8_000).gpsStatus)
    }

    @Test fun cutStepDoesNotMeasureTheJump() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        val distance = engine.distanceM
        engine.pause(11_000)
        engine.resume(600_000)
        // another place, 10 minutes later, at a speed that is not impossible
        assertTrue(addAt(engine, fix(610_000, 19.002)))
        assertEquals(distance, engine.distanceM, 0.0)
    }

    @Test fun fixesWhilePausedDoNotCount() {
        val engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        val distance = engine.distanceM
        engine.pause(11_000)
        assertFalse(addAt(engine, fix(12_000, 19.001)))
        assertEquals(distance, engine.distanceM, 0.0)
    }

    @Test fun elapsedClockSkipsPauses() {
        val engine = OutingEngine()
        engine.pause(60_000)
        engine.resume(120_000) // 60 s of pause
        engine.pause(200_000)
        assertTrue(engine.isPaused)
        // at 300 s: 300 - 60 - 100 (open pause) = 140
        assertEquals(140_000, engine.elapsedMs(300_000))
        engine.finish(400_000)
        assertFalse(engine.isPaused)
        assertEquals(400_000 - 60_000 - 200_000, engine.elapsedMs(9_999_999))
    }

    @Test fun replayCutsAtPauses() {
        val fixes = ArrayList<Fix>()
        for (s in 0..10) fixes.add(fix(s * 1000L, 19.0 + 3.0 * s / 111_195.0))
        for (s in 0..10) fixes.add(fix(600_000L + s * 1000L, 19.01 + 3.0 * s / 111_195.0)) // second part, far away
        val replayed = OutingEngine.replay(fixes, listOf(PauseSpan(20_000, 590_000)))
        assertEquals(60.0, replayed.distanceM, 12.0) // 30 m + 30 m, without the jump
        assertTrue(replayed.countedFixes().size in 10..22)
    }

    @Test fun replaySkipsFixesInsideAPause() {
        val fixes = ArrayList<Fix>()
        for (s in 0..20) fixes.add(fix(s * 1000L, 19.0 + 3.0 * s / 111_195.0))
        val replayed = OutingEngine.replay(fixes, listOf(PauseSpan(8_000, 12_000)))
        assertTrue(replayed.countedFixes().none { it.tMs in 8_000..11_999 })
    }

    @Test fun replayOfAnOpenPauseIsPaused() {
        val replayed = OutingEngine.replay(emptyList(), listOf(PauseSpan(5_000, null)))
        assertTrue(replayed.isPaused)
    }

    @Test fun liveLastSplitIsNotSetByReplay() {
        val fixes = ArrayList<Fix>()
        for (s in 0..400) fixes.add(fix(s * 1000L, 19.0 + 3.0 * s / 111_195.0))
        val replayed = OutingEngine.replay(fixes, emptyList())
        assertEquals(1, replayed.snapshot(400_000).splits.size)
        assertNull(replayed.lastSplit)

        val live = OutingEngine()
        for (f in fixes) live.add(f, f.tMs)
        assertEquals(1, live.lastSplit!!.number)
    }

    @Test fun trailIsRunsOfMovingAndGap() {
        val engine = OutingEngine()
        for (s in 0..10) addAt(engine, fix(s * 1000L, 19.0 + 3.0 * s / 111_195.0))
        for (s in 0..10) addAt(engine, fix(60_000L + s * 1000L, 19.001 + 3.0 * s / 111_195.0))
        val trail = engine.snapshot(70_000).trail
        assertEquals(listOf(TrailKind.MOVING, TrailKind.GAP, TrailKind.MOVING), trail.map { it.kind })
        assertEquals(engine.countedFixes().size, trail.sumOf { it.fixes.size } - 2) // the two meeting fixes are shared
        assertTrue(OutingEngine().snapshot(0).trail.isEmpty())
    }
}
