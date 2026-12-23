package com.ahilallevas.app

import com.ahilallevas.app.outing.OutingRules
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

/** Resultado de una llamada a la API de las apps. */
sealed class Resultado<out T> {
    data class Ok<T>(val valor: T) : Resultado<T>()
    /** 400: código malo, vencido o token no válido. */
    object Invalido : Resultado<Nothing>()
    /** 429: demasiados intentos. */
    object Limite : Resultado<Nothing>()
    /** Sin internet (no se pudo conectar). */
    object Red : Resultado<Nothing>()
    /** El servidor no contestó a tiempo. */
    object Tiempo : Resultado<Nothing>()
    /** El servidor contestó con un error (5xx) o con algo ilegible. */
    object Servidor : Resultado<Nothing>()
}

data class Sesion(val valor: String, val nuevo: Boolean)

/**
 * Answer of a sign-in call: a session, or `Nueva` = this sign-in would create an account, so the app opens [url]
 * (`/cuenta/nueva/<token>`, «¿Es tu primera vez?») in a WebView (docs/CONTRATO_APP.md, `nuevo_ok`).
 */
/** The cookie the app must set in its WebView before opening the question page: it binds the registration to this device. */
data class CookieRegistro(val nombre: String, val valor: String, val maxAge: Int, val secure: Boolean)

sealed class Entrada {
    data class Con(val sesion: Sesion) : Entrada()
    data class Nueva(val url: String, val cookie: CookieRegistro) : Entrada()
}

/** Lo que el servidor calcula de una salida guardada. `tipo` es «caminar» o «correr». */
data class SalidaServidor(
    val distanciaM: Double,
    val duracionS: Double,
    val movimientoS: Double,
    val ritmoSKm: Double?,
    val tipo: String,
    val actividadId: Long,
)

/** Result of an activity batch upload. */
sealed class SubidaActividades {
    /** [releer] = (id, days) of the server's «read the last days again» request; null when the server did not send one. */
    data class Ok(
        val avisos: List<Pair<String, Double>>,
        val releer: Pair<Int, Int>? = null,
        val config: com.ahilallevas.app.sources.SyncConfig? = null,
    ) : SubidaActividades()
    data class Reintentar(val codigo: String) : SubidaActividades()
    data class Rechazada(val codigo: String) : SubidaActividades()
    /** 409 `otra_cuenta`: the connection key is of another account or revoked. */
    object OtraCuenta : SubidaActividades()
}

data class RespuestaHttp(val codigo: Int, val cuerpo: String)

/** Transporte: método, URL completa, cuerpo JSON (o null). Se cambia en las pruebas. */
fun interface Transporte {
    fun enviar(metodo: String, url: String, cuerpo: String?): RespuestaHttp

    /** With extra request headers; transports that ignore them (tests) just delegate. */
    fun enviar(metodo: String, url: String, cuerpo: String?, cabeceras: Map<String, String>): RespuestaHttp =
        enviar(metodo, url, cuerpo)
}

/** Transporte real con `HttpURLConnection` (llamar desde `Dispatchers.IO`). */
class TransporteHttp(private val userAgent: String, private val sesion: String? = null) : Transporte {
    override fun enviar(metodo: String, url: String, cuerpo: String?): RespuestaHttp = enviar(metodo, url, cuerpo, emptyMap())

    override fun enviar(metodo: String, url: String, cuerpo: String?, cabeceras: Map<String, String>): RespuestaHttp {
        val c = URL(url).openConnection() as HttpURLConnection
        try {
            c.requestMethod = metodo
            c.connectTimeout = 15_000
            c.readTimeout = 20_000
            c.setRequestProperty("User-Agent", userAgent)
            c.setRequestProperty("Accept", "application/json")
            if (sesion != null) c.setRequestProperty("Cookie", "sesion=$sesion")
            for ((k, v) in cabeceras) c.setRequestProperty(k, v)
            if (cuerpo != null) {
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(cuerpo.toByteArray(Charsets.UTF_8)) }
            }
            val codigo = c.responseCode
            val flujo = if (codigo < 400) c.inputStream else c.errorStream
            val texto = flujo?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            return RespuestaHttp(codigo, texto)
        } finally {
            c.disconnect()
        }
    }
}

