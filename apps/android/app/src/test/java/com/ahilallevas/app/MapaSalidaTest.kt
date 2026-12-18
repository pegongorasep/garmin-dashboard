package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MapaSalidaTest {
    @Test fun gpsLight() {
        assertEquals(SenalGps.BUENA, MapaSalida.senal(5.0, 1_000))
        assertEquals(SenalGps.BUENA, MapaSalida.senal(10.0, 3_000))
        assertEquals(SenalGps.DEBIL, MapaSalida.senal(10.1, 1_000))
        assertEquals(SenalGps.DEBIL, MapaSalida.senal(5.0, 3_001))
        assertEquals(SenalGps.DEBIL, MapaSalida.senal(20.0, 10_000))
        assertEquals(SenalGps.SIN_SENAL, MapaSalida.senal(20.1, 1_000))
        assertEquals(SenalGps.SIN_SENAL, MapaSalida.senal(5.0, 10_001))
        assertEquals(SenalGps.SIN_SENAL, MapaSalida.senal(null, null))
        assertEquals(SenalGps.SIN_SENAL, MapaSalida.senal(5.0, null))
    }

    @Test fun scaleFitsTheCanvas() {
        // 500 m across 320 px -> 0.64 px/m; 35 % of 400 px = 140 px -> 200 m is 128 px, 500 m is 320 px
        val b = MapaSalida.escala(0.64, 400.0)!!
        assertEquals(200, b.metros)
        assertEquals("200 m", b.etiqueta)
        assertEquals(128.0, b.px, 1e-9)
        val c = MapaSalida.escala(0.08, 400.0)!! // 2 km zoom: 1 km = 80 px, 2 km = 160 > 140
        assertEquals(1_000, c.metros)
        assertEquals("1 km", c.etiqueta)
        assertNull(MapaSalida.escala(0.0, 400.0))
        // Extreme zoom-in: nothing fits, falls back to the shortest
        assertEquals(50, MapaSalida.escala(100.0, 400.0)!!.metros)
        // Always inside the 35 % cap when something fits
        for (ppm in listOf(0.01, 0.05, 0.3, 1.0, 3.0)) {
            val s = MapaSalida.escala(ppm, 360.0)!!
            if (s.metros != 50) assertTrue(s.px <= 0.35 * 360.0 + 1e-9)
        }
    }

    private fun linea(vels: List<Double>, dtMs: Long = 1_000, hueco: Int = -1): List<PuntoGps> {
        val out = ArrayList<PuntoGps>()
        var t = 0L; var lon = 0.0
        out.add(PuntoGps(0, 0.0, 0.0, 5.0, null))
        vels.forEachIndexed { i, v ->
            val dt = if (i == hueco) 12_000L else dtMs
            t += dt
            lon += v * (dt / 1000.0) / 111_195.0
            out.add(PuntoGps(t, 0.0, lon, 5.0, null))
        }
        return out
    }

    @Test fun levelsAreRelativeToTheOuting() {
        val lenta = linea(List(30) { 2.0 } + List(30) { 4.0 })
        val n = MapaSalida.niveles(lenta)
        assertEquals(60, n.size)
        assertTrue(n[5] < n[55])
        assertEquals(0, n[2])
        assertEquals(MapaSalida.NIVELES - 1, n[58])
        // Same shape at double the speed gives the same levels
        val doble = MapaSalida.niveles(linea(List(30) { 4.0 } + List(30) { 8.0 }))
        assertEquals(n.toList(), doble.toList())
    }

    @Test fun constantPaceIsMidAndOutliersDoNotFlatten() {
        val n = MapaSalida.niveles(linea(List(20) { 3.0 }))
        assertTrue(n.all { it == MapaSalida.NIVELES / 2 })
        val v = List(50) { if (it % 2 == 0) 2.5 else 3.5 } .toMutableList()
        v[10] = 50.0 // GPS spike
        val m = MapaSalida.niveles(linea(v))
        assertTrue(m.toSet().size > 3) // the rest still spread over several levels
    }

    @Test fun gapsAreMarked() {
        val n = MapaSalida.niveles(linea(List(10) { 3.0 }, hueco = 4))
        assertEquals(MapaSalida.GAP, n[4])
        assertTrue(n.filterIndexed { i, _ -> i != 4 }.all { it >= 0 })
        assertEquals(0, MapaSalida.niveles(emptyList()).size)
        assertEquals(0, MapaSalida.niveles(linea(emptyList())).size)
        assertTrue(MapaSalida.niveles(linea(List(3) { 3.0 }, hueco = 0)).take(1).all { it == MapaSalida.GAP })
    }

    @Test fun gradientEnds() {
        assertEquals(MapaSalida.COLOR_GAP, MapaSalida.colorNivel(MapaSalida.GAP))
        assertNotEquals(MapaSalida.colorNivel(0), MapaSalida.colorNivel(MapaSalida.NIVELES - 1))
        assertEquals(0xFF, (MapaSalida.colorNivel(5) ushr 24) and 0xFF)
    }

    @Test fun percentile() {
        val a = doubleArrayOf(0.0, 10.0, 20.0, 30.0, 40.0)
        assertEquals(0.0, MapaSalida.percentil(a, 0.0), 1e-9)
        assertEquals(20.0, MapaSalida.percentil(a, 0.5), 1e-9)
        assertEquals(36.0, MapaSalida.percentil(a, 0.9), 1e-9)
    }
}
