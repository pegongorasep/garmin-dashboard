package com.ahilallevas.app.sources

import androidx.health.connect.client.records.ExerciseSessionRecord as E
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset

class RawFactsTest {
    private val t0 = Instant.parse("2026-11-25T13:00:00Z")
    private val end = t0.plusSeconds(1800)
    private val zone = ZoneId.of("America/Mexico_City")
    private fun at(s: Long) = t0.plusSeconds(s)

    private fun session(type: Int = E.EXERCISE_TYPE_RUNNING, pausedS: Long = 0, vararg pauses: Pair<Instant, Instant>) = HcSession(
        "s1", t0, end, ZoneOffset.UTC, ZoneOffset.UTC, type, "com.x", pausedS, pauses.size, pauses.size, pauses.toList(),
    )

    private fun json(s: HcSession) = StandardConverter.activity(s, 5000.0, emptyList(), zone, end)!!.json()

    private fun list(vararg p: Pair<Long, Long>) = StandardConverter.pauseList(t0, end, p.map { at(it.first) to at(it.second) })

    private fun pausas(s: HcSession): List<List<Any>> = json(s).getJSONArray("pausas").let { a ->
        List(a.length()) { i -> a.getJSONArray(i).let { r -> listOf(r.getString(0), r.getLong(1), r.getLong(2)) } }
    }

    @Test fun rawTypeIsTheHealthConnectCodeAndAlwaysSent() {
        assertEquals(E.EXERCISE_TYPE_RUNNING, json(session()).getInt("tipo_origen"))
        assertEquals("correr", json(session()).getString("tipo"))
        assertEquals(E.EXERCISE_TYPE_STRENGTH_TRAINING, json(session(E.EXERCISE_TYPE_STRENGTH_TRAINING)).getInt("tipo_origen"))
    }

    @Test fun rawTypeOfAnUnknownKindIsSentToo() {
        val j = StandardConverter.activity(session(type = 9999), null, emptyList(), zone, end)!!.json()
        assertEquals(9999, j.getInt("tipo_origen"))
    }

    @Test fun pauseListHasNoKeyWithoutPauses() {
        assertFalse(json(session()).has("pausas"))
        assertFalse(json(session(pausedS = 0)).has("pausas"))
    }

    @Test fun pauseListIsSentAsPausaFromTo() {
        val s = session(E.EXERCISE_TYPE_RUNNING, 120, at(600) to at(720))
        assertEquals(listOf(listOf("pausa", 600L, 720L)), pausas(s))
        assertEquals(120, json(s).getInt("pausa_s"))
    }

    @Test fun pauseListIsSortedAndMergedWhenOverlapping() {
        assertEquals(listOf(100L to 200L, 600L to 900L), list(650L to 900L, 100L to 200L, 600L to 700L))
        assertEquals(listOf(600L to 900L), list(900L to 900L, 620L to 700L, 600L to 900L))
    }

    @Test fun touchingPausesAreMerged() {
        assertEquals(listOf(100L to 300L), list(100L to 200L, 200L to 300L))
    }

    @Test fun pauseListIsClippedToTheWorkout() {
        assertEquals(listOf(0L to 50L, 1700L to 1800L), list(-100L to 50L, 1700L to 2500L))
    }

    @Test fun pausesOutsideOrEmptyAreDropped() {
        assertEquals(emptyList<Pair<Long, Long>>(), list(-100L to -10L, 1900L to 2000L, 300L to 300L, 500L to 400L))
    }

    @Test fun pauseSecondsAreIntegersFromTheStartAndFromIsBeforeTo() {
        val p = StandardConverter.pauseList(t0, end, listOf(t0.plusMillis(10_900) to t0.plusMillis(10_950), t0.plusMillis(20_900) to t0.plusMillis(31_700)))
        assertEquals(listOf(20L to 31L), p)
        assertTrue(p.all { it.first < it.second })
    }

    @Test fun pauseListHasAtMostTwoHundredEntries() {
        val many = (0 until 300L).map { at(it * 5) to at(it * 5 + 2) }
        assertEquals(200, StandardConverter.pauseList(t0, end, many).size)
        assertEquals(200, pausas(session(E.EXERCISE_TYPE_RUNNING, 600, *many.toTypedArray())).size)
    }

    @Test fun noExtrasKeyIsEverSent() {
        assertFalse(json(session(E.EXERCISE_TYPE_RUNNING, 120, at(600) to at(720))).has("extras"))
    }
}