/** Cliente de la API de las apps en /api/app (docs/REQUISITOS_NATIVA.md, sección 8). Bloquea: usar en IO. */
class ApiApp(private val base: String, private val transporte: Transporte) {

    fun nonce(): Resultado<String> = llamar("GET", "/api/app/nonce", null) { j ->
        j.optString("nonce").takeIf { it.isNotEmpty() }
    }

    /** Pide el código por correo. El servidor siempre contesta 200. */
    fun pedirCodigo(correo: String, idioma: String): Resultado<Unit> =
        llamar("POST", "/api/app/codigo", JSONObject().put("correo", correo).put("idioma", idioma).put("nuevo_ok", true)) { j ->
            // Only a confirmed {"ok": true} counts as sent; any other 2xx body is not a success.
            if (j.optBoolean("ok", false)) Unit else null
        }

    fun entrar(correo: String, codigo: String): Resultado<Entrada> =
        llamar("POST", "/api/app/entrar", JSONObject().put("correo", correo).put("codigo", codigo).put("nuevo_ok", true), ::entradaDe)

    fun google(idToken: String, nonce: String): Resultado<Entrada> =
        llamar("POST", "/api/app/google", JSONObject().put("id_token", idToken).put("nonce", nonce).put("nuevo_ok", true), ::entradaDe)

    /** End of the «¿Es tu primera vez?» flow: trades the one-use `liga` of `/app/listo?c=` for the session. */
    fun liga(liga: String): Resultado<Sesion> =
        llamar("POST", "/api/app/liga", JSONObject().put("liga", liga), ::sesionDe)

    /** Guarda una salida (cookie `sesion` en el transporte). Idempotente por `id`. */
    fun guardarSalida(cuerpo: JSONObject): Resultado<SalidaServidor> =
        llamar("POST", "/api/app/salida", cuerpo, ::salidaDe)

    /** El «cambiar»: `tipo` es «caminar» o «correr». */
    fun cambiarTipo(id: String, tipo: String): Resultado<Unit> =
        llamar("PATCH", "/api/app/salida/$id", JSONObject().put("tipo", tipo)) { Unit }

    fun descartarSalida(id: String): Resultado<Unit> =
        llamar("DELETE", "/api/app/salida/$id", null) { Unit }

    /** Registra el token FCM de este celular (cookie `sesion` en el transporte). Idempotente. */
    fun registrarDispositivo(token: String): Resultado<Unit> =
        llamar("POST", "/api/app/dispositivo", cuerpoDispositivo(token, true)) { Unit }

    /** Quita el token FCM al cerrar sesión. */
    fun borrarDispositivo(token: String): Resultado<Unit> =
        llamar("DELETE", "/api/app/dispositivo", cuerpoDispositivo(token, false)) { Unit }

    /** Monito package hash (cheap, no photo bytes); cookie `sesion` in the transport. */
    fun monitoHash(): Resultado<String> =
        llamar("GET", "/api/app/monito", null) { j -> j.optString("hash").takeIf { it.isNotEmpty() } }

    /** The whole monito package (`?bajar=1`): hash and files by name. */
    fun monitoPaquete(): Resultado<PaqueteMonito> =
        llamar("GET", "/api/app/monito?bajar=1", null, ::paqueteDe)

    /** The GPS numbers (`GET /api/app/gps`, public). A value outside its range already fell back to the default. */
    fun reglasGps(): Resultado<OutingRules> =
        llamar("GET", "/api/app/gps", null) { j -> GpsRulesJson.parse(j) }

