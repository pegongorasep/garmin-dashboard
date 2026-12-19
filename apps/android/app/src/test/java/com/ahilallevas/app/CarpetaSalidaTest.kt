package com.ahilallevas.app

import java.io.File
import java.nio.file.Files
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CarpetaSalidaTest {
    private fun carpeta(): CarpetaSalida {
        val raiz = Files.createTempDirectory("salidas").toFile()
        return CarpetaSalida(File(raiz, "abc"))
    }

    @Test fun escribirYLeerPuntos() {
        val c = carpeta()
        val a = PuntoGps(0, 19.4326, -99.1332, 4.5, 2240.0)
        val b = PuntoGps(1000, 19.43261, -99.13321, 3.0, null)
        c.agregarPunto(a); c.agregarPunto(b)
        assertEquals(listOf(a, b), c.leerPuntos())
        assertEquals("0,19.4326,-99.1332,4.5,2240.0", File(c.dir, "puntos.csv").readLines()[0])
        assertEquals("1000,19.43261,-99.13321,3.0,", File(c.dir, "puntos.csv").readLines()[1])
    }

    @Test fun lineaRotaDelFinalSeIgnora() {
        val c = carpeta()
        c.agregarPunto(PuntoGps(0, 19.0, -99.0, 5.0, null))
        File(c.dir, "puntos.csv").appendText("1000,19.00")
        assertEquals(1, c.leerPuntos().size)
    }

    @Test fun sinArchivoNoHayPuntos() {
        assertTrue(carpeta().leerPuntos().isEmpty())
    }

    @Test fun estadoSeGuardaYSeRecupera() {
        val c = carpeta()
        val e = EstadoSalida("abc", 1_000, "America/Mexico_City").pausar(2_000).seguir(3_000).pausar(4_000)
        c.guardarEstado(e)
        assertEquals(e, c.leerEstado())
        val t = e.terminar(5_000).copy(guardada = true)
        c.guardarEstado(t)
        val leido = c.leerEstado()!!
        assertTrue(leido.terminada && leido.guardada)
        assertEquals(t, leido)
    }

    @Test fun estadoRotoOFaltanteDaNull() {
        val c = carpeta()
        assertNull(c.leerEstado())
        c.dir.mkdirs()
        File(c.dir, "estado.json").writeText("{ roto")
        assertNull(c.leerEstado())
    }

    @Test fun recuperarListaYBorrar() {
        val raizFiles = Files.createTempDirectory("files").toFile()
        val c = CarpetaSalida(File(CarpetaSalida.raiz(raizFiles), "u1"))
        c.guardarEstado(EstadoSalida("u1", 0, "UTC"))
        c.agregarPunto(PuntoGps(0, 1.0, 2.0, 3.0, null))
        val todas = CarpetaSalida.todas(raizFiles)
        assertEquals(1, todas.size)
        assertEquals("u1", todas[0].leerEstado()!!.id)
        assertEquals(1, todas[0].leerPuntos().size)
        c.borrar()
        assertFalse(c.dir.exists())
        assertTrue(CarpetaSalida.todas(raizFiles).isEmpty())
    }

    @Test fun contratoTieneLaFormaExacta() {
        val e = EstadoSalida("11111111-2222-3333-4444-555555555555", 1_766_041_262_000, "America/Mexico_City")
            .pausar(1_766_041_322_000).seguir(1_766_041_352_000).terminar(1_766_041_562_000)
        val pts = listOf(
            PuntoGps(0, 19.4, -99.1, 4.0, 2240.5),
            PuntoGps(1000, 19.40001, -99.10001, 3.5, null),
        )
        val j = ContratoSalida.json(e, pts, 5123.4)
        assertEquals(setOf("id", "inicio", "fin", "zona", "pausas", "puntos", "celular", "rules_version"), j.keys().asSequence().toSet())
        assertEquals("11111111-2222-3333-4444-555555555555", j.getString("id"))
        assertEquals("2025-12-18T07:01:02Z", j.getString("inicio"))
        assertEquals("2025-12-18T07:06:02Z", j.getString("fin"))
        assertEquals("America/Mexico_City", j.getString("zona"))
        val pa = j.getJSONArray("pausas")
        assertEquals(1, pa.length())
        assertEquals("2025-12-18T07:02:02Z", pa.getJSONArray(0).getString(0))
        assertEquals("2025-12-18T07:02:32Z", pa.getJSONArray(0).getString(1))
        val pu = j.getJSONArray("puntos")
        assertEquals(2, pu.length())
        assertEquals(5, pu.getJSONArray(0).length())
        assertEquals(1000L, pu.getJSONArray(1).getLong(0))
        assertEquals(2240.5, pu.getJSONArray(0).getDouble(4), 0.0)
        assertTrue(pu.getJSONArray(1).isNull(4))
        val ce: JSONObject = j.getJSONObject("celular")
        assertEquals(5123L, ce.getLong("distancia_m"))
        assertEquals(270L, ce.getLong("duracion_s")) // 300 s - 30 s de pausa
    }

    @Test fun hayPendienteSoloSiNoEstaCerradaYGuardada() {
        val files = Files.createTempDirectory("files").toFile()
        assertFalse(CarpetaSalida.hayPendiente(files))
        val c = CarpetaSalida(File(CarpetaSalida.raiz(files), "x"))
        val e = EstadoSalida("x", 1_000, "UTC")
        c.guardarEstado(e)
        assertTrue(CarpetaSalida.hayPendiente(files)) // en curso
        c.guardarEstado(e.terminar(2_000))
        assertTrue(CarpetaSalida.hayPendiente(files)) // terminada sin guardar
        c.guardarEstado(e.terminar(2_000).copy(guardada = true))
        assertFalse(CarpetaSalida.hayPendiente(files))
    }
}
