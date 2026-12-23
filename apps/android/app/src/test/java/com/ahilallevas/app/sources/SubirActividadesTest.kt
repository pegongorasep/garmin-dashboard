package com.ahilallevas.app.sources

import com.ahilallevas.app.ApiApp
import com.ahilallevas.app.RespuestaHttp
import com.ahilallevas.app.SubidaActividades
import com.ahilallevas.app.Transporte
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.IOException

class SubirActividadesTest {
    private fun api(r: RespuestaHttp?) = ApiApp("https://x.test/", Transporte { _, _, _ -> r ?: throw IOException("down") })
    private val body = JSONObject().put("fuente", "hc")

    @Test fun okReadsTheNotices() {
        val r = api(RespuestaHttp(200, """{"nuevas":2,"avisar":[{"tipo":"correr","km":5.2},{"tipo":"caminar","km":1.0},{"tipo":"yoga","km":9}]}""")).subirActividades(body)
        assertEquals(SubidaActividades.Ok(listOf("correr" to 5.2, "caminar" to 1.0)), r)
    }

    @Test fun okWithoutNoticesIsEmpty() {
        assertEquals(SubidaActividades.Ok(emptyList()), api(RespuestaHttp(200, """{"nuevas":0}""")).subirActividades(body))
    }

    @Test fun retryableAndRefusedAreTold() {
        assertEquals(SubidaActividades.Reintentar("red"), api(null).subirActividades(body))
        assertEquals(SubidaActividades.Reintentar("sesion"), api(RespuestaHttp(401, "")).subirActividades(body))
        assertEquals(SubidaActividades.Reintentar("limite"), api(RespuestaHttp(429, "")).subirActividades(body))
        assertEquals(SubidaActividades.Reintentar("http_503"), api(RespuestaHttp(503, "")).subirActividades(body))
        assertEquals(SubidaActividades.Rechazada("http_422_tipo"), api(RespuestaHttp(422, """{"error":"tipo"}""")).subirActividades(body))
    }

    @Test fun sleepGoesToItsOwnPathWithTheSameKey() {
        val spy = Spy(RespuestaHttp(200, """{"noches":3}"""))
        assertEquals(SubidaActividades.Ok(emptyList()), ApiApp("https://x.test/", spy).subirSueno(body, "k"))
        assertEquals("https://x.test/api/app/sueno", spy.url)
        assertEquals(mapOf(ApiApp.HEADER_CONEXION to "k"), spy.headers)
    }

    @Test fun otherAccountIsTold() {
        assertEquals(SubidaActividades.OtraCuenta, api(RespuestaHttp(409, """{"error":"otra_cuenta"}""")).subirActividades(body, "k"))
        assertEquals(SubidaActividades.Rechazada("http_409_otro"), api(RespuestaHttp(409, """{"error":"otro"}""")).subirActividades(body, "k"))
    }

    private class Spy(val r: RespuestaHttp) : Transporte {
        var headers: Map<String, String>? = null
        var url: String? = null
        override fun enviar(metodo: String, url: String, cuerpo: String?) = r
        override fun enviar(metodo: String, url: String, cuerpo: String?, cabeceras: Map<String, String>): RespuestaHttp {
            headers = cabeceras; this.url = url; return r
        }
    }

    @Test fun uploadCarriesTheConnectionKeyHeader() {
        val t = Spy(RespuestaHttp(200, "{}"))
        ApiApp("https://x.test", t).subirActividades(body, "KEY1")
        assertEquals(mapOf("X-Ahi-Conexion" to "KEY1"), t.headers)
        val t2 = Spy(RespuestaHttp(200, "{}"))
        ApiApp("https://x.test", t2).subirActividades(body)
        assertEquals(emptyMap<String, String>(), t2.headers)
    }

    @Test fun createAndRevokeTheKey() {
        val t = Spy(RespuestaHttp(200, """{"conexion":"abc"}"""))
        assertEquals(com.ahilallevas.app.Resultado.Ok("abc"), ApiApp("https://x.test", t).crearConexion())
        assertEquals("https://x.test/api/app/conexion", t.url)
        ApiApp("https://x.test", t).revocarConexion("abc")
        assertEquals("https://x.test/api/app/conexion/revocar", t.url)
        assertEquals(mapOf("X-Ahi-Conexion" to "abc"), t.headers)
    }
}

class ReleerRespuestaTest {
    @Test fun readsTheRescanRequest() {
        assertEquals(3 to 30, ApiApp.releerDe(org.json.JSONObject("""{"releer":{"id":3,"dias":30}}""")))
    }

    @Test fun missingOrMalformedIsNull() {
        assertEquals(null, ApiApp.releerDe(org.json.JSONObject("{}")))
        assertEquals(null, ApiApp.releerDe(org.json.JSONObject("""{"releer":{"id":3}}""")))
        assertEquals(null, ApiApp.releerDe(org.json.JSONObject("""{"releer":"x"}""")))
    }
}
