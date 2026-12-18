package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ZoomMapaTest {
    private val libre = 320.0
    private val ancho = 360.0

    @Test fun maxZoomShowsTwoHundredMetersAcross() {
        val auto = 2_000.0
        val zMax = ZoomMapa.zoomMax(auto, libre, libre, ancho)
        val lado = ZoomMapa.lado(auto, zMax, zMax)
        val pxPorM = libre / lado
        assertEquals(200.0, ancho / pxPorM, 1e-6)
        assertEquals(50, MapaSalida.escala(pxPorM, ancho)!!.metros)
    }

    @Test fun neverZoomsOutPastAuto() {
        val zMax = ZoomMapa.zoomMax(2_000.0, libre, libre, ancho)
        assertEquals(1.0, ZoomMapa.aplicar(1.0, 0.2, zMax), 0.0)
        assertEquals(1.0, ZoomMapa.aplicar(3.0, 0.01, zMax), 0.0)
        assertEquals(2_000.0, ZoomMapa.lado(2_000.0, 0.3, zMax), 1e-9)
    }

    @Test fun zoomInIsClampedToMax() {
        val zMax = ZoomMapa.zoomMax(2_000.0, libre, libre, ancho)
        assertEquals(zMax, ZoomMapa.aplicar(2.0, 1000.0, zMax), 1e-9)
    }

    @Test fun smallAutoFramingStillHasAtLeastNoZoomBelowOne() {
        // Auto framing already tighter than 200 m across: no zoom range at all.
        assertEquals(1.0, ZoomMapa.zoomMax(100.0, libre, libre, ancho), 0.0)
    }

    @Test fun nearOneSnapsToAuto() {
        val zMax = 8.0
        val z = ZoomMapa.aplicar(1.5, 0.7, zMax)
        assertEquals(1.0, z, 0.0)
        assertFalse(ZoomMapa.activo(z))
        assertTrue(ZoomMapa.activo(ZoomMapa.aplicar(1.0, 1.5, zMax)))
    }

    @Test fun pinchComposes() {
        assertEquals(2.25, ZoomMapa.aplicar(1.5, 1.5, 10.0), 1e-9)
        assertEquals(1.0, ZoomMapa.aplicar(1.0, Double.NaN, 10.0), 0.0)
    }
}