    /**
     * Standard activity batch (`POST /api/app/actividades`, web/sources/standard.py); cookie `sesion` in the transport.
     * Tells apart what a retry can fix (network, 429, 5xx, expired session) from a refused body (422, 413...).
     */
    fun subirActividades(cuerpo: JSONObject, conexion: String? = null): SubidaActividades =
        subirDeFuente("/api/app/actividades", cuerpo, conexion)

    /** Sleep intervals and HRV samples of a window (`POST /api/app/sueno`): same session, key and errors as the activities. */
    fun subirSueno(cuerpo: JSONObject, conexion: String? = null): SubidaActividades =
        subirDeFuente("/api/app/sueno", cuerpo, conexion)

    private fun subirDeFuente(ruta: String, cuerpo: JSONObject, conexion: String?): SubidaActividades {
        val r = try {
            transporte.enviar(
                "POST", base.trimEnd('/') + ruta, cuerpo.toString(),
                if (conexion == null) emptyMap() else mapOf(HEADER_CONEXION to conexion),
            )
        } catch (e: java.io.IOException) {
            return SubidaActividades.Reintentar("red")
        }
        return when {
            r.codigo in 200..299 -> try {
                val j = if (r.cuerpo.isBlank()) JSONObject() else JSONObject(r.cuerpo)
                val config = com.ahilallevas.app.sources.SyncConfig.parse(j)   // `fuentes.releer` wins over the top-level `releer`
                SubidaActividades.Ok(avisosDe(j), config.rescan?.let { it.id to it.days }, config.takeIf { it.fromServer })
            } catch (e: org.json.JSONException) {
                SubidaActividades.Reintentar("respuesta")
            }
            r.codigo == 401 || r.codigo == 403 -> SubidaActividades.Reintentar("sesion")
            r.codigo == 409 && (try { JSONObject(r.cuerpo).optString("error") } catch (e: Exception) { "" }) == "otra_cuenta" -> SubidaActividades.OtraCuenta
            r.codigo == 429 -> SubidaActividades.Reintentar("limite")
            r.codigo in 400..499 -> SubidaActividades.Rechazada("http_${r.codigo}_" + (try { JSONObject(r.cuerpo).optString("error") } catch (e: Exception) { "" }).take(20))
            else -> SubidaActividades.Reintentar("http_${r.codigo}")
        }
    }

    /** Creates the connection key of this account's Health connection (returned once; the server keeps only its hash). */
    fun crearConexion(): Resultado<String> =
        llamar("POST", "/api/app/conexion", JSONObject()) { j -> j.optString("conexion").takeIf { it.isNotEmpty() } }

    /** Revokes the key (idempotent); the session is the cookie of the transport. */
    fun revocarConexion(llave: String): Resultado<Unit> =
        llamar("POST", "/api/app/conexion/revocar", JSONObject(), mapOf(HEADER_CONEXION to llave)) { Unit }

    private fun <T : Any> llamar(
        metodo: String,
        ruta: String,
        cuerpo: JSONObject?,
        leer: (JSONObject) -> T?,
    ): Resultado<T> = llamar(metodo, ruta, cuerpo, emptyMap(), leer)

    private fun <T : Any> llamar(
        metodo: String,
        ruta: String,
        cuerpo: JSONObject?,
        cabeceras: Map<String, String>,
        leer: (JSONObject) -> T?,
    ): Resultado<T> {
        val r = try {
            transporte.enviar(metodo, base.trimEnd('/') + ruta, cuerpo?.toString(), cabeceras)
        } catch (e: java.net.SocketTimeoutException) {
            return Resultado.Tiempo
        } catch (e: java.io.IOException) {
            return Resultado.Red
        }
        return when {
            r.codigo == 429 -> Resultado.Limite
            r.codigo in 400..499 -> Resultado.Invalido
            r.codigo !in 200..299 -> Resultado.Servidor
            else -> {
                val v = try {
                    leer(if (r.cuerpo.isBlank()) JSONObject() else JSONObject(r.cuerpo))
                } catch (e: org.json.JSONException) {
                    null
                }
                if (v == null) Resultado.Servidor else Resultado.Ok(v)
            }
        }
    }

