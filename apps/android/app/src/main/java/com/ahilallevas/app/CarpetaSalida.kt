package com.ahilallevas.app

import com.ahilallevas.app.outing.OutingRules
import java.io.File
import org.json.JSONArray
import org.json.JSONObject

data class Pausa(val iniMs: Long, val finMs: Long?)

/** Estado de una salida (`estado.json`). Los tiempos son epoch en ms. */
data class EstadoSalida(
    val id: String,
    val inicioMs: Long,
    val zona: String,
    val pausas: List<Pausa> = emptyList(),
    val terminadaMs: Long? = null,
    /** La persona tocó Guardar: ya se puede (y debe) subir. */
    val guardada: Boolean = false,
    /** The GPS numbers this outing started with: they do not change halfway, and a recovered outing keeps them. */
    val rules: OutingRules = OutingRules(),
) {
    val pausado: Boolean get() = terminadaMs == null && pausas.lastOrNull()?.let { it.finMs == null } == true
    val terminada: Boolean get() = terminadaMs != null

    fun pausar(ahora: Long): EstadoSalida =
        if (pausado || terminada) this else copy(pausas = pausas + Pausa(ahora, null))

    fun seguir(ahora: Long): EstadoSalida =
        if (!pausado) this else copy(pausas = pausas.dropLast(1) + pausas.last().copy(finMs = max(ahora, pausas.last().iniMs)))

    fun terminar(ahora: Long): EstadoSalida {
        if (terminada) return this
        val fin = max(ahora, inicioMs)
        val cerradas = pausas.map { if (it.finMs == null) it.copy(finMs = max(fin, it.iniMs)) else it }
        return copy(pausas = cerradas, terminadaMs = fin)
    }

    /** Proceso muerto: el tiempo entre el último punto y ahora cuenta como pausa. */
    fun recuperar(ultimoMs: Long, ahora: Long): EstadoSalida {
        if (pausado || terminada || ahora <= ultimoMs) return this
        return copy(pausas = pausas + Pausa(ultimoMs, ahora))
    }

    /** Tiempo sin pausas, hasta `ahora` (o hasta el final si ya terminó). */
    fun tiempoActivoMs(ahora: Long): Long {
        val fin = terminadaMs ?: ahora
        var total = fin - inicioMs
        for (p in pausas) {
            val ini = max(p.iniMs, inicioMs)
            val f = min(p.finMs ?: fin, fin)
            if (f > ini) total -= f - ini
        }
        return max(total, 0L)
    }

    fun aJson(): JSONObject = JSONObject()
        .put("id", id)
        .put("inicio_ms", inicioMs)
        .put("zona", zona)
        .put("pausas", JSONArray().also { a ->
            pausas.forEach { a.put(JSONArray().put(it.iniMs).put(it.finMs ?: JSONObject.NULL)) }
        })
        .put("terminada_ms", terminadaMs ?: JSONObject.NULL)
        .put("guardada", guardada)
        .put("rules", GpsRulesJson.toJson(rules))

    companion object {
        fun deJson(j: JSONObject): EstadoSalida? {
            val id = j.optString("id")
            if (id.isEmpty() || !j.has("inicio_ms")) return null
            val pausas = j.optJSONArray("pausas")?.let { a ->
                (0 until a.length()).mapNotNull { i ->
                    val p = a.optJSONArray(i) ?: return@mapNotNull null
                    Pausa(p.getLong(0), if (p.isNull(1)) null else p.getLong(1))
                }
            } ?: emptyList()
            return EstadoSalida(
                id = id,
                inicioMs = j.getLong("inicio_ms"),
                zona = j.optString("zona", "UTC").ifEmpty { "UTC" },
                pausas = pausas,
                terminadaMs = if (j.isNull("terminada_ms")) null else j.optLong("terminada_ms"),
                guardada = j.optBoolean("guardada", false),
                rules = j.optJSONObject("rules")?.let { GpsRulesJson.parse(it) } ?: OutingRules(),
            )
        }
    }
}

private fun max(a: Long, b: Long) = if (a > b) a else b
private fun min(a: Long, b: Long) = if (a < b) a else b

/** Carpeta `salidas/<uuid>/` con `estado.json` y `puntos.csv` (una línea por punto, solo se agrega). */
class CarpetaSalida(val dir: File) {
    private val archivoPuntos get() = File(dir, "puntos.csv")
    private val archivoEstado get() = File(dir, "estado.json")

    fun guardarEstado(e: EstadoSalida) {
        dir.mkdirs()
        val tmp = File(dir, "estado.json.tmp")
        tmp.writeText(e.aJson().toString())
        if (!tmp.renameTo(archivoEstado)) {
            archivoEstado.writeText(e.aJson().toString())
            tmp.delete()
        }
    }

    fun leerEstado(): EstadoSalida? = try {
        EstadoSalida.deJson(JSONObject(archivoEstado.readText()))
    } catch (e: Exception) {
        null
    }

    fun agregarPunto(p: PuntoGps) {
        dir.mkdirs()
        archivoPuntos.appendText(linea(p) + "\n")
    }

    /** Lee los puntos; una línea rota (corte a medio escribir) se ignora. */
    fun leerPuntos(): List<PuntoGps> {
        if (!archivoPuntos.exists()) return emptyList()
        return archivoPuntos.readLines().mapNotNull { analizar(it) }
    }

    fun borrar() {
        dir.deleteRecursively()
    }

    companion object {
        fun raiz(filesDir: File) = File(filesDir, "salidas")

        fun todas(filesDir: File): List<CarpetaSalida> =
            raiz(filesDir).listFiles { f -> f.isDirectory }?.map { CarpetaSalida(it) }.orEmpty()

        /** Hay una salida sin cerrar en disco (en curso, o terminada sin guardar ni descartar). */
        fun hayPendiente(filesDir: File): Boolean =
            todas(filesDir).any { c -> c.leerEstado()?.let { !(it.terminada && it.guardada) } == true }

        /** The first outing on disk that was never finished (running or recoverable), with its folder. */
        fun enCursoPendiente(filesDir: File): Pair<CarpetaSalida, EstadoSalida>? =
            todas(filesDir).firstNotNullOfOrNull { c -> c.leerEstado()?.takeIf { !it.terminada }?.let { c to it } }

        fun linea(p: PuntoGps): String =
            "${p.tMs},${p.lat},${p.lon},${p.precision},${p.alt?.toString() ?: ""}"

        fun analizar(linea: String): PuntoGps? {
            val c = linea.split(",")
            if (c.size != 5) return null
            return try {
                PuntoGps(
                    c[0].toLong(), c[1].toDouble(), c[2].toDouble(), c[3].toDouble(),
                    c[4].takeIf { it.isNotEmpty() }?.toDouble(),
                )
            } catch (e: NumberFormatException) {
                null
            }
        }
    }
}
