package com.ahilallevas.app.sources

import androidx.health.connect.client.records.ExerciseSessionRecord as E
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset

class PausesTest {
    private val t0 = Instant.parse("2026-11-25T13:00:00Z")
    private val end = t0.plusSeconds(1800)
    private val zone = ZoneId.of("America/Mexico_City")
    private fun at(s: Long) = t0.plusSeconds(s)
    private fun paused(vararg p: Pair<Long, Long>) = StandardConverter.pausedSeconds(t0, end, p.map { at(it.first) to at(it.second) })

    private fun session(pausedS: Long = 0, pauseSegments: Int = 0, segments: Int = 0) = HcSession(
        "s1", t0, end, ZoneOffset.UTC, ZoneOffset.UTC, E.EXERCISE_TYPE_RUNNING, "com.x", pausedS, pauseSegments, segments,
    )

    @Test fun noSegmentsNoPause() = assertEquals(0L, paused())

    @Test fun onePause() = assertEquals(120L, paused(600L to 720L))

    @Test fun overlappingPausesCountOnce() = assertEquals(200L, paused(600L to 700L, 650L to 800L))

    @Test fun nestedAndUnsortedPausesCountOnce() = assertEquals(350L, paused(900L to 950L, 600L to 900L, 620L to 700L))

    @Test fun pauseStickingOutPastTheEndIsClipped() = assertEquals(100L, paused(1700L to 2500L))

    @Test fun pauseBeforeTheStartIsClipped() = assertEquals(50L, paused(-100L to 50L))

    @Test fun pauseOutsideTheSessionIsIgnored() = assertEquals(0L, paused(-100L to -10L, 1900L to 2000L))

    @Test fun jsonHasNoKeyWithoutPauses() {
        val j = StandardConverter.activity(session(segments = 3), 5000.0, emptyList(), zone, end)!!.json()
        assertFalse(j.has("pausa_s"))
        assertFalse(j.has("pausa_manual_s"))
        assertFalse(j.has("pausa_auto_s"))
    }

    @Test fun jsonCarriesPausesAndKeepsTheTotalDuration() {
        val j = StandardConverter.activity(session(pausedS = 120, pauseSegments = 1, segments = 3), 5000.0, emptyList(), zone, end)!!.json()
        assertEquals(120, j.getInt("pausa_s"))
        assertEquals(1800, j.getInt("duracion_s"))
        assertFalse(j.has("pausa_manual_s"))
    }

    @Test fun pauseNeverExceedsTheTotal() {
        val j = StandardConverter.activity(session(pausedS = 99_999, pauseSegments = 1), 5000.0, emptyList(), zone, end)!!.json()
        assertTrue(j.getLong("pausa_s") <= j.getLong("duracion_s"))
    }

    @Test fun diagnosticCountsSegments() {
        val a = StandardConverter.activity(session(pausedS = 120, pauseSegments = 2, segments = 5), 5000.0, emptyList(), zone, end)!!
        val d = Diagnostics.build(DeviceInfo("1", 35, "Pixel"), emptySet(), false, listOf(a, a), null)
        assertEquals(10, d["segmentos"])
        assertEquals(4, d["segmentos_pausa"])
    }

    @Test fun diagnosticOmitsSegmentCountsWhenNoneWereWritten() {
        val a = StandardConverter.activity(session(), 5000.0, emptyList(), zone, end)!!
        val d = Diagnostics.build(DeviceInfo("1", 35, "Pixel"), emptySet(), false, listOf(a), null)
        assertFalse(d.containsKey("segmentos"))
    }
}
