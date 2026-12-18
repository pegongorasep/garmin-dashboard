package com.ahilallevas.app

import android.content.Context
import android.content.Intent
import android.util.Log
import android.webkit.JavascriptInterface

/** Puente `AhiApp` para la web. Solo se agrega al WebView; la página se verifica al cargar. */
class PuenteJs(
    private val contexto: Context,
    private val urlActual: () -> String?,
    private val base: String,
) {
    private fun confiable() = Urls.puedeUsarPuente(urlActual(), base)

    @JavascriptInterface
    fun compartir(texto: String?, url: String?) {
        if (!confiable()) return
        val contenido = listOfNotNull(texto?.takeIf { it.isNotBlank() }, url?.takeIf { it.isNotBlank() })
            .joinToString("\n")
        if (contenido.isEmpty()) return
        val enviar = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, contenido)
        }
        val hoja = Intent.createChooser(enviar, contexto.getString(R.string.compartir))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        contexto.startActivity(hoja)
    }

    /** De A2/A3: por ahora solo registra. */
    @JavascriptInterface
    fun salir() {
        if (confiable()) Log.i(TAG, "salir() (pendiente de A2/A3)")
    }

    /** De A2/A3: por ahora solo registra. */
    @JavascriptInterface
    fun sesionCerrada() {
        if (confiable()) Log.i(TAG, "sesionCerrada() (pendiente de A2/A3)")
    }

    private companion object {
        const val TAG = "AhiApp"
    }
}
