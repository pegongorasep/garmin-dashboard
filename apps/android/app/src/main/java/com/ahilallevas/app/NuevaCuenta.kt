package com.ahilallevas.app

import android.annotation.SuppressLint
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * «¿Es tu primera vez?» (docs/CONTRATO_APP.md): the site's own page in a WebView, with no session. The web side finishes by
 * landing on `/app/listo?c=<liga>`; here that navigation is intercepted and the one-use `liga` is traded for the session
 * (`POST /api/app/liga`), exactly like any other sign-in. «Cancel» goes back to the sign-in screen (nothing was created).
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun NuevaCuenta(url: String, cookie: CookieRegistro?, api: ApiApp, alEntrar: (Sesion, String?) -> Unit, alCancelar: () -> Unit) {
    val scope = rememberCoroutineScope()
    var falla by remember { mutableStateOf(false) }
    val base = BuildConfig.BASE_URL
    Column(Modifier.fillMaxSize()) {
        AndroidView(
            modifier = Modifier.weight(1f).fillMaxWidth(),
            factory = { ctx ->
                WebView(ctx).apply {
                    // Explicit MATCH_PARENT (a WRAP_CONTENT WebView measures 0 high).
                    layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                    settings.javaScriptEnabled = true
                    settings.domStorageEnabled = true
                    settings.userAgentString = Urls.userAgent(settings.userAgentString, BuildConfig.VERSION_NAME)
                    val cm = CookieManager.getInstance()
                    cm.setAcceptCookie(true)
                    // Bind the registration to THIS WebView before the page loads; a link opened anywhere else is refused by the server.
                    if (cookie != null) {
                        cm.setCookie(base, Inicio.cookieRegistro(cookie, base))
                        cm.flush()
                    }
                    webViewClient = object : WebViewClient() {
                        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                            val u = request.url.toString()
                            val listo = Inicio.listo(u, base)
                            if (listo != null) {
                                scope.launch {
                                    val r = withContext(Dispatchers.IO) { api.liga(listo.liga) }
                                    if (r is Resultado.Ok) alEntrar(r.valor, listo.siguiente) else falla = true
                                }
                                return true
                            }
                            return !Urls.esInterna(u, base)   // never leave the site inside this WebView
                        }
                    }
                    loadUrl(url)
                }
            },
        )
        if (falla) Text(stringResource(R.string.entrada_error_servidor), modifier = Modifier.padding(16.dp))
        Spacer(Modifier.height(4.dp))
        TextButton(onClick = alCancelar, modifier = Modifier.padding(horizontal = 8.dp)) { Text(stringResource(R.string.entrada_volver)) }
    }
}