    companion object {
        const val HEADER_CONEXION = "X-Ahi-Conexion"

        fun cuerpoDispositivo(token: String, conPlataforma: Boolean): JSONObject =
            JSONObject().put("token_fcm", token).apply { if (conPlataforma) put("plataforma", "android") }

        fun salidaDe(j: JSONObject): SalidaServidor? {
            val tipo = j.optString("tipo")
            if (tipo.isEmpty() || !j.has("distancia_m")) return null
            return SalidaServidor(
                distanciaM = j.optDouble("distancia_m", 0.0),
                duracionS = j.optDouble("duracion_s", 0.0),
                movimientoS = j.optDouble("movimiento_s", 0.0),
                ritmoSKm = if (j.isNull("ritmo_s_km") || !j.has("ritmo_s_km")) null else j.optDouble("ritmo_s_km"),
                tipo = tipo,
                actividadId = j.optLong("actividad_id", 0),
            )
        }

        /** `releer` of the upload response: `{id, dias}`; null when absent or malformed (old servers). */
        fun releerDe(j: JSONObject): Pair<Int, Int>? {
            val o = j.optJSONObject("releer") ?: return null
            if (!o.has("id") || !o.has("dias")) return null
            val id = o.optInt("id", -1)
            val days = o.optInt("dias", -1)
            return if (id < 0 || days <= 0) null else id to days
        }

        /** `avisar` of the upload response: [{tipo, km}] of the new visible runs and walks. */
        fun avisosDe(j: JSONObject): List<Pair<String, Double>> {
            val a = j.optJSONArray("avisar") ?: return emptyList()
            return (0 until a.length()).mapNotNull { i ->
                val o = a.optJSONObject(i) ?: return@mapNotNull null
                val tipo = o.optString("tipo")
                if (tipo != "correr" && tipo != "caminar") null else tipo to o.optDouble("km", 0.0)
            }
        }

        fun paqueteDe(j: JSONObject): PaqueteMonito? {
            val hash = j.optString("hash")
            val a = j.optJSONObject("archivos") ?: return null
            if (hash.isEmpty() || a.length() == 0) return null
            val archivos = LinkedHashMap<String, String>()
            for (k in a.keys()) archivos[k] = a.optString(k)
            return PaqueteMonito(hash, archivos)
        }

        /** `{estado: "nuevo", url}` (only a path of `/cuenta/nueva/`) or a normal `{sesion, nuevo}`. */
        fun entradaDe(j: JSONObject): Entrada? {
            if (j.optString("estado") == "nuevo") {
                val url = j.optString("url")
                val c = j.optJSONObject("cookie") ?: return null
                val nombre = c.optString("name")
                val valor = c.optString("value")
                // only the registration cookie, with a plain token value: the server cannot make the app set anything else
                if (nombre != "registro_nuevo" || valor.isEmpty() || !valor.all { it.isLetterOrDigit() || it == '-' || it == '_' }) return null
                return if (url.startsWith("/cuenta/nueva/")) Entrada.Nueva(url, CookieRegistro(nombre, valor, c.optInt("max_age", 1800), c.optBoolean("secure", true))) else null
            }
            return sesionDe(j)?.let { Entrada.Con(it) }
        }

        fun sesionDe(j: JSONObject): Sesion? {
            val valor = j.optString("sesion")
            if (valor.isEmpty()) return null
            return Sesion(valor, j.optBoolean("nuevo", false))
        }
    }
}

/** The monito package as served: its hash and every file by name (docs/CONTRATO_APP.md, "Local monito page"). */
data class PaqueteMonito(val hash: String, val archivos: Map<String, String>)
