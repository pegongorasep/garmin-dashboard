package com.ahilallevas.app

import android.content.Context
import android.content.res.Configuration
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb

/**
 * The app theme follows the web's ("light" | "dark", `AhiApp.tema`, docs/CONTRATO_APP.md §2). With nothing saved it follows the system day/night mode.
 * Stored in preferences; [claro] is Compose state, so every native screen recomposes when the web changes theme.
 */
object TemaApp {
    private const val PREFS = "tema"
    private const val LLAVE = "modo"

    /** Pure: the theme to apply, or null when it is invalid or already the current one (no-op). */
    fun decidir(tema: String?, actualClaro: Boolean): String? {
        val t = tema?.trim()?.lowercase()
        if (t != "light" && t != "dark") return null
        return if ((t == "light") == actualClaro) null else t
    }

    /** Pure: the saved value wins; with nothing saved (or garbage) the system night mode decides. */
    fun inicialClaro(guardado: String?, sistemaClaro: Boolean): Boolean = when (guardado) {
        "light" -> true
        "dark" -> false
        else -> sistemaClaro
    }

    var claro by mutableStateOf(false)
        private set

    /** Loads the saved theme (none saved: the system mode). Call on the main thread before `setContent`. */
    fun cargar(c: Context) {
        val guardado = c.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(LLAVE, null)
        val noche = c.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
        claro = inicialClaro(guardado, !noche)
    }

    /** Applies and saves [tema] if it differs from the current one. Call on the main thread. */
    fun aplicar(c: Context, tema: String?) {
        val nuevo = decidir(tema, claro) ?: return
        c.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(LLAVE, nuevo).apply()
        claro = nuevo == "light"
    }

    /** System bars (edge-to-edge) in the current theme: page color behind, icons that contrast with it. */
    fun barras(a: ComponentActivity) {
        val fondo = Paleta.fondo.toArgbInt()
        val estilo = if (claro) SystemBarStyle.light(fondo, fondo) else SystemBarStyle.dark(fondo)
        a.enableEdgeToEdge(statusBarStyle = estilo, navigationBarStyle = estilo)
    }
}

/** Re-applies the system bars whenever the theme changes. Put it once in each activity's content. */
@Composable
fun BarrasDelTema(a: ComponentActivity) {
    val claro = TemaApp.claro
    LaunchedEffect(claro) { TemaApp.barras(a) }
}

private fun Color.toArgbInt(): Int = toArgb()

/** The one palette of every native screen. Values are diseno/tokens.json (oscuro / claro); read inside composition to follow the theme. */
object Paleta {
    private val claro get() = TemaApp.claro
    val fondo get() = if (claro) Color(0xFFF5F0E6) else Color(0xFF111A24)          // page
    val superficie get() = if (claro) Color(0xFFFFFDF9) else Color(0xFF1A2532)     // surface
    val tinta get() = if (claro) Color(0xFF23262B) else Color(0xFFE9EEF4)          // ink
    val tinta2 get() = if (claro) Color(0xFF54504A) else Color(0xFFC0CBD8)         // ink-2
    val acento get() = if (claro) Color(0xFF177E75) else Color(0xFF52CFC2)         // accent
    val sobreAcento get() = if (claro) Color(0xFFFFFFFF) else Color(0xFF111A24)    // on-accent
    val error get() = if (claro) Color(0xFFB42318) else Color(0xFFFF8A80)          // bad-texto
    /** Outline under the trail: contrasts with the map (dark map: near-black; light map: white). */
    val bordeTrazo get() = if (claro) Color(0xFFFFFFFF) else Color(0xFF0B1219)
    /** Map style resource for the outing background. */
    val estiloMapa get() = if (claro) R.raw.map_style_light else R.raw.map_style_dark
}
