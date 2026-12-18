package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Test
import kotlin.math.cos

class MapCameraTest {
    @Test fun zoomZeroAtEquatorIsTileResolution() {
        assertEquals(0.0, MapCamera.zoomFor(156543.03392, 0.0), 1e-9)
    }

    @Test fun eachZoomLevelHalvesMetersPerDp() {
        assertEquals(1.0, MapCamera.zoomFor(156543.03392 / 2, 0.0), 1e-9)
        val lat = 19.4
        val mpd = 156543.03392 * cos(Math.toRadians(lat)) / Math.pow(2.0, 15.0)
        assertEquals(15.0, MapCamera.zoomFor(mpd, lat), 1e-9)
    }

    @Test fun metersPerDpFromCanvas() {
        // 2 px per metre at 2 px/dp = 1 dp per metre.
        assertEquals(1.0, MapCamera.metersPerDp(2.0, 2.0), 1e-12)
        assertEquals(0.0, MapCamera.metersPerDp(0.0, 2.0), 0.0)
    }

    @Test fun zoomIsClamped() {
        assertEquals(21.0, MapCamera.zoomFor(1e-6, 0.0), 0.0)
        assertEquals(0.0, MapCamera.zoomFor(1e9, 0.0), 0.0)
    }

    @Test fun localMetersRoundTrip() {
        val lat0 = 19.4; val lon0 = -99.1
        val m = Caminito.aMetros(listOf(PuntoGps(0, lat0, lon0, 5.0, null), PuntoGps(1000, lat0 + 0.002, lon0 + 0.003, 5.0, null)))[1]
        assertEquals(lat0 + 0.002, MapCamera.latOf(lat0, m.y), 1e-9)
        assertEquals(lon0 + 0.003, MapCamera.lonOf(lat0, lon0, m.x), 1e-9)
    }
}
