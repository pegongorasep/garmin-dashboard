package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CaminitoTest {
    private fun m(x: Double, y: Double) = Metros(x, y)
    private fun gps(lat: Double, lon: Double) = PuntoGps(0, lat, lon, 5.0, null)

    @Test fun escalones() {
        assertEquals(500.0, Caminito.escalonM(0), 0.0)
        assertEquals(1000.0, Caminito.escalonM(1), 0.0)
        assertEquals(2000.0, Caminito.escalonM(2), 0.0)
        assertEquals(4000.0, Caminito.escalonM(3), 0.0)
    }

    @Test fun inicioEs500mCentradoEnElPrimerPunto() {
        val e = EncuadreVivo().actualizar(listOf(m(10.0, 20.0)), 300.0, 600.0)
        assertEquals(500.0, e.ladoM, 0.0)
        assertEquals(10.0, e.cx, 0.0)
        assertEquals(20.0, e.cy, 0.0)
    }

    @Test fun noRecentraMientrasNoPaseDel80() {
        val v = EncuadreVivo()
        val tr = mutableListOf(m(0.0, 0.0))
        v.actualizar(tr, 400.0, 400.0)
        // lado 500 m -> mitad 250 m; 80 % = 200 m
        tr.add(m(150.0, 0.0))
        val e = v.actualizar(tr, 400.0, 400.0)
        assertEquals(0.0, e.cx, 0.0)
        tr.add(m(190.0, 0.0))
        assertEquals(0.0, v.actualizar(tr, 400.0, 400.0).cx, 0.0)
    }

    @Test fun recentraAlPasarDel80ConElMismoZoom() {
        val v = EncuadreVivo()
        val tr = mutableListOf(m(0.0, 0.0))
        v.actualizar(tr, 400.0, 400.0)
        tr.add(m(210.0, 0.0))
        val e = v.actualizar(tr, 400.0, 400.0)
        assertEquals(500.0, e.ladoM, 0.0)
        assertEquals(105.0, e.cx, 0.001)
    }

    @Test fun alejaPorEscalonesYNuncaSeAcerca() {
        val v = EncuadreVivo()
        val tr = mutableListOf(m(0.0, 0.0))
        var previo = v.actualizar(tr, 400.0, 400.0)
        val escalones = mutableSetOf(previo.ladoM)
        for (x in 1..60) {
            tr.add(m(x * 50.0, 0.0)) // hasta 3 km
            val e = v.actualizar(tr, 400.0, 400.0)
            assertTrue(e.ladoM >= previo.ladoM)
            assertTrue(e.ladoM in listOf(500.0, 1000.0, 2000.0, 4000.0, 8000.0))
            escalones.add(e.ladoM)
            previo = e
        }
        assertTrue(escalones.containsAll(listOf(500.0, 1000.0, 2000.0, 8000.0)) || escalones.size >= 4)
        // regresar al inicio no acerca el zoom
        repeat(60) { x -> tr.add(m(3000.0 - x * 50.0, 0.0)); assertTrue(v.actualizar(tr, 400.0, 400.0).ladoM >= previo.ladoM) }
    }

    @Test fun primeraVezConRutaLargaAjustaElZoom() {
        val tr = listOf(m(0.0, 0.0), m(900.0, 0.0))
        val e = EncuadreVivo().actualizar(tr, 400.0, 400.0)
        assertEquals(2000.0, e.ladoM, 0.0) // 900 m > 60 % de 1 km
        assertEquals(450.0, e.cx, 0.001)
    }

    @Test fun ajustarTieneMinimoDe500() {
        val e = Caminito.ajustar(listOf(m(0.0, 0.0), m(20.0, 10.0)), 400.0, 300.0)
        assertEquals(500.0, e.ladoM, 0.0)
        assertEquals(10.0, e.cx, 0.001)
    }

    @Test fun ajustarCabeCompleta() {
        val tr = listOf(m(0.0, 0.0), m(3000.0, 1000.0))
        val libreX = 360.0; val libreY = 260.0
        val e = Caminito.ajustar(tr, libreX, libreY)
        val xy = Caminito.aPantalla(tr, e, 400f, 300f, 20f)
        xy.forEach { (x, y) ->
            assertTrue(x in 19.99f..380.01f)
            assertTrue(y in 19.99f..280.01f)
        }
        assertTrue(xy.last().second < xy.first().second) // norte arriba
    }

    @Test fun cincoCientosMetrosEsLadoCorto() {
        // 250 m al este con lado 500: ocupa la mitad del lado libre
        val xy = Caminito.aPantalla(listOf(m(0.0, 0.0), m(250.0, 0.0)), Encuadre(0.0, 0.0, 500.0), 400f, 400f, 20f)
        assertEquals(200f, xy[0].first, 0.01f)
        assertEquals(380f, xy[1].first, 0.5f) // 250 m * 0.72 px/m = 180 px
    }

    @Test fun suavizaPromediaVecinos() {
        val pts = listOf(gps(0.0, 0.0), gps(0.0, 3.0), gps(0.0, 0.0), gps(0.0, 3.0), gps(0.0, 0.0))
        val s = Caminito.suavizar(pts)
        assertEquals(5, s.size)
        assertEquals(1.5, s[2].lon, 0.7) // mucho menos dentado que 0/3
        assertTrue(Caminito.suavizar(pts.take(2)).size == 2)
    }

    @Test fun aMetrosEscalaCorrecta() {
        val r = Caminito.aMetros(listOf(gps(19.0, -99.0), gps(19.001, -99.0)))
        assertEquals(111.2, r[1].y, 0.2)
        assertEquals(0.0, r[1].x, 0.001)
    }
}
