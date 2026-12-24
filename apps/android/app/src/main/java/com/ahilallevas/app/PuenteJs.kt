package com.ahilallevas.app

import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import com.ahilallevas.app.sources.ConnectActivity

/** The `AhiApp` JS bridge: part of the app↔web contract (docs/CONTRATO_APP.md). Add a function only there and in iOS too. */
class PuenteJs(
    private val contexto: Context,
    private val urlActual: () -> String?,
    private val base: String,
    /** Se llama en el hilo principal (el puente corre en el hilo JavaBridge). */
    private val alSesionCerrada: () -> Unit = {},
    /** Called on the main thread with the answer of `AhiDatos.actualizar()` (pull to refresh). */
    private val alRefrescoListo: (Boolean) -> Unit = {},
    /** Plays haptic pulses on the main thread (needs a view); null in tests. */
    private val alVibrar: (List<Haptica.Paso>) -> Unit = {},
) {
    private val principal = Handler(Looper.getMainLooper())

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

    /** Abre la pantalla nativa de salida (o la salida en curso, que ella misma detecta). */
    @JavascriptInterface
    fun salir() {
        if (!confiable()) return
        MonitoPaquete.sincronizar(contexto)   // background; never delays the outing
        contexto.startActivity(SalidaActivity.intentAbrir(contexto).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    /** Opens the native «Connect your watch» screen (Health Connect; docs/PLAN_FUENTES.md, F4b). */
    @JavascriptInterface
    fun conectarReloj() {
        if (!confiable()) return
        contexto.startActivity(ConnectActivity.intent(contexto).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    /** La web cerró la sesión: se borra la guardada y se vuelve a la entrada nativa. */
    @JavascriptInterface
    fun sesionCerrada() {
        if (confiable()) principal.post(alSesionCerrada)
    }

    /** The web tells the app the account's language ("es" | "en"); the app follows it (IdiomaApp). Anything else is ignored. */
    @JavascriptInterface
    fun idioma(codigo: String?) {
        if (!confiable()) return
        val c = IdiomaApp.decidir(codigo, null) ?: return
        principal.post { IdiomaApp.aplicar(contexto, c) }
    }

    /** The web tells the app its theme ("light" | "dark"); native screens follow it (TemaApp). Anything else is ignored. */
    @JavascriptInterface
    fun tema(tema: String?) {
        if (!confiable()) return
        principal.post { TemaApp.aplicar(contexto, tema) }
    }

    /** Pull to refresh: the web answers `AhiDatos.actualizar()` here (`true` = data refreshed, no reload needed). */
    @JavascriptInterface
    fun refrescoListo(ok: Boolean) {
        if (confiable()) principal.post { alRefrescoListo(ok) }
    }

    /** A short haptic: "toque" | "listo" | "festejo"; anything else is ignored (docs/CONTRATO_APP.md §2). */
    @JavascriptInterface
    fun vibra(tipo: String?) {
        if (!confiable()) return
        val pasos = Haptica.pasos(tipo, android.os.Build.VERSION.SDK_INT)
        if (pasos.isNotEmpty()) principal.post { alVibrar(pasos) }
    }
}
