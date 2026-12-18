package com.ahilallevas.app

import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ApiAppTest {
    private class Falso(val resp: RespuestaHttp?) : Transporte {
        var metodo = ""; var url = ""; var cuerpo: String? = null
        override fun enviar(metodo: String, url: String, cuerpo: String?): RespuestaHttp {
            this.metodo = metodo; this.url = url; this.cuerpo = cuerpo
            return resp ?: throw IOException("sin red")
        }
    }

    private fun api(codigo: Int, cuerpo: String, f: Falso = Falso(RespuestaHttp(codigo, cuerpo))) =
        ApiApp("https://ahilallevas.com/", f) to f

    @Test fun entrarOkLeeSesionYNuevo() {
        val (a, f) = api(200, """{"sesion":"abc","nuevo":true}""")
        val r = a.entrar("a@b.com", "123456")
        assertEquals(Resultado.Ok(Sesion("abc", true)), r)
        assertEquals("https://ahilallevas.com/api/app/entrar", f.url)
        assertEquals("POST", f.metodo)
        assertTrue(f.cuerpo!!.contains("\"codigo\":\"123456\""))
    }

    @Test fun nuevoFaltanteEsFalso() {
        val (a, _) = api(200, """{"sesion":"abc"}""")
        assertEquals(Resultado.Ok(Sesion("abc", false)), a.entrar("a@b.com", "1"))
    }

    @Test fun codigoMaloEs400() {
        assertEquals(Resultado.Invalido, api(400, """{"error":"no"}""").first.entrar("a@b.com", "1"))
    }

    @Test fun limite429() {
        assertEquals(Resultado.Limite, api(429, "{}").first.google("t", "n"))
    }

    @Test fun sinRedOServidorCaido() {
        assertEquals(Resultado.Red, ApiApp("https://x", Falso(null)).nonce())
        assertEquals(Resultado.Red, api(503, "").first.nonce())
    }

    @Test fun respuestaSinSesionOJsonRotoEsError() {
        assertEquals(Resultado.Red, api(200, "{}").first.entrar("a@b.com", "1"))
        assertEquals(Resultado.Red, api(200, "no json").first.entrar("a@b.com", "1"))
    }

    @Test fun nonceYGoogle() {
        assertEquals(Resultado.Ok("n1"), api(200, """{"nonce":"n1"}""").first.nonce())
        val (a, f) = api(200, """{"sesion":"s","nuevo":false}""")
        a.google("tok", "n1")
        assertTrue(f.cuerpo!!.contains("\"id_token\":\"tok\"") && f.cuerpo!!.contains("\"nonce\":\"n1\""))
    }

    @Test fun codigoPideCorreoEIdioma() {
        val (a, f) = api(200, """{"ok":true}""")
        assertEquals(Resultado.Ok(Unit), a.pedirCodigo("a@b.com", "es"))
        assertTrue(f.cuerpo!!.contains("\"idioma\":\"es\""))
    }
}
