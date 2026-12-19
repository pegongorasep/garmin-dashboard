package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RitmoYMonitoTest {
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
}
