package com.ahilallevas.app

import com.ahilallevas.app.outing.NO_ACCURACY_M
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FixSourceTest {
    @Test fun timeIsRelativeToTheStartOfTheOuting() {
        val p = FixSource.point(1_700_000_005_000, 19.4326, -99.1332, 4.5f, 2240.0, startMs = 1_700_000_000_000)
        assertEquals(PuntoGps(5_000, 19.4326, -99.1332, 4.5, 2240.0), p)
    }

    @Test fun missingAccuracyIsWorseThanAnyLimit() {
        val p = FixSource.point(10_000, 19.0, -99.0, null, null, startMs = 4_000)
        assertEquals(NO_ACCURACY_M, p.precision, 0.0)
        assertEquals(6_000, p.tMs)
        assertNull(p.alt)
    }

    @Test fun readyScreenFixStartsAtZero() {
        assertEquals(0L, FixSource.point(123_456, 19.0, -99.0, 8f, null, startMs = 123_456).tMs)
    }
}
