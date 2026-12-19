package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EstadoSalidaTest {
    @Test fun tiempoSinPausas() {
        val e = EstadoSalida("x", 1_000_000, "UTC")
            .pausar(1_060_000).seguir(1_120_000) // 60 s de pausa
            .pausar(1_200_000)
        assertTrue(e.pausado)
        // a los 300 s: 300 - 60 - 100 (pausa abierta) = 140
        assertEquals(140_000, e.tiempoActivoMs(1_300_000))
        val fin = e.terminar(1_400_000)
        assertFalse(fin.pausado)
        assertEquals(1_400_000L, fin.terminadaMs)
        assertEquals(400_000 - 60_000 - 200_000, fin.tiempoActivoMs(9_999_999))
    }

    @Test fun recuperarMarcaPausaDesdeElUltimoPunto() {
        val e = EstadoSalida("x", 0, "UTC").recuperar(100_000, 500_000)
        assertFalse(e.pausado)
        assertEquals(100_000L, e.tiempoActivoMs(500_000))
    }
}
