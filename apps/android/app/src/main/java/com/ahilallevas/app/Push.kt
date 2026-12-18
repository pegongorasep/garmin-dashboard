package com.ahilallevas.app

import java.net.URI

/** Lógica pura del push (sin Android, probable en la JVM). */
object Push {
    const val EXTRA_URL = "url"

    /**
     * A dónde ir al tocar un aviso. null = no hay `url` en el intento (arranque normal).
     * Solo rutas del mismo sitio; cualquier otra cosa lleva a la base.
     */
    fun destino(url: String?, base: String): String? {
        if (url == null) return null
        val limpia = url.trim()
        val b = base.trimEnd('/')
        if (limpia.startsWith("/") && !limpia.startsWith("//") && !limpia.contains('\\')) {
            return if (esUri(b + limpia)) b + limpia else b
        }
        return if (Urls.esInterna(limpia, base) && esHttp(limpia)) limpia else b
    }

    private fun esUri(s: String) = try { URI(s); true } catch (e: Exception) { false }

    private fun esHttp(s: String) = try {
        URI(s).scheme?.lowercase() in setOf("http", "https")
    } catch (e: Exception) {
        false
    }

    /** Los avisos con el mismo `tag` se reemplazan; sin tag cada aviso es nuevo. */
    fun tagDe(data: Map<String, String>): String? = data["tag"]?.takeIf { it.isNotBlank() }

    /** Título y texto de la notificación; null si el mensaje no trae nada que mostrar. */
    fun textoDe(titulo: String?, cuerpo: String?): Pair<String, String>? {
        if (titulo.isNullOrBlank() && cuerpo.isNullOrBlank()) return null
        return (titulo ?: "") to (cuerpo ?: "")
    }
}
