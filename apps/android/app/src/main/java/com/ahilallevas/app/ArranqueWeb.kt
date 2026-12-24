package com.ahilallevas.app

/**
 * Cold start as one step: the system splash stays until the web has painted its first screen, so there is no flat
 * screen or web loader in between. Pure decisions, no Android types (unit tested).
 */
object ArranqueWeb {
    /** Hard limit, counted from the moment the activity starts: after this the splash goes away whatever the web did (slow network,
     *  cold server) and the web's own loader (the same logo) takes over. Short on purpose: a splash that outlasts the wait looks frozen. */
    const val LIMITE_MS = 2500L

    /** How often the page is asked whether it has painted. */
    const val SONDEO_MS = 100L

    /** The shell sets `body.cargando-app` until it paints; server-rendered pages never have it, so they count as painted. */
    const val SONDA = "(function(){var b=document.body;return /^https?:/.test(location.protocol)&&!!b&&!b.classList.contains('cargando-app')})()"

    /** `evaluateJavascript` hands back the JSON of the result: "true" once the page has painted. */
    fun pintada(resultado: String?): Boolean = resultado?.trim() == "true"

    /** The cap, read from a clock (not from a delayed message: a busy main thread, e.g. the first WebView start, delays those). */
    fun agotado(inicioMs: Long, ahoraMs: Long): Boolean = ahoraMs - inicioMs >= LIMITE_MS

    /**
     * Whether the splash stays. [pantallaDefinida]: the app already knows if it shows the web or the sign-in
     * (false while the saved session is being read). Only the web screen waits for the paint.
     */
    fun mantener(pantallaDefinida: Boolean, enWeb: Boolean, webPintada: Boolean, agotado: Boolean): Boolean =
        !agotado && (!pantallaDefinida || (enWeb && !webPintada))
}
