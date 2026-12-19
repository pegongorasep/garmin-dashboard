package com.ahilallevas.app

import com.ahilallevas.app.outing.OutingRules
import java.io.File
import java.nio.file.Files
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GpsRulesTest {
    private val served = OutingRules.fromValues(5, mapOf("max_accuracy_m" to 12.0, "gait_stale_ms" to 4_000.0))

    @Test fun jsonRoundTrip() {
        assertEquals(served, GpsRulesJson.parse(GpsRulesJson.toJson(served)))
    }

    @Test fun serverJsonWithAnOutOfRangeValueKeepsTheDefault() {
        val j = JSONObject("""{"version": 2, "rules": {"max_accuracy_m": 500, "min_step_m": 3}}""")
        val r = GpsRulesJson.parse(j)!!
        assertEquals(2, r.version)
        assertEquals(OutingRules().maxAccuracyM, r.maxAccuracyM, 0.0)
        assertEquals(3.0, r.minStepM, 0.0)
    }

    @Test fun jsonWithoutVersionOrRulesIsNotRules() {
        assertNull(GpsRulesJson.parse(JSONObject("""{"rules": {}}""")))
        assertNull(GpsRulesJson.parse(JSONObject("""{"version": 1}""")))
    }

    @Test fun apiReadsTheRules() {
        val api = ApiApp("https://x/", { _, url, _ ->
            assertEquals("https://x/api/app/gps", url)
            RespuestaHttp(200, """{"version": 3, "rules": {"min_step_m": 4}}""")
        })
        val r = (api.reglasGps() as Resultado.Ok).valor
        assertEquals(3, r.version)
        assertEquals(4.0, r.minStepM, 0.0)
    }

    @Test fun anOutingSavesItsRulesAndOldFilesGetTheDefaults() {
        val e = EstadoSalida("id", 1_000, "UTC", rules = served)
        assertEquals(served, EstadoSalida.deJson(e.aJson())!!.rules)
        val old = e.aJson().apply { remove("rules") }
        assertEquals(OutingRules(), EstadoSalida.deJson(old)!!.rules)
    }

    @Test fun anOutingFreezesItsRulesAtStart() {
        val carpeta = CarpetaSalida(File(Files.createTempDirectory("salidas").toFile(), "a"))
        val strict = OutingRules.fromValues(9, mapOf("max_accuracy_m" to 8.0))
        val frozen = SalidaActiva(carpeta, EstadoSalida("a", 0, "UTC", rules = strict), emptyList(), reloj = { 0L })
        val plain = SalidaActiva(carpeta, EstadoSalida("b", 0, "UTC"), emptyList(), reloj = { 0L })
        val fix = PuntoGps(0, 19.0, -99.0, 12.0, null)
        frozen.punto(fix); plain.punto(fix)
        assertEquals(0, frozen.trazo().size) // 12 m is worse than the frozen 8 m
        assertEquals(1, plain.trazo().size)
        // The saved state keeps them, so a recovered outing replays with the same numbers.
        assertEquals(strict, frozen.estado.rules)
        assertEquals(0, OutingAdapter.trail(listOf(fix), frozen.estado).size)
    }

    @Test fun theUploadSaysWhichRulesItUsed() {
        val e = EstadoSalida("id", 0, "UTC", terminadaMs = 60_000, rules = served)
        val j = ContratoSalida.json(e, listOf(PuntoGps(0, 19.0, -99.0, 5.0, null)), 0.0)
        assertEquals(5, j.getInt("rules_version"))
        assertNotEquals(OutingRules().version, j.getInt("rules_version"))
        assertTrue(j.has("puntos"))
    }
}
