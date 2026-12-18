package com.ahilallevas.app

import android.content.Context
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject

/** A zone the person can pick for the monito (from the package's `monito_datos.js`). */
data class ZonaMonito(val id: String, val nombre: String)

/** What the page needs: zones and the initial one. */
data class DatosMonito(val zonas: List<ZonaMonito>, val zonaInicial: String?)

/** Pure rules of the local monito (no Android; JVM-testable). */
object ReglasMonito {
    const val ARCHIVO_HTML = "monito_salida.html"
    const val ARCHIVO_DATOS = "monito_datos.js"
    const val ARCHIVO_HASH = ".hash"
    private const val PREFIJO_DATOS = "window.AHI_MONITO_DATA = "

    /** Download only when the server hash differs from the stored one (or there is none). */
    fun debeBajar(remoto: String, local: String?): Boolean = remoto.isNotEmpty() && remoto != local

    /** A package file name must be a plain file name: never a path (no traversal out of the package folder). */
    fun nombreValido(n: String): Boolean =
        n.isNotEmpty() && n != "." && n != ".." && n != ARCHIVO_HASH && n.none { it == '/' || it == '\\' || it == '\u0000' }

    /** `pose` for `AhiMonito.poner` from the outing's gait. */
    fun pose(m: Marcha): String = when (m) {
        Marcha.QUIETO -> "quieto"
        Marcha.CAMINA -> "camina"
        Marcha.CORRE -> "corre"
    }

    /** `lado` for `AhiMonito.poner` from the side the runner faces (+1 east/right, -1 west/left). */
    fun lado(mira: Int): String = if (mira < 0) "izq" else "der"

    /** The zone to show: the saved one if the package still has it, else the package's initial zone, else null (page default). */
    fun zonaElegida(guardada: String?, d: DatosMonito): String? =
        guardada?.takeIf { g -> d.zonas.any { it.id == g } } ?: d.zonaInicial

    /** The picker is offered only with two or more zones. */
    fun hayQueElegir(d: DatosMonito): Boolean = d.zonas.size >= 2

    /** Reads `window.AHI_MONITO_DATA = {...};` (what the server writes in `monito_datos.js`). */
    fun leerDatos(js: String): DatosMonito? = try {
        val t = js.trim()
        if (!t.startsWith(PREFIJO_DATOS)) null else {
            val j = JSONObject(t.removePrefix(PREFIJO_DATOS).trimEnd().removeSuffix(";"))
            val z = j.optJSONArray("zonas")
            val zonas = (0 until (z?.length() ?: 0)).mapNotNull { i ->
                z!!.optJSONObject(i)?.let { o -> o.optString("id").takeIf { it.isNotEmpty() }?.let { ZonaMonito(it, o.optString("nombre", it)) } }
            }
            DatosMonito(zonas, if (j.isNull("zona_inicial")) null else j.optString("zona_inicial").takeIf { it.isNotEmpty() })
        }
    } catch (e: org.json.JSONException) {
        null
    }
}

/** The package folder on disk: `<files>/monito/` with every file plus a `.hash` file. Swapped whole, never half-written. */
class CarpetaMonito(private val filesDir: File) {
    val dir: File get() = File(filesDir, "monito")
    private val temporal get() = File(filesDir, "monito.nuevo")
    private val viejo get() = File(filesDir, "monito.viejo")

    fun hash(): String? = try { File(dir, ReglasMonito.ARCHIVO_HASH).readText().trim().takeIf { it.isNotEmpty() } } catch (e: java.io.IOException) { null }

    /** Usable package: the page and its data are there and a hash was stored. */
    fun listo(): Boolean = hash() != null && File(dir, ReglasMonito.ARCHIVO_HTML).isFile && File(dir, ReglasMonito.ARCHIVO_DATOS).isFile

    fun datos(): DatosMonito? = try { ReglasMonito.leerDatos(File(dir, ReglasMonito.ARCHIVO_DATOS).readText()) } catch (e: java.io.IOException) { null }

    /** Writes the package to a temp folder and renames it over `monito/`. On any failure the old folder stays. Returns success. */
    fun instalar(p: PaqueteMonito): Boolean {
        if (p.archivos.isEmpty() || !p.archivos.keys.all(ReglasMonito::nombreValido) || ReglasMonito.ARCHIVO_HTML !in p.archivos) return false
        return try {
            temporal.deleteRecursively()
            viejo.deleteRecursively()
            if (!temporal.mkdirs()) return false
            for ((n, texto) in p.archivos) File(temporal, n).writeText(texto, Charsets.UTF_8)
            File(temporal, ReglasMonito.ARCHIVO_HASH).writeText(p.hash)
            val habia = dir.exists()
            if (habia && !dir.renameTo(viejo)) { temporal.deleteRecursively(); return false }
            if (!temporal.renameTo(dir)) {
                if (habia) viejo.renameTo(dir)   // put the old one back
                temporal.deleteRecursively()
                return false
            }
            viejo.deleteRecursively()
            true
        } catch (e: java.io.IOException) {
            temporal.deleteRecursively()
            if (!dir.exists() && viejo.exists()) viejo.renameTo(dir)
            false
        }
    }
}

/** Keeps the local package fresh and tells running screens when a new one lands. Silent on every error; never blocks anything. */
object MonitoPaquete {
    private val alcance = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val corriendo = AtomicBoolean(false)
    private val _version = MutableStateFlow(0)

    /** Goes up each time a new package is installed: an outing screen reloads its overlay. */
    val version: StateFlow<Int> = _version

    fun carpeta(c: Context) = CarpetaMonito(c.applicationContext.filesDir)

    /** Fire and forget: asks the hash and downloads if it changed. Does nothing without a saved session. */
    fun sincronizar(c: Context) {
        val app = c.applicationContext
        if (!corriendo.compareAndSet(false, true)) return
        alcance.launch {
            try {
                val sesion = AlmacenSesion(app).leer() ?: return@launch
                val api = ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), sesion))
                val carpeta = CarpetaMonito(app.filesDir)
                val remoto = (api.monitoHash() as? Resultado.Ok)?.valor ?: return@launch
                if (!ReglasMonito.debeBajar(remoto, carpeta.hash())) return@launch
                val paquete = (api.monitoPaquete() as? Resultado.Ok)?.valor ?: return@launch
                if (carpeta.instalar(paquete)) _version.value += 1
            } catch (e: Exception) {
                // silent: the native monito is the fallback
            } finally {
                corriendo.set(false)
            }
        }
    }
}
