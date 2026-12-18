package com.ahilallevas.app

import android.annotation.SuppressLint
import android.graphics.Bitmap
import android.graphics.Color as AColor
import android.view.View
import android.view.ViewGroup
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import androidx.webkit.WebViewAssetLoader
import org.json.JSONObject

/** What the overlay shows right now: `AhiMonito.poner({zona, pose, lado})` (docs/CONTRATO_APP.md). */
data class EstadoMonito(val zona: String?, val pose: String, val lado: String)

/**
 * Small transparent WebView with the person's cabezon, loaded from the local package (never the network).
 * Fixed size (the caller sizes it), not focusable, no scroll. `alListo(true)` once the page is loaded; false while (re)loading.
 * `recarga` changes when a new package lands. Only calls `poner` when the state changes.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun MonitoSuperpuesto(carpeta: CarpetaMonito, recarga: Int, estado: EstadoMonito, listo: Boolean, alListo: (Boolean) -> Unit, modifier: Modifier) {
    val web = remember { arrayOfNulls<WebView>(1) }
    AndroidView(
        modifier = modifier,
        factory = { ctx ->
            val loader = WebViewAssetLoader.Builder()
                .setDomain(DOMINIO)
                .addPathHandler("/monito/", WebViewAssetLoader.InternalStoragePathHandler(ctx, carpeta.dir))
                .build()
            WebView(ctx).apply {
                // MATCH_PARENT, as in MainActivity: with WRAP_CONTENT the page's viewport height is 0 and the monito collapses (docs/CONTRATO_APP.md §5)
                layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                setBackgroundColor(AColor.TRANSPARENT)
                isFocusable = false
                isFocusableInTouchMode = false
                isVerticalScrollBarEnabled = false
                isHorizontalScrollBarEnabled = false
                overScrollMode = View.OVER_SCROLL_NEVER
                setOnTouchListener { _, _ -> true }   // taps belong to the Compose layer above
                with(settings) {
                    javaScriptEnabled = true
                    blockNetworkLoads = true
                    allowFileAccess = false
                    allowContentAccess = false
                    domStorageEnabled = false
                }
                webViewClient = object : WebViewClient() {
                    override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                        if (request.url.host == DOMINIO) loader.shouldInterceptRequest(request.url) ?: sinRed()
                        else sinRed()   // nothing but the local package

                    override fun onPageFinished(view: WebView, url: String?) { alListo(url?.startsWith("https://$DOMINIO/") == true) }
                    override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) { alListo(false) }
                }
                web[0] = this
            }
        },
        onRelease = { web[0] = null; it.destroy() },
    )
    LaunchedEffect(recarga) {
        web[0]?.loadUrl("https://$DOMINIO/monito/${ReglasMonito.ARCHIVO_HTML}")
    }
    LaunchedEffect(listo, estado) {
        if (!listo) return@LaunchedEffect
        val o = JSONObject().put("pose", estado.pose).put("lado", estado.lado)
        if (estado.zona != null) o.put("zona", estado.zona)
        web[0]?.evaluateJavascript("window.AhiMonito && AhiMonito.poner($o)", null)
    }
}

private const val DOMINIO = "appassets.androidplatform.net"

private fun sinRed() = WebResourceResponse("text/plain", "utf-8", 403, "Blocked", emptyMap(), java.io.ByteArrayInputStream(ByteArray(0)))
