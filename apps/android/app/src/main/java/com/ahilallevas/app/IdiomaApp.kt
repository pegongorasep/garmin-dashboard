package com.ahilallevas.app

import android.app.LocaleManager
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import java.util.Locale

/**
 * The app language follows the web account's (`AhiApp.idioma`, docs/CONTRATO_APP.md §2). Until the web says something
 * (login screen) the phone's locale rules, as before. API 33+: the system per-app language (persisted by the system);
 * API 26-32: saved in preferences and applied when a component starts (`envolver`).
 */
object IdiomaApp {
    private val VALIDOS = setOf("es", "en")
    private const val PREFS = "idioma"
    private const val LLAVE = "codigo"

    /** Pure: the code to apply, or null when it is invalid or already the current one (no-op, no recreate loops). */
    fun decidir(codigo: String?, actual: String?): String? {
        val c = codigo?.trim()?.lowercase()
        if (c == null || c !in VALIDOS) return null
        val a = actual?.trim()?.lowercase()?.substringBefore('-')?.substringBefore('_')
        return if (c == a) null else c
    }

    private fun guardado(c: Context): String? =
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(LLAVE, null)

    private fun actual(c: Context): String? =
        if (Build.VERSION.SDK_INT >= 33) {
            val l = c.getSystemService(LocaleManager::class.java).applicationLocales
            if (l.isEmpty) null else l[0].language
        } else guardado(c)

    /** Applies [codigo] app-wide if it differs from the current one. Call on the main thread. */
    fun aplicar(c: Context, codigo: String?) {
        val nuevo = decidir(codigo, actual(c)) ?: return
        val app = c.applicationContext
        if (Build.VERSION.SDK_INT >= 33) {
            // Activities declare `locale` in configChanges: nothing is recreated (the main WebView never reloads).
            app.getSystemService(LocaleManager::class.java).applicationLocales = LocaleList.forLanguageTags(nuevo)
        } else {
            app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(LLAVE, nuevo).apply()
        }
        // Channel names are only read when created: refresh them in the new language.
        val ctx = enIdioma(app, nuevo)
        ServicioPush.crearCanal(ctx)
        ServicioSalida.crearCanal(ctx)
    }

    /** API < 33: wraps a component's base context with the saved language. Later versions: unchanged. */
    fun envolver(base: Context): Context {
        if (Build.VERSION.SDK_INT >= 33) return base
        val c = guardado(base) ?: return base
        return enIdioma(base, c)
    }

    private fun enIdioma(base: Context, codigo: String): Context {
        val conf = Configuration(base.resources.configuration)
        conf.setLocales(LocaleList(Locale.forLanguageTag(codigo)))
        return base.createConfigurationContext(conf)
    }
}
