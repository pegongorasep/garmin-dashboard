package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Test

class FormatoSalidaTest {
    @Test fun formatos() {
        assertEquals("2.30", FormatoSalida.distancia(2300.0))
        assertEquals("31:05", FormatoSalida.tiempo(1_865_000))
        assertEquals("1:02:03", FormatoSalida.tiempo(3_723_000))
        assertEquals("5:42", FormatoSalida.ritmo(342.0))
        assertEquals("2.3 km · 31 min", FormatoSalida.notificacion(2300.0, 1_865_000))
        assertEquals("–:––", FormatoSalida.ritmoOVacio(null))
        assertEquals("6:00", FormatoSalida.ritmoOVacio(360.0))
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
