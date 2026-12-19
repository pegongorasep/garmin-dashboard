package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SalidaEnVivoTest {
    // 0.0001 grado de latitud = ~11.12 m
    private fun p(t: Long, lat: Double, lon: Double = -99.0, prec: Double = 5.0) = PuntoGps(t, lat, lon, prec, null)

    /** Ruta hacia el norte a `v` m/s, un punto por segundo. */
    private fun ruta(v: Double, segundos: Int, desde: Long = 0, lat0: Double = 19.0): List<PuntoGps> =
        (0..segundos).map { s -> p(desde + s * 1000L, lat0 + v * s / 111_195.0) }

    @Test fun haversineConocida() {
        val d = SalidaEnVivo.haversine(19.0, -99.0, 19.01, -99.0)
        assertEquals(1112.0, d, 5.0)
    }

    @Test fun distanciaDeRutaSintetica() {
        val v = SalidaEnVivo()
        ruta(3.0, 100).forEach { v.agregar(it) }
        assertEquals(300.0, v.distanciaM, 6.0) // sube de 5 m en 5 m: pierde menos de un paso
    }

    @Test fun ignoraPrecisionMala() {
        val v = SalidaEnVivo()
        v.agregar(p(0, 19.0))
        assertFalse(v.agregar(p(1000, 19.001, prec = 25.0)))
        assertEquals(0.0, v.distanciaM, 0.0)
        assertTrue(v.agregar(p(2000, 19.00005)))
        assertEquals(5.6, v.distanciaM, 0.5)
    }

    @Test fun ignoraSaltosImposibles() {
        val v = SalidaEnVivo()
        v.agregar(p(0, 19.0))
        assertFalse(v.agregar(p(1000, 19.01))) // 1.1 km en 1 s
        assertEquals(0.0, v.distanciaM, 0.0)
        assertTrue(v.agregar(p(2000, 19.00006)))
    }

    @Test fun ignoraTiempoQueNoAvanza() {
        val v = SalidaEnVivo()
        v.agregar(p(1000, 19.0))
        assertFalse(v.agregar(p(1000, 19.00001)))
        assertFalse(v.agregar(p(500, 19.00001)))
    }

    @Test fun ritmoRecienteCaminando() {
        val v = SalidaEnVivo()
        ruta(1.4, 60).forEach { v.agregar(it) } // 1.4 m/s = ~714 s/km
        assertEquals(714.0, v.ritmoReciente()!!, 15.0)
        assertNotNull(v.ritmoReciente()) // walking pace is kept (no 9:00 cut)
    }

    @Test fun ritmoRecienteCorriendo() {
        val v = SalidaEnVivo()
        ruta(3.0, 60).forEach { v.agregar(it) } // 3 m/s = ~333 s/km
        assertEquals(333.0, v.ritmoReciente()!!, 10.0)
        assertNotNull(v.ritmoReciente())
    }

    @Test fun ritmoSoloUsaLosUltimos30s() {
        val v = SalidaEnVivo()
        ruta(1.0, 60).forEach { v.agregar(it) }
        val lat0 = 19.0 + 60 / 111_195.0
        (1..40).forEach { s -> v.agregar(p(60_000L + s * 1000L, lat0 + 4.0 * s / 111_195.0)) } // ahora a 4 m/s
        assertEquals(250.0, v.ritmoReciente()!!, 10.0)
    }

    @Test fun ritmoSinDatosSuficientes() {
        val v = SalidaEnVivo()
        assertNull(v.ritmoReciente())
        v.agregar(p(0, 19.0)); v.agregar(p(3000, 19.00003))
        assertNull(v.ritmoReciente()) // menos de 10 s
    }

    @Test fun cortarTramoNoSumaElSalto() {
        val v = SalidaEnVivo()
        ruta(3.0, 10).forEach { v.agregar(it) }
        val d = v.distanciaM
        v.cortarTramo()
        // otro lugar, 10 minutos despues, sin velocidad imposible
        assertTrue(v.agregar(p(610_000, 19.002)))
        assertEquals(d, v.distanciaM, 0.0)
    }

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

    @Test fun reconstruirDesdePuntosCortaEnLasPausas() {
        val inicio = 1_000_000L
        val pts = ruta(3.0, 10) + ruta(3.0, 10, desde = 600_000, lat0 = 19.01) // segundo tramo lejos
        val e = EstadoSalida("x", inicio, "UTC").pausar(inicio + 20_000).seguir(inicio + 590_000)
        val v = SalidaEnVivo.desdePuntos(pts, e)
        assertEquals(60.0, v.distanciaM, 12.0) // 30 m + 30 m, sin el salto
        assertTrue(v.trazoCopia().size in 10..22)
    }

    @Test fun recuperarMarcaPausaDesdeElUltimoPunto() {
        val e = EstadoSalida("x", 0, "UTC").recuperar(100_000, 500_000)
        assertFalse(e.pausado)
        assertEquals(100_000L, e.tiempoActivoMs(500_000))
    }

    @Test fun puntoACincoMetrosNoEntra() {
        val v = SalidaEnVivo()
        v.agregar(p(0, 19.0))
        assertFalse(v.agregar(p(5_000, 19.00003))) // 3.3 m
        assertTrue(v.agregar(p(8_000, 19.00006))) // 6.7 m desde el ultimo que conto
        assertEquals(2, v.trazoCopia().size)
    }

    @Test fun precisionMayorA20Descarta() {
        val v = SalidaEnVivo()
        v.agregar(p(0, 19.0))
        assertFalse(v.agregar(p(5_000, 19.001, prec = 21.0)))
        assertTrue(v.agregar(p(10_000, 19.001, prec = 20.0)))
    }

    @Test fun paradoNoSumaNiMueve() {
        val v = SalidaEnVivo()
        ruta(3.0, 10).forEach { v.agregar(it) }
        val d = v.distanciaM
        val n = v.trazoCopia().size
        // 5 minutos parado con ruido de ~1 m
        (1..300).forEach { s -> v.agregar(p(10_000L + s * 1000L, 19.0 + 30.0 / 111_195.0 + (s % 2) * 0.00001)) }
        assertEquals(d, v.distanciaM, 0.0)
        assertEquals(n, v.trazoCopia().size)
    }

    @Test fun velocidadMinimaDescartaDerivaLenta() {
        val v = SalidaEnVivo()
        v.agregar(p(0, 19.0))
        assertFalse(v.agregar(p(20_000, 19.00006))) // 6.7 m en 20 s = 0.33 m/s
    }

    @Test fun formatos() {
        assertEquals("2.30", FormatoSalida.distancia(2300.0))
        assertEquals("31:05", FormatoSalida.tiempo(1_865_000))
        assertEquals("1:02:03", FormatoSalida.tiempo(3_723_000))
        assertEquals("5:42", FormatoSalida.ritmo(342.0))
        assertEquals("2.3 km · 31 min", FormatoSalida.notificacion(2300.0, 1_865_000))
    }

    @Test fun formatosMillas() {
        val mi = DistanceUnit.MILES
        assertEquals("1.00", FormatoSalida.distancia(1609.344, mi))
        assertEquals("mi", FormatoSalida.unidadDistancia(mi))
        assertEquals("/mi", FormatoSalida.unidadRitmo(mi))
        assertEquals("/km", FormatoSalida.unidadRitmo())
        assertEquals("9:39", FormatoSalida.ritmo(360.0, mi)) // 6:00/km = 9:39/mi
        assertEquals("–:––", FormatoSalida.ritmoOVacio(null, mi))
        assertEquals("1.4 mi · 31 min", FormatoSalida.notificacion(2300.0, 1_865_000, mi))
    }
}
