package com.ahilallevas.app

import java.time.Instant
import java.time.temporal.ChronoUnit
import org.json.JSONArray
import org.json.JSONObject

/** Arma el JSON de `POST /api/app/salida` (docs/REQUISITOS_NATIVA.md, sección 8). */
object ContratoSalida {
    fun iso(ms: Long): String = Instant.ofEpochMilli(ms).truncatedTo(ChronoUnit.SECONDS).toString()

    fun json(estado: EstadoSalida, puntos: List<PuntoGps>, distanciaM: Double): JSONObject {
        val fin = estado.terminadaMs ?: error("la salida no ha terminado")
        val pausas = JSONArray()
        estado.pausas.forEach { pausas.put(JSONArray().put(iso(it.iniMs)).put(iso(it.finMs ?: fin))) }
        val pts = JSONArray()
        puntos.forEach {
            pts.put(JSONArray().put(it.tMs).put(it.lat).put(it.lon).put(it.precision).put(it.alt ?: JSONObject.NULL))
        }
        return JSONObject()
            .put("id", estado.id)
            .put("inicio", iso(estado.inicioMs))
            .put("fin", iso(fin))
            .put("zona", estado.zona)
            .put("rules_version", estado.rules.version)
            .put("pausas", pausas)
            .put("puntos", pts)
            .put(
                "celular",
                JSONObject()
                    .put("distancia_m", Math.round(distanciaM))
                    .put("duracion_s", estado.tiempoActivoMs(fin) / 1000),
            )
    }
}
