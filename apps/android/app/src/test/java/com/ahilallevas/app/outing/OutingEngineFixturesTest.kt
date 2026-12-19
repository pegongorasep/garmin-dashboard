package com.ahilallevas.app.outing

import com.ahilallevas.app.FixtureResults
import com.ahilallevas.app.GpsFixture
import com.ahilallevas.app.GpsFixtureFiles
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Runs every shared GPS fixture (apps/shared/gps_fixtures) through the bare `OutingEngine`: no files, no clock,
 * no Android classes. This is the test that is ported to Swift. A fix reaches the engine at its own time.
 */
class OutingEngineFixturesTest {
    @Test fun everyFixtureMatchesItsExpectedResult() {
        val fixtures = GpsFixtureFiles.loadAll()
        assertTrue("fixtures not found in ${GpsFixtureFiles.folder()}", fixtures.size >= 9)
        val failures = ArrayList<String>()
        for (fixture in fixtures) {
            val expected = fixture.expected
            if (expected == null) {
                failures.add("${fixture.name}: no expected block recorded")
                continue
            }
            val difference = GpsFixtureFiles.difference(expected, FixtureResults.of(run(fixture)))
            if (difference != null) failures.add("${fixture.name}: $difference")
        }
        assertTrue(failures.joinToString("\n"), failures.isEmpty())
    }

    private fun run(fixture: GpsFixture): OutingSnapshot {
        var engine = OutingEngine()
        val savedFixes = ArrayList<Fix>() // what the app wrote to disk: every fix received while not paused
        val pauses = ArrayList<PauseSpan>()
        for (event in fixture.events) {
            val isPaused = pauses.isNotEmpty() && pauses[pauses.size - 1].endMs == null
            when (event.type) {
                "fix" -> {
                    val fix = Fix(event.tMs, event.lat, event.lon, event.accuracyM, event.altM)
                    if (!isPaused) savedFixes.add(fix)
                    engine.add(fix, event.tMs)
                }
                "pause" -> {
                    if (!isPaused) pauses.add(PauseSpan(event.tMs, null))
                    engine.pause(event.tMs)
                }
                "resume" -> {
                    if (isPaused) {
                        val open = pauses[pauses.size - 1]
                        pauses[pauses.size - 1] = PauseSpan(open.startMs, maxOf(event.tMs, open.startMs))
                    }
                    engine.resume(event.tMs)
                }
                "restart" -> {
                    // The process died after the last event: the time from the last saved fix to now is a pause.
                    val lastSavedMs = if (savedFixes.isEmpty()) 0L else savedFixes[savedFixes.size - 1].tMs
                    if (!isPaused && event.tMs > lastSavedMs) pauses.add(PauseSpan(lastSavedMs, event.tMs))
                    engine = OutingEngine.replay(savedFixes, pauses)
                }
                else -> throw IllegalArgumentException("unknown event type ${event.type}")
            }
        }
        return engine.snapshot(fixture.nowMs)
    }
}
