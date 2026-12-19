package com.ahilallevas.app.outing

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OutingRulesTest {
    private fun fix(tMs: Long, lat: Double, accuracy: Double) = Fix(tMs, lat, -99.0, accuracy, null)

    @Test fun servedValuesInsideTheRangeAreUsed() {
        val r = OutingRules.fromValues(7, mapOf("max_accuracy_m" to 15.0, "pace_stale_ms" to 8_000.0))
        assertEquals(7, r.version)
        assertEquals(15.0, r.maxAccuracyM, 0.0)
        assertEquals(8_000L, r.paceStaleMs)
        assertEquals(OutingRules().maxSpeedMps, r.maxSpeedMps, 0.0) // not served: the default stays
    }

    @Test fun valuesOutsideTheRangeFallBackToTheDefault() {
        val range = OutingRules.RANGES.getValue("max_accuracy_m")
        val tooHigh = OutingRules.fromValues(2, mapOf("max_accuracy_m" to range.endInclusive + 1))
        val tooLow = OutingRules.fromValues(2, mapOf("max_accuracy_m" to range.start - 1))
        val notANumber = OutingRules.fromValues(2, mapOf("max_accuracy_m" to Double.NaN))
        for (r in listOf(tooHigh, tooLow, notANumber)) assertEquals(OutingRules().maxAccuracyM, r.maxAccuracyM, 0.0)
        val edge = OutingRules.fromValues(2, mapOf("max_accuracy_m" to range.endInclusive))
        assertEquals(range.endInclusive, edge.maxAccuracyM, 0.0)
    }

    @Test fun unknownKeysAreIgnored() {
        assertEquals(OutingRules(version = 3), OutingRules.fromValues(3, mapOf("nope" to 1.0)))
    }

    @Test fun everyDefaultIsInsideItsRange() {
        for ((key, value) in OutingRules().toValues()) assertTrue(key, value in OutingRules.RANGES.getValue(key))
        assertEquals(OutingRules().toValues().keys, OutingRules.RANGES.keys)
    }

    @Test fun valuesRoundTrip() {
        val r = OutingRules.fromValues(4, mapOf("min_step_m" to 3.0, "gait_stale_ms" to 7_000.0))
        assertEquals(r, OutingRules.fromValues(4, r.toValues()))
    }

    @Test fun theEngineFollowsItsRules() {
        val strict = OutingRules.fromValues(2, mapOf("max_accuracy_m" to 8.0))
        assertTrue(OutingEngine().add(fix(0, 19.0, 12.0), 0))
        assertFalse(OutingEngine(strict).add(fix(0, 19.0, 12.0), 0))
        assertEquals(GpsStatus.WEAK, OutingEngine.gpsStatus(12.0, 1_000))
        assertEquals(GpsStatus.NONE, OutingEngine.gpsStatus(12.0, 1_000, strict))
    }
}
