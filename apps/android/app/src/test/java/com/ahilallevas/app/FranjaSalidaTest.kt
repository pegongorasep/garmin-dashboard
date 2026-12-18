package com.ahilallevas.app

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class FranjaSalidaTest {
    private val estado = EstadoSalida("a", 1_000L, "UTC")

    @Test fun textos() {
        assertEquals("23:41", FranjaSalida.tiempo(estado, 1_000L + (23 * 60 + 41) * 1000L))
        assertEquals("3.2", FranjaSalida.km(3_240.0))
        assertEquals("0.0", FranjaSalida.km(0.0))
    }

    @Test fun pausaNoCuentaEnElTiempo() {
        val e = estado.pausar(61_000L)
        assertEquals("01:00", FranjaSalida.tiempo(e, 600_000L))
    }

    @Test fun hayEnCursoSoloSinTerminar() {
        val viva = SalidaActiva(CarpetaSalida(Files.createTempDirectory("s").toFile()), estado, emptyList())
        assertTrue(FranjaSalida.hayEnCurso(viva, null))
        assertTrue(FranjaSalida.hayEnCurso(null, estado))
        assertFalse(FranjaSalida.hayEnCurso(null, null))
        assertFalse(FranjaSalida.hayEnCurso(null, estado.terminar(5_000L)))
        viva.terminar()
        assertFalse(FranjaSalida.hayEnCurso(viva, null))
    }

    @Test fun pendienteEnDisco() {
        val files = Files.createTempDirectory("files").toFile()
        assertNull(CarpetaSalida.enCursoPendiente(files))
        CarpetaSalida(File(CarpetaSalida.raiz(files), "t")).guardarEstado(estado.terminar(5_000L))
        assertNull(CarpetaSalida.enCursoPendiente(files))
        CarpetaSalida(File(CarpetaSalida.raiz(files), "x")).guardarEstado(estado)
        assertEquals("a", CarpetaSalida.enCursoPendiente(files)!!.second.id)
    }
}
