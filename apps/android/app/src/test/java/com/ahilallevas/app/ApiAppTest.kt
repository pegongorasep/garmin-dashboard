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
        assertEquals(Resultado.Ok(Entrada.Con(Sesion("abc", true))), r)
        assertEquals("https://ahilallevas.com/api/app/entrar", f.url)
        assertEquals("POST", f.metodo)
        assertTrue(f.cuerpo!!.contains("\"codigo\":\"123456\""))
    }

    @Test fun nuevoOkSeAnunciaEnLasLlamadasDeEntrada() {
        val (a, f) = api(200, """{"ok":true}""")
        a.pedirCodigo("a@b.com", "es")
        assertTrue(f.cuerpo!!.contains("\"nuevo_ok\":true"))
        val (b, g) = api(200, """{"sesion":"s","nuevo":false}""")
        b.entrar("a@b.com", "123456")
        assertTrue(g.cuerpo!!.contains("\"nuevo_ok\":true"))
        b.google("t", "n")
        assertTrue(g.cuerpo!!.contains("\"nuevo_ok\":true"))
    }

    @Test fun estadoNuevoDaLaPaginaDeLaPregunta() {
        val (a, _) = api(200, """{"estado":"nuevo","url":"/cuenta/nueva/abc","cookie":{"name":"registro_nuevo","value":"abc","path":"/","max_age":1800,"secure":true}}""")
        assertEquals(Resultado.Ok(Entrada.Nueva("/cuenta/nueva/abc", CookieRegistro("registro_nuevo", "abc", 1800, true))), a.entrar("a@b.com", "1"))
        // no cookie, or a cookie that is not the registration one: error (the page would be refused anyway)
        assertEquals(Resultado.Servidor, api(200, """{"estado":"nuevo","url":"/cuenta/nueva/abc"}""").first.entrar("a@b.com", "1"))
        assertEquals(Resultado.Servidor, api(200, """{"estado":"nuevo","url":"/cuenta/nueva/abc","cookie":{"name":"sesion","value":"x"}}""").first.entrar("a@b.com", "1"))
        // only a path of /cuenta/nueva/ is accepted: anything else is an error, never a URL to open
        assertEquals(Resultado.Servidor, api(200, """{"estado":"nuevo","url":"https://malo.example/x"}""").first.google("t", "n"))
        assertEquals(Resultado.Servidor, api(200, """{"estado":"nuevo"}""").first.entrar("a@b.com", "1"))
    }

    @Test fun ligaCambiaLaLigaPorLaSesion() {
        val (a, f) = api(200, """{"sesion":"s2","nuevo":true}""")
        assertEquals(Resultado.Ok(Sesion("s2", true)), a.liga("L1"))
        assertEquals("https://ahilallevas.com/api/app/liga", f.url)
        assertTrue(f.cuerpo!!.contains("\"liga\":\"L1\""))
        assertEquals(Resultado.Invalido, api(400, """{"error":"no"}""").first.liga("L1"))
    }

    @Test fun nuevoFaltanteEsFalso() {
        val (a, _) = api(200, """{"sesion":"abc"}""")
        assertEquals(Resultado.Ok(Entrada.Con(Sesion("abc", false))), a.entrar("a@b.com", "1"))
    }

    @Test fun codigoMaloEs400() {
        assertEquals(Resultado.Invalido, api(400, """{"error":"no"}""").first.entrar("a@b.com", "1"))
    }

    @Test fun limite429() {
        assertEquals(Resultado.Limite, api(429, "{}").first.google("t", "n"))
    }

    @Test fun sinRespuestaATiempoEsTiempo() {
        val api = ApiApp("https://x", Transporte { _, _, _ -> throw java.net.SocketTimeoutException("slow") })
        assertEquals(Resultado.Tiempo, api.nonce())
    }

    @Test fun sinRedOServidorCaido() {
        assertEquals(Resultado.Red, ApiApp("https://x", Falso(null)).nonce())
        assertEquals(Resultado.Servidor, api(503, "").first.nonce())
    }

    @Test fun respuestaSinSesionOJsonRotoEsError() {
        assertEquals(Resultado.Servidor, api(200, "{}").first.entrar("a@b.com", "1"))
        assertEquals(Resultado.Servidor, api(200, "no json").first.entrar("a@b.com", "1"))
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

    @Test fun codigoSoloEsExitoConOkVerdadero() {
        for (cuerpo in listOf("""{"ok":false}""", "{}", "", "<html>captive</html>")) {
            assertEquals(cuerpo, Resultado.Servidor, api(200, cuerpo).first.pedirCodigo("a@b.com", "es"))
        }
        assertEquals(Resultado.Servidor, api(503, """{"ok":true}""").first.pedirCodigo("a@b.com", "es"))
        assertEquals(Resultado.Servidor, api(302, "").first.pedirCodigo("a@b.com", "es"))
        assertEquals(Resultado.Limite, api(429, "{}").first.pedirCodigo("a@b.com", "es"))
    }
}

class ApiAppSalidaTest {
    private class Falso(val resp: RespuestaHttp) : Transporte {
        var metodo = ""; var url = ""; var cuerpo: String? = null
        override fun enviar(metodo: String, url: String, cuerpo: String?): RespuestaHttp {
            this.metodo = metodo; this.url = url; this.cuerpo = cuerpo
            return resp
        }
    }

    @Test fun guardarSalidaLeeLosNumeros() {
        val f = Falso(RespuestaHttp(200, """{"distancia_m":5100.5,"duracion_s":3840,"movimiento_s":3700,"ritmo_s_km":725.5,"tipo":"correr","actividad_id":42}"""))
        val r = ApiApp("https://x.com", f).guardarSalida(org.json.JSONObject().put("id", "u"))
        val s = (r as Resultado.Ok).valor
        assertEquals("POST", f.metodo)
        assertEquals("https://x.com/api/app/salida", f.url)
        assertEquals("correr", s.tipo)
        assertEquals(42L, s.actividadId)
        assertEquals(725.5, s.ritmoSKm!!, 0.0)
    }

    @Test fun ritmoNuloEsNulo() {
        val f = Falso(RespuestaHttp(200, """{"distancia_m":10,"duracion_s":60,"movimiento_s":0,"ritmo_s_km":null,"tipo":"caminar","actividad_id":1}"""))
        val s = (ApiApp("https://x.com", f).guardarSalida(org.json.JSONObject()) as Resultado.Ok).valor
        assertEquals(null, s.ritmoSKm)
    }

    @Test fun cambiarYDescartar() {
        val f = Falso(RespuestaHttp(200, "{}"))
        val api = ApiApp("https://x.com", f)
        assertTrue(api.cambiarTipo("abc", "caminar") is Resultado.Ok)
        assertEquals("PATCH", f.metodo)
        assertEquals("https://x.com/api/app/salida/abc", f.url)
        assertEquals("""{"tipo":"caminar"}""", f.cuerpo)
        assertTrue(api.descartarSalida("abc") is Resultado.Ok)
        assertEquals("DELETE", f.metodo)
        assertEquals(null, f.cuerpo)
    }
}
