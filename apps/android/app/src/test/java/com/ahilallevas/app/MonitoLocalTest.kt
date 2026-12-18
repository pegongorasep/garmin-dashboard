package com.ahilallevas.app

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MonitoLocalTest {
    private val datosJs = """window.AHI_MONITO_DATA = {"foto": null, "reloj": false, "zonas": [{"id": "mx", "nombre": "México", "viste": []}, {"id": "es", "nombre": "España", "viste": ["a"]}], "zona_inicial": "es"};"""

    private fun paquete(hash: String, extra: Map<String, String> = emptyMap()) = PaqueteMonito(
        hash, mapOf("monito_salida.html" to "<html>$hash</html>", "monito_datos.js" to datosJs) + extra,
    )

    @Test fun poseYLado() {
        assertEquals("quieto", ReglasMonito.pose(Marcha.QUIETO))
        assertEquals("camina", ReglasMonito.pose(Marcha.CAMINA))
        assertEquals("corre", ReglasMonito.pose(Marcha.CORRE))
        assertEquals("der", ReglasMonito.lado(1))
        assertEquals("izq", ReglasMonito.lado(-1))
        // Paused or without a recent pace the gait is quieto; slow pace walks, fast runs.
        assertEquals("quieto", ReglasMonito.pose(Marchas.de(true, 300.0, 1000, 2000)))
        assertEquals("camina", ReglasMonito.pose(Marchas.de(false, 700.0, 1000, 2000)))
        assertEquals("corre", ReglasMonito.pose(Marchas.de(false, 330.0, 1000, 2000)))
        // Heading: moving west faces left, east faces right.
        assertEquals("izq", ReglasMonito.lado(Lados.de(listOf(Metros(0.0, 0.0), Metros(-30.0, 0.0)), 1)))
        assertEquals("der", ReglasMonito.lado(Lados.de(listOf(Metros(0.0, 0.0), Metros(30.0, 0.0)), -1)))
    }

    @Test fun decisionDeHash() {
        assertTrue(ReglasMonito.debeBajar("abc", null))
        assertTrue(ReglasMonito.debeBajar("abc", "xyz"))
        assertFalse(ReglasMonito.debeBajar("abc", "abc"))
        assertFalse(ReglasMonito.debeBajar("", null))
    }

    @Test fun nombresPeligrososNoSePermiten() {
        assertTrue(ReglasMonito.nombreValido("corredor.js"))
        assertFalse(ReglasMonito.nombreValido("../x.js"))
        assertFalse(ReglasMonito.nombreValido("a/b.js"))
        assertFalse(ReglasMonito.nombreValido(".."))
        assertFalse(ReglasMonito.nombreValido(".hash"))
        assertFalse(ReglasMonito.nombreValido(""))
    }

    @Test fun leeZonasYElige() {
        val d = ReglasMonito.leerDatos(datosJs)!!
        assertEquals(listOf(ZonaMonito("mx", "México"), ZonaMonito("es", "España")), d.zonas)
        assertEquals("es", d.zonaInicial)
        assertTrue(ReglasMonito.hayQueElegir(d))
        assertEquals("mx", ReglasMonito.zonaElegida("mx", d))
        assertEquals("es", ReglasMonito.zonaElegida("zz", d))   // no longer in the package
        assertEquals("es", ReglasMonito.zonaElegida(null, d))
        assertFalse(ReglasMonito.hayQueElegir(DatosMonito(d.zonas.take(1), "mx")))
        assertNull(ReglasMonito.leerDatos("basura"))
        assertNull(ReglasMonito.leerDatos("window.AHI_MONITO_DATA = {roto"))
    }

    @Test fun instalaYReemplazaDeUnJalon() {
        val files = Files.createTempDirectory("files").toFile()
        val c = CarpetaMonito(files)
        assertFalse(c.listo())
        assertTrue(c.instalar(paquete("h1")))
        assertTrue(c.listo())
        assertEquals("h1", c.hash())
        assertEquals("<html>h1</html>", File(c.dir, "monito_salida.html").readText())
        assertEquals(2, c.datos()!!.zonas.size)
        assertTrue(c.instalar(paquete("h2", mapOf("corredor.js" to "x"))))
        assertEquals("h2", c.hash())
        assertEquals("x", File(c.dir, "corredor.js").readText())
        assertFalse(File(files, "monito.nuevo").exists())
        assertFalse(File(files, "monito.viejo").exists())
    }

    @Test fun fallaYSeQuedaElViejo() {
        val files = Files.createTempDirectory("files").toFile()
        val c = CarpetaMonito(files)
        assertTrue(c.instalar(paquete("h1")))
        // A traversal name and a package without the page are refused; the old folder stays untouched.
        assertFalse(c.instalar(paquete("h2", mapOf("../fuera.js" to "x"))))
        assertFalse(c.instalar(PaqueteMonito("h3", mapOf("monito_datos.js" to datosJs))))
        assertFalse(File(files, "fuera.js").exists())
        assertEquals("h1", c.hash())
        assertTrue(c.listo())
    }
}
