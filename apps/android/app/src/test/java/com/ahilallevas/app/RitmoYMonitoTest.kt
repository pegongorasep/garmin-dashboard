package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RitmoYMonitoTest {
    @Test fun marcadorInterpolaElCruce() {
        val m = MarcadorKm()
        assertNull(m.registrar(0.0, 0))
        assertNull(m.registrar(990.0, 330_000))
        val k1 = m.registrar(1010.0, 336_000)!! // 10 de 20 m: a medio camino
        assertEquals(1, k1.numero)
        assertEquals(333_000.0, k1.ms.toDouble(), 50.0)
        val k2 = m.registrar(2005.0, 666_000)!!
        assertEquals(2, k2.numero)
        assertTrue(k2.ms in 320_000L..340_000L)
    }

    @Test fun marcadorSaltaVariosKm() {
        val m = MarcadorKm()
        m.registrar(0.0, 0)
        assertEquals(3, m.registrar(3100.0, 1_000_000)!!.numero)
        assertEquals(3, m.parciales.size)
    }

    @Test fun promedio() {
        assertEquals(360.0, Ritmos.promedio(1000.0, 360_000)!!, 0.01)
        assertNull(Ritmos.promedio(30.0, 60_000))
        assertNull(Ritmos.promedio(500.0, 5_000))
        assertEquals("–:––", FormatoSalida.ritmoOVacio(null))
        assertEquals("6:00", FormatoSalida.ritmoOVacio(360.0))
    }

    @Test fun marchas() {
        assertEquals(Marcha.QUIETO, Marchas.de(true, 300.0, 1000, 2000))
        assertEquals(Marcha.QUIETO, Marchas.de(false, null, 1000, 2000))
        assertEquals(Marcha.QUIETO, Marchas.de(false, 300.0, 1000, 20_000))
        assertEquals(Marcha.CORRE, Marchas.de(false, 300.0, 1000, 3000))
        assertEquals(Marcha.CAMINA, Marchas.de(false, 700.0, 1000, 3000))
    }

    @Test fun lados() {
        val este = listOf(Metros(0.0, 0.0), Metros(10.0, 1.0))
        assertEquals(1, Lados.de(este, -1))
        val oeste = listOf(Metros(0.0, 0.0), Metros(-12.0, 0.0))
        assertEquals(-1, Lados.de(oeste, 1))
        assertEquals(1, Lados.de(listOf(Metros(0.0, 0.0), Metros(0.5, 0.0)), 1)) // poco avance: conserva
        assertEquals(-1, Lados.de(listOf(Metros(0.0, 0.0), Metros(0.0, 30.0)), -1)) // norte puro: conserva
    }

    @Test fun poseQuietaSimetricaYEnElSuelo() {
        val p = PoseMonito.de(Marcha.QUIETO, 0.0)
        assertEquals(0f, p.hombro.x, 0f)
        assertEquals(p.pies[0].x, -p.pies[1].x, 0.01f)
        assertEquals(0f, p.pies[0].y, 1.5f)
    }

    @Test fun correInclinadoYPeriodico() {
        val a = PoseMonito.de(Marcha.CORRE, 0.7)
        val b = PoseMonito.de(Marcha.CORRE, 0.7 + 2 * Math.PI)
        assertEquals(PoseMonito.INCLINA, a.hombro.x, 0f)
        assertEquals(a.pies[0].x, b.pies[0].x, 0.001f)
        // las piernas van en contrafase
        val c = PoseMonito.de(Marcha.CORRE, 1.5)
        assertTrue(Math.abs(c.pies[0].x - c.pies[1].x) > 3f)
        val camina = PoseMonito.de(Marcha.CAMINA, 1.5)
        assertTrue(Math.abs(camina.pies[0].x - camina.pies[1].x) < Math.abs(c.pies[0].x - c.pies[1].x) + 20)
    }

    @Test fun enVivoMovimientoYKms() {
        val v = SalidaEnVivo()
        // 3 m/s hacia el norte, 400 s = 1200 m
        for (s in 0..400) v.agregar(PuntoGps(s * 1000L, 19.0 + 3.0 * s / 111_195.0, -99.0, 5.0, null))
        assertEquals(400_000.0, v.movimientoMs.toDouble(), 3_000.0)
        assertEquals(1, v.kms.size)
        assertEquals(333_000.0, v.kms[0].ms.toDouble(), 6_000.0)
        assertNotNull(v.ritmoPromedio())
        assertEquals(333.0, v.ritmoPromedio()!!, 8.0)
    }

    @Test fun paradoNoSumaMovimiento() {
        val v = SalidaEnVivo()
        for (s in 0..20) v.agregar(PuntoGps(s * 1000L, 19.0 + 3.0 * s / 111_195.0, -99.0, 5.0, null))
        val antes = v.movimientoMs
        for (s in 21..80) v.agregar(PuntoGps(s * 1000L, 19.0 + 60.0 / 111_195.0, -99.0, 5.0, null))
        assertEquals(antes.toDouble(), v.movimientoMs.toDouble(), 1_500.0)
    }

    @Test fun ritmoActualIncluyeCaminar() {
        assertEquals(720.0, Ritmos.actual(720.0, false, 1_000, 5_000)!!, 0.0) // walking 12:00/km
        assertNull(Ritmos.actual(720.0, true, 1_000, 5_000)) // paused
        assertNull(Ritmos.actual(720.0, false, 1_000, 20_000)) // no recent points
        assertNull(Ritmos.actual(null, false, 1_000, 5_000))
        assertNull(Ritmos.actual(2_400.0, false, 1_000, 5_000)) // slower than 30 min/km
    }
}
