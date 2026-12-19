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
}
