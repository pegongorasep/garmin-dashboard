package com.ahilallevas.app

import java.net.URI

/** Lógica pura de direcciones y User-Agent (sin Android, para probarla en la JVM). */
object Urls {
    private fun origen(url: String): Pair<String, String>? = try {
        val u = URI(url)
        val esquema = u.scheme?.lowercase()
        val host = u.host?.lowercase()
        if (esquema == null || host == null) null
        else esquema to (if (u.port == -1) host else "$host:${u.port}")
    } catch (e: Exception) {
        null
    }

    /** true si [url] es del mismo sitio que [base] (mismo esquema, host y puerto): se abre dentro. */
    fun esInterna(url: String, base: String): Boolean {
        val a = origen(url) ?: return false
        val b = origen(base) ?: return false
        return a == b
    }

    /** true si la página puede usar el puente JS `AhiApp`: solo el sitio base. */
    fun puedeUsarPuente(url: String?, base: String): Boolean =
        url != null && esInterna(url, base)

    /** El User-Agent del WebView más la marca de la app. */
    fun userAgent(webView: String, version: String): String =
        "$webView AhiLaLlevasApp/$version (android)"
}
