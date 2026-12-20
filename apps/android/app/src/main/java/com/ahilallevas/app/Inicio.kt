package com.ahilallevas.app

import java.util.regex.Pattern

enum class Pantalla { ENTRADA, NUEVA, WEB }

/** Lógica pura de arranque y de la cookie de sesión (sin Android, probable en la JVM). */
object Inicio {
    /** Con sesión guardada va directo a la web; si no, a la entrada. */
    fun pantallaInicial(sesionGuardada: String?): Pantalla =
        if (sesionGuardada.isNullOrEmpty()) Pantalla.ENTRADA else Pantalla.WEB

    /** Mismos atributos que `web/deps.poner_sesion` (Secure salvo en http de debug). */
    fun cookie(valor: String, base: String, diasSesion: Int = 60): String {
        val secure = if (base.startsWith("https://")) "; Secure" else ""
        return "sesion=$valor; Path=/; Max-Age=${diasSesion * 86400}; HttpOnly; SameSite=Lax$secure"
    }

    /** Marks the app for the server (`web/app_nativa.es_app`): service worker requests do not carry the custom User-Agent. */
    fun cookieApp(version: String, base: String): String {
        val secure = if (base.startsWith("https://")) "; Secure" else ""
        return "ahi_app=android/$version; Path=/; Max-Age=${365 * 86400}; HttpOnly; SameSite=Lax$secure"
    }

    /** `Set-Cookie`-style string for the registration cookie (same attributes as the server's, `Secure` only on https). */
    fun cookieRegistro(c: CookieRegistro, base: String): String {
        val secure = if (c.secure && base.startsWith("https://")) "; Secure" else ""
        return "${c.nombre}=${c.valor}; Path=/; Max-Age=${c.maxAge}; HttpOnly; SameSite=Lax$secure"
    }

    /** Where the «¿Es tu primera vez?» WebView ended: `liga` (one use, to trade for the session) and an optional site path to open next. */
    data class Listo(val liga: String, val siguiente: String?)

    /** [url] is the handoff page `/app/listo?c=<liga>[&next=/cuenta/formas]` of our own site, else null. `next` only from a short allow-list. */
    fun listo(url: String?, base: String): Listo? {
        if (url == null || !Urls.esInterna(url, base)) return null
        val u = try { java.net.URI(url) } catch (e: Exception) { return null }
        if (u.path != "/app/listo") return null
        val q = (u.rawQuery ?: "").split("&").mapNotNull { p -> p.split("=", limit = 2).takeIf { it.size == 2 } }.associate { it[0] to it[1] }
        val liga = q["c"]?.takeIf { it.isNotEmpty() && it.all { ch -> ch.isLetterOrDigit() || ch == '-' || ch == '_' } } ?: return null
        val siguiente = q["next"]?.let { java.net.URLDecoder.decode(it, "UTF-8") }?.takeIf { it == "/cuenta/formas" }
        return Listo(liga, siguiente)
    }

    private val CORREO = Pattern.compile("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")

    fun correoValido(correo: String): Boolean = CORREO.matcher(correo.trim()).matches()

    /** Solo dígitos, máximo 6. */
    fun soloCodigo(texto: String): String = texto.filter { it.isDigit() }.take(6)

    /** true si [url] es la página de entrada de la web (la sesión venció). */
    fun esEntrar(url: String?, base: String): Boolean {
        if (url == null || !Urls.esInterna(url, base)) return false
        val ruta = try { java.net.URI(url).path ?: "" } catch (e: Exception) { return false }
        return ruta == "/entrar" || ruta.startsWith("/entrar/")
    }
}
