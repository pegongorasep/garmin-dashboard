package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ZoomMapaTest {
    private val libre = 320.0
    private val ancho = 360.0

    @Test fun maxZoomShowsHundredMetersAcross() {
        val auto = 2_000.0
        val zMax = ZoomMapa.zoomMax(auto, libre, libre, ancho)
        val lado = ZoomMapa.lado(auto, zMax, zMax)
        val pxPorM = libre / lado
        assertEquals(100.0, ancho / pxPorM, 1e-6)
        assertEquals(20, MapaSalida.escala(pxPorM, ancho)!!.metros)
    }

    @Test fun zoomOutStopsAtTwiceTheAutoFraming() {
        val zMax = ZoomMapa.zoomMax(2_000.0, libre, libre, ancho)
        assertEquals(0.5, ZoomMapa.aplicar(1.0, 0.2, zMax), 0.0)
        assertEquals(0.5, ZoomMapa.aplicar(3.0, 0.001, zMax), 0.0)
        assertEquals(4_000.0, ZoomMapa.lado(2_000.0, 0.1, zMax), 1e-9)
    }

    @Test fun zoomInIsClampedToMax() {
        val zMax = ZoomMapa.zoomMax(2_000.0, libre, libre, ancho)
        assertEquals(zMax, ZoomMapa.aplicar(2.0, 1000.0, zMax), 1e-9)
    }

    @Test fun smallAutoFramingCannotZoomIn() {
        assertEquals(1.0, ZoomMapa.zoomMax(50.0, libre, libre, ancho), 0.0)
    }

    @Test fun slowPinchAccumulatesWithoutSnapping() {
        // 60 events of +1 % each from the auto framing: the old per-event snap reset every one of them.
        val zMax = 8.0
        var z = 1.0
        repeat(60) { z = ZoomMapa.aplicar(z, 1.01, zMax) }
        assertEquals(Math.pow(1.01, 60.0), z, 1e-9)
        assertTrue(z > 1.8)
        // and the same slow pinch inward
        repeat(60) { z = ZoomMapa.aplicar(z, 1 / 1.01, zMax) }
        assertEquals(1.0, z, 1e-9)
    }

    @Test fun snapsToAutoOnlyWhenTheGestureEnds() {
        val zMax = 8.0
        assertEquals(1.0, ZoomMapa.alTerminar(1.03, zMax), 0.0)
        assertEquals(1.0, ZoomMapa.alTerminar(0.97, zMax), 0.0)
        assertEquals(1.2, ZoomMapa.alTerminar(1.2, zMax), 0.0)
        assertEquals(0.8, ZoomMapa.alTerminar(0.8, zMax), 0.0)
        assertEquals(0.5, ZoomMapa.alTerminar(0.1, zMax), 0.0)
        assertEquals(1.0, VistaMapa(1.02).alTerminar(zMax).zoom, 0.0)
    }

    @Test fun pinchComposes() {
        assertEquals(2.25, ZoomMapa.aplicar(1.5, 1.5, 10.0), 1e-9)
        assertEquals(1.0, ZoomMapa.aplicar(1.0, Double.NaN, 10.0), 0.0)
    }

    @Test fun dragMovesTheCentreOppositeToTheFinger() {
        // 2 px per metre: finger 20 px right and 10 px down -> centre 10 m west, 5 m south
        val (x, y) = ZoomMapa.mover(100.0, 100.0, 20.0, 10.0, 2.0)
        assertEquals(90.0, x, 1e-9)
        assertEquals(105.0, y, 1e-9)
    }

    @Test fun panIsClampedSoTheRouteStaysInView() {
        // route spans 0..1000 m, view half-width 200 m: centre may go 160 m past either end
        assertEquals(1_160.0, ZoomMapa.limitarCentro(5_000.0, 0.0, 1_000.0, 200.0), 1e-9)
        assertEquals(-160.0, ZoomMapa.limitarCentro(-5_000.0, 0.0, 1_000.0, 200.0), 1e-9)
        assertEquals(500.0, ZoomMapa.limitarCentro(500.0, 0.0, 1_000.0, 200.0), 0.0)
    }

    @Test fun panStopsFollowingAndAutoRestoresIt() {
        var v = VistaMapa.AUTO
        assertTrue(v.esAuto)
        v = v.gesto(1.0, 8.0, 10.0, 10.0, 5.0, 0.0, 1.0)
        assertTrue(v.conPan)
        assertFalse(v.esAuto)
        assertEquals(5.0, v.panX!!, 1e-9)
        assertTrue(VistaMapa.AUTO.esAuto)
    }

    @Test fun zoomAloneKeepsFollowingButIsNotAuto() {
        val v = VistaMapa.AUTO.gesto(1.5, 8.0, 0.0, 0.0, 0.0, 0.0, 1.0)
        assertFalse(v.conPan)
        assertFalse(v.esAuto)
    }
}
