package com.ahilallevas.app

import java.net.URI

/**
 * App Links: which shared links open inside the app and how they map onto the app's base URL.
 * Keep the allowlist in sync with `web/enlaces.py` (assetlinks.json), the manifest intent filter and iOS `AppLinks`.
 */
object EnlacesApp {
    const val HOST = "ahilallevas.com"
    val prefijos = listOf("/grupos/unirse/")

    /** The URL to load for an incoming link, or null if it is not one of ours. Only path and query are kept (debug builds swap the origin). */
    fun destino(enlace: String?, base: String): String? {
        if (enlace == null) return null
        val u = try { URI(enlace.trim()) } catch (e: Exception) { return null }
        if (u.scheme?.lowercase() != "https" || u.host?.lowercase() != HOST || u.userInfo != null) return null
        if (u.port != -1 && u.port != 443) return null
        val ruta = u.rawPath ?: return null
        if (ruta.contains("..") || ruta.contains('\\')) return null
        if (prefijos.none { ruta.startsWith(it) && ruta.length > it.length }) return null
        val consulta = u.rawQuery?.let { "?$it" } ?: ""
        return base.trimEnd('/') + ruta + consulta
    }
}
