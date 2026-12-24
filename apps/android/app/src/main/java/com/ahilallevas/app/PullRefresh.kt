package com.ahilallevas.app

/** Pull-to-refresh decisions kept free of Android types so they can be unit tested. */
object PullRefresh {
    /** The gesture may start only when the page (and any inner scroller reported by the WebView) is at the very top. */
    fun canPull(scrollY: Int, canScrollUp: Boolean): Boolean = scrollY <= 0 && !canScrollUp

    /** What a pull reloads: the current page, or the last URL when the page failed (no current URL). */
    fun reloadTarget(currentUrl: String?, lastUrl: String?, base: String): String? =
        currentUrl?.takeIf { it.isNotBlank() && it != "about:blank" } ?: lastUrl?.takeIf { it.isNotBlank() } ?: base.takeIf { it.isNotBlank() }

    /** How long the web has to answer `AhiDatos.actualizar()` before the page is reloaded the old way. */
    const val TIMEOUT_MS = 8000L

    /**
     * Asks the web to refresh its data without reloading. Returns "espera" when the function exists (the answer comes later
     * through `AhiApp.refrescoListo(ok)`) and "falta" when it does not (server-rendered page, old page): reload.
     */
    const val SCRIPT = "(function(){var d=window.AhiDatos;if(!d||typeof d.actualizar!=='function')return 'falta';" +
        "var f=function(ok){window.AhiApp&&window.AhiApp.refrescoListo(!!ok)};" +
        "try{d.actualizar({aviso:true}).then(f,function(){f(false)})}catch(e){return 'falta'}return 'espera'})()"

    /** True when the function is missing: the page must be fully reloaded right away. */
    fun recargarYa(resultado: String?): Boolean = resultado?.trim()?.trim('"') != "espera"

    /** The web answered: only a `true` ends the spinner without reloading. */
    fun recargarTras(ok: Boolean): Boolean = !ok
}
