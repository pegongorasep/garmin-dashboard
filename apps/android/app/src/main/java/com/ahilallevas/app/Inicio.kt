package com.ahilallevas.app

import java.util.regex.Pattern

enum class Pantalla { ENTRADA, WEB }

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
