package com.ahilallevas.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.Process
import android.os.SystemClock
import android.util.Log
import android.provider.MediaStore
import android.webkit.CookieManager
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.view.ViewGroup
import android.webkit.WebResourceError
import android.webkit.WebView
import androidx.compose.ui.graphics.toArgb
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.core.content.FileProvider
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import java.io.File

class MainActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    private var webView: WebView? = null
    private var selector: ValueCallback<Array<Uri>>? = null
    private var fotoCamara: Uri? = null
    private lateinit var almacen: AlmacenSesion
    private val pantalla = mutableStateOf<Pantalla?>(null)
    private val avisoNotif = mutableStateOf(false)
    /** Absolute URL of the «¿Es tu primera vez?» page while the sign-in waits for the answer. */
    private val urlNueva = mutableStateOf<String?>(null)
    private val cookieNueva = mutableStateOf<CookieRegistro?>(null)
    /** Outing on disk that is not running (process died); the live one comes from SalidaCurso. */
    private val salidaPendiente = mutableStateOf<SalidaPendiente?>(null)

    /** URL actual para el puente (hilo JavaBridge): WebView solo se toca en el hilo principal. */
    /** Destino pedido por un aviso al abrir (una vez); null = la base. */
    private var destinoAviso: String? = null
    /** The system alerts dialog is open: the watch offer waits for the answer so it never covers the dialog. */
    private val dialogoNotif = mutableStateOf(false)
    private val pedirNotif =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { dialogoNotif.value = false }

    @Volatile private var urlActual: String? = null

    private val principal = android.os.Handler(android.os.Looper.getMainLooper())
    /** The web shell painted its first screen (the system splash waits for it, up to [ArranqueWeb.LIMITE_MS]). */
    private var webPintada by mutableStateOf(false)
    /** `SystemClock.uptimeMillis()` when the activity started: the splash cap counts from here (see [ArranqueWeb.agotado]). */
    private var arranqueInicioMs = 0L
    private var arranqueRegistrado = false
    private var sondeo = 0
    /** Waiting for `AhiDatos.actualizar()`: gets the result (true = refreshed). Null when no pull is running. */
    private var refrescoPendiente: ((Boolean) -> Unit)? = null

    private val elegirArchivo =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
            val cb = selector ?: return@registerForActivityResult
            selector = null
            var uris: Array<Uri>? = null
            if (r.resultCode == RESULT_OK) {
                val datos = r.data
                uris = when {
                    datos?.clipData != null -> {
                        val clip = datos.clipData!!
                        Array(clip.itemCount) { clip.getItemAt(it).uri }
                    }
                    datos?.data != null -> arrayOf(datos.data!!)
                    fotoCamara != null -> arrayOf(fotoCamara!!)
                    else -> null
                }
            }
            fotoCamara = null
            cb.onReceiveValue(uris)
        }

    @SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
    override fun onCreate(savedInstanceState: Bundle?) {
        arranqueInicioMs = SystemClock.uptimeMillis()
        installSplashScreen().setKeepOnScreenCondition {
            val agotado = arranqueAgotado()
            val sigue = ArranqueWeb.mantener(pantalla.value != null, pantalla.value == Pantalla.WEB, webPintada, agotado)
            if (!sigue) registrarArranque(agotado)
            sigue
        }
        super.onCreate(savedInstanceState)
        // Android 15+ dibuja bajo las barras: fondo de la marca detrás y barras con íconos claros.
        TemaApp.cargar(this)
        TemaApp.barras(this)
        almacen = AlmacenSesion(applicationContext)
        lifecycle.addObserver(UpdatePromptUi(this))   // in-app update prompt (optional / forced)
        ServicioPush.crearCanal(applicationContext)
        if (savedInstanceState == null) destinoAviso = destinoDe(intent)
        SubidaSalida.reencolarPendientes(applicationContext)
        com.ahilallevas.app.sources.Sources.onAppOpen(applicationContext)
        GpsRulesStore.refresh(applicationContext)
        // Proceso muerto con una salida a medias (p. ej. se reinstaló la app): se ofrece Seguir / Terminar.
        if (savedInstanceState == null && SalidaCurso.actual == null && almacen.leer() != null &&
            CarpetaSalida.hayPendiente(filesDir)
        ) {
            startActivity(Intent(this, SalidaActivity::class.java))
        }
        val base = BuildConfig.BASE_URL
        val api = ApiApp(base, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME)))
        CookieManager.getInstance().apply {   // on every start, with or without a saved session
            setAcceptCookie(true)
            setCookie(base, Inicio.cookieApp(BuildConfig.VERSION_NAME, base))
            flush()
        }

        // Al arrancar: con sesión guardada va directo a la web (la cookie se pone antes de cargarla).
        val guardada = almacen.leer()
        if (Inicio.pantallaInicial(guardada) == Pantalla.WEB && guardada != null) {
            ponerCookie(base, guardada) { pantalla.value = Pantalla.WEB }
            RegistroPush.sincronizar(applicationContext)
            MonitoPaquete.sincronizar(applicationContext)
        } else {
            pantalla.value = Pantalla.ENTRADA
        }

        val acciones = EntradaAcciones(
            api = api,
            idioma = if (java.util.Locale.getDefault().language == "en") "en" else "es",
            googleDisponible = BuildConfig.GOOGLE_WEB_CLIENT_ID.isNotEmpty(),
            pedirGoogle = { nonce ->
                GoogleLogin.pedirToken(this, BuildConfig.GOOGLE_WEB_CLIENT_ID, nonce)
            },
            alNueva = { ruta, cookie ->
                cookieNueva.value = cookie
                urlNueva.value = base.trimEnd('/') + ruta
                pantalla.value = Pantalla.NUEVA
            },
            alEntrar = { s ->
                // Cuenta nueva o no, se abre la web: ella lleva sola al onboarding.
                almacen.guardar(s.valor)
                ponerCookie(base, s.valor) { pantalla.value = Pantalla.WEB }
                RegistroPush.sincronizar(applicationContext)
                MonitoPaquete.sincronizar(applicationContext)
                explicarNotificaciones()
            },
        )

        setContent {
            BarrasDelTema(this)
            // Contenedor con el fondo de la marca y el espacio de las barras y del teclado (el chat no queda tapado).
            // First start in the app: offer «Connect your watch» once, after the notifications explanation (if any).
            androidx.compose.runtime.LaunchedEffect(pantalla.value, avisoNotif.value, dialogoNotif.value) {
                if (com.ahilallevas.app.sources.ConnectModel.canOfferWatch(pantalla.value == Pantalla.WEB, avisoNotif.value, dialogoNotif.value)) ofrecerReloj()
            }
            Column(Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().imePadding()) {
                if (pantalla.value == Pantalla.WEB) {
                    FranjaSalidaVista(salidaPendiente.value) { startActivity(SalidaActivity.intentAbrir(this@MainActivity)) }
                }
                Box(Modifier.weight(1f).fillMaxWidth()) { Raiz(acciones, savedInstanceState) }
            }
        }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (pantalla.value == Pantalla.NUEVA) {   // back out of «¿Es tu primera vez?»: nothing was created
                    pantalla.value = Pantalla.ENTRADA
                    return
                }
                val w = webView
                if (w != null && w.canGoBack()) {
                    w.goBack()
                } else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })
    }

    @androidx.compose.runtime.Composable
    private fun Raiz(acciones: EntradaAcciones, savedInstanceState: Bundle?) {
        run {
            if (avisoNotif.value && pantalla.value == Pantalla.WEB) {
                PermisoAvisos(
                    alPermitir = { dialogoNotif.value = true; avisoNotif.value = false; pedirNotif.launch(Manifest.permission.POST_NOTIFICATIONS) },
                    alAhoraNo = { avisoNotif.value = false },
                )
                return@run
            }
            when (pantalla.value) {
                Pantalla.ENTRADA -> Entrada(acciones)
                Pantalla.NUEVA -> NuevaCuenta(
                    url = urlNueva.value ?: BuildConfig.BASE_URL,
                    cookie = cookieNueva.value,
                    api = acciones.api,
                    alEntrar = { s, siguiente ->
                        if (siguiente != null) destinoAviso = BuildConfig.BASE_URL.trimEnd('/') + siguiente
                        acciones.alEntrar(s)
                    },
                    alCancelar = { pantalla.value = Pantalla.ENTRADA },
                )
                Pantalla.WEB -> AndroidView(
                    modifier = Modifier.fillMaxSize(),
                    factory = { ctx -> crearRefrescable(ctx, savedInstanceState) },
                    onRelease = { webView = null; urlActual = null; alTerminarCarga = null },
                )
                null -> Box(Modifier.fillMaxSize().background(Paleta.fondo))
            }
        }
    }

    /** Pull-to-refresh around the web view: only at the very top of the page; release reloads it like a browser. Both MATCH_PARENT. */
    private fun crearRefrescable(ctx: Context, estado: Bundle?): SwipeRefreshLayout {
        val w = crearWebView(ctx, estado)
        val capa = SwipeRefreshLayout(ctx)
        capa.layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        capa.addView(w, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        capa.setColorSchemeColors(Paleta.acento.toArgb())
        capa.setProgressBackgroundColorSchemeColor(Paleta.superficie.toArgb())
        capa.setOnChildScrollUpCallback { _, _ -> !PullRefresh.canPull(w.scrollY, w.canScrollVertically(-1)) }
        capa.setOnRefreshListener {
            val recargar = {
                val destino = PullRefresh.reloadTarget(w.url, urlActual, BuildConfig.BASE_URL)
                if (w.url.isNullOrBlank() || w.url == "about:blank") w.loadUrl(destino ?: BuildConfig.BASE_URL) else w.reload()
            }
            // The web refreshes its data in place; no answer (or none in time, or false) falls back to the full reload.
            val fin = object : (Boolean) -> Unit {
                override fun invoke(ok: Boolean) {
                    if (refrescoPendiente !== this) return
                    refrescoPendiente = null
                    if (PullRefresh.recargarTras(ok)) recargar() else capa.isRefreshing = false
                }
            }
            refrescoPendiente = fin
            w.evaluateJavascript(PullRefresh.SCRIPT) { r -> if (PullRefresh.recargarYa(r)) fin(false) }
            principal.postDelayed({ fin(false) }, PullRefresh.TIMEOUT_MS)
        }
        alTerminarCarga = { refrescoPendiente = null; capa.isRefreshing = false }
        return capa
    }

    private var alTerminarCarga: (() -> Unit)? = null

    @SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
    private fun crearWebView(ctx: Context, estado: Bundle?): WebView {
        val base = BuildConfig.BASE_URL
        val w = WebView(ctx)
        w.setBackgroundColor(Paleta.fondo.toArgb())   // the theme's page colour from the first frame, never the default white
        // Explicit MATCH_PARENT: with the default WRAP_CONTENT params, CSS vh/dvh resolve to 0.
        w.layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        webView = w
        with(w.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = Urls.userAgent(userAgentString, BuildConfig.VERSION_NAME)
        }
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(w, false)
        }
        w.addJavascriptInterface(
            PuenteJs(applicationContext, { urlActual }, base, { cerrarSesionLocal() },
                { ok -> refrescoPendiente?.invoke(ok) },
                { pasos -> pasos.forEach { p -> principal.postDelayed({ w.performHapticFeedback(p.constante) }, p.retrasoMs) } }),
            "AhiApp",
        )

        w.webViewClient = object : WebViewClient() {
            override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
                alCambiarUrl(url, base)
                sondearPintado(view)   // from the first byte, not from onPageFinished (which waits for every image and font)
            }

            override fun onPageFinished(view: WebView, url: String?) {
                alTerminarCarga?.invoke()
                sondearPintado(view)
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) alTerminarCarga?.invoke()
            }

            override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
                alCambiarUrl(url, base)
            }

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url.toString()
                if (Urls.esInterna(url, base)) return false
                abrirFuera(request.url)
                return true
            }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView,
                callback: ValueCallback<Array<Uri>>,
                params: FileChooserParams,
            ): Boolean {
                selector?.onReceiveValue(null)
                selector = callback
                return try {
                    elegirArchivo.launch(armarSelector(params))
                    true
                } catch (e: ActivityNotFoundException) {
                    selector = null
                    callback.onReceiveValue(null)
                    false
                }
            }
        }
        w.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            descargar(url, userAgent, contentDisposition, mimeType)
        }

        val aviso = destinoAviso
        destinoAviso = null
        if (estado != null) w.restoreState(estado) else w.loadUrl(aviso ?: base)
        return w
    }

    private fun arranqueAgotado() = ArranqueWeb.agotado(arranqueInicioMs, SystemClock.uptimeMillis())

    /** One line in logcat (`AhiArranque`) when the splash goes away: why, and the times since process start and since the activity started. */
    private fun registrarArranque(porLimite: Boolean) {
        if (arranqueRegistrado) return
        arranqueRegistrado = true
        val ahora = SystemClock.uptimeMillis()
        Log.i("AhiArranque", "splash released by ${if (porLimite) "cap" else "paint/screen"}: " +
            "${ahora - arranqueInicioMs} ms since onCreate, ${ahora - Process.getStartUptimeMillis()} ms since process start")
    }

    /** From the moment the page starts loading, asks it every [ArranqueWeb.SONDEO_MS] whether it painted; the splash waits for that. */
    private fun sondearPintado(view: WebView) {
        if (webPintada || arranqueAgotado()) return
        val mio = ++sondeo
        val paso = object : Runnable {
            override fun run() {
                if (mio != sondeo || webPintada || arranqueAgotado() || webView !== view) return
                view.evaluateJavascript(ArranqueWeb.SONDA) { r ->
                    if (ArranqueWeb.pintada(r)) webPintada = true else principal.postDelayed(this, ArranqueWeb.SONDEO_MS)
                }
            }
        }
        paso.run()
    }

    /** Hilo principal. Si la web mandó a /entrar estando en la app, la sesión venció. */
    private fun alCambiarUrl(url: String?, base: String) {
        urlActual = url
        if (Inicio.esEntrar(url, base)) cerrarSesionLocal()
    }

    /** Where an intent wants to go: a tapped notification's `url`, or a shared link (App Link). Pending until the web view exists, i.e. until signed in. */
    private fun destinoDe(intent: Intent?): String? {
        val base = BuildConfig.BASE_URL
        if (intent?.action == Intent.ACTION_VIEW) return EnlacesApp.destino(intent.dataString, base)
        return Push.destino(intent?.getStringExtra(Push.EXTRA_URL), base)
    }

    /** Un aviso tocado con la app ya abierta: carga su `url` (la activity es singleTop). */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        val destino = destinoDe(intent) ?: return
        val w = webView
        if (w != null) w.loadUrl(destino) else destinoAviso = destino
    }

    /** Once ever, when there is something to connect (docs/PLAN_FUENTES.md, F4b); the screen itself marks the offer as shown. */
    private fun ofrecerReloj() {
        val store = com.ahilallevas.app.sources.PrefsSyncStore(applicationContext)
        val disponibilidad = com.ahilallevas.app.sources.HcAvailability.of(com.ahilallevas.app.sources.Sources.status(this))
        if (com.ahilallevas.app.sources.ConnectModel.shouldOffer(store.offered, store.connected, disponibilidad)) {
            store.offered = true   // never twice, whatever the person does
            startActivity(com.ahilallevas.app.sources.ConnectActivity.intent(this, offer = true))
        }
    }

    /** Primer login (Android 13+): si aún no se pidió el permiso de notificaciones, explica y lo pide. */
    private fun explicarNotificaciones() {
        if (Build.VERSION.SDK_INT < 33) return
        val a = AlmacenPush(applicationContext)
        if (a.permisoPedido ||
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        ) return
        a.permisoPedido = true
        avisoNotif.value = true
    }

    /**
     * Cierra la sesión local y vuelve a la entrada. Primero (en segundo plano, best effort) se quita el token
     * en el servidor con la sesión que aún está guardada; solo después se borra la sesión local.
     */
    private fun cerrarSesionLocal() {
        if (pantalla.value == Pantalla.ENTRADA) return
        val vieja = almacen.leer()
        val ctx = applicationContext
        val llaveConexion = com.ahilallevas.app.sources.Sources.currentKey(ctx)
        com.ahilallevas.app.sources.Sources.signOut(ctx)   // the next person on this phone starts with nothing connected and is offered the watch
        pantalla.value = Pantalla.ENTRADA
        Thread {
            com.ahilallevas.app.sources.Sources.revokeKey(ctx, llaveConexion)   // best effort, while the session is still stored
            RegistroPush.quitar(ctx, vieja)
            // si ya entró otra sesión mientras tanto, no se toca
            if (almacen.leer() == vieja) almacen.borrar()
        }.start()
        CookieManager.getInstance().removeAllCookies {
            CookieManager.getInstance().setCookie(BuildConfig.BASE_URL, Inicio.cookieApp(BuildConfig.VERSION_NAME, BuildConfig.BASE_URL))   // keep the app marker
            CookieManager.getInstance().flush()
        }
    }

    private fun ponerCookie(base: String, valor: String, listo: () -> Unit) {
        val cm = CookieManager.getInstance()
        cm.setAcceptCookie(true)
        cm.setCookie(base, Inicio.cookieApp(BuildConfig.VERSION_NAME, base))
        cm.setCookie(base, Inicio.cookie(valor, base)) {
            cm.flush()
            listo()
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView?.saveState(outState)
    }

    override fun onResume() {
        super.onResume()
        refrescarPendiente()
        com.ahilallevas.app.sources.Sources.reportPermissions(applicationContext)
        // A native sync that changed data while the page is open: the page re-fetches data.json quietly (no bar, no reload).
        com.ahilallevas.app.sources.DataRefresh.listener = {
            runOnUiThread { webView?.evaluateJavascript("window.AhiDatos && AhiDatos.refrescar()", null) }
        }
    }

    /** Reads a never-finished outing from disk (off the main thread) for the strip. */
    private fun refrescarPendiente() {
        val dir = filesDir
        Thread {
            val p = CarpetaSalida.enCursoPendiente(dir)?.let { (c, e) ->
                SalidaPendiente(e, OutingAdapter.distanceM(c.leerPuntos(), e))
            }
            runOnUiThread { salidaPendiente.value = p }
        }.start()
    }

    override fun onPause() {
        com.ahilallevas.app.sources.DataRefresh.listener = null
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onDestroy() {
        selector?.onReceiveValue(null)
        selector = null
        super.onDestroy()
    }

    private fun abrirFuera(uri: Uri) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, uri))
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, uri.toString(), Toast.LENGTH_SHORT).show()
        }
    }

    /** Galería y, si la página pide imagen (accept o capture), también la cámara. */
    private fun armarSelector(params: WebChromeClient.FileChooserParams): Intent {
        val tipos = params.acceptTypes.filter { it.isNotBlank() }
        val pideImagen = tipos.isEmpty() || tipos.any { it.startsWith("image") }
        val soloImagen = tipos.isNotEmpty() && tipos.all { it.startsWith("image") }

        val contenido = Intent(Intent.ACTION_GET_CONTENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = if (soloImagen) "image/*" else "*/*"
            if (tipos.size > 1 || (tipos.isNotEmpty() && !soloImagen)) {
                putExtra(Intent.EXTRA_MIME_TYPES, tipos.toTypedArray())
            }
            putExtra(
                Intent.EXTRA_ALLOW_MULTIPLE,
                params.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE,
            )
        }

        val camara = if (pideImagen) intentCamara() else null
        // Con capture, la cámara va primero; el selector sigue disponible.
        return Intent(Intent.ACTION_CHOOSER).apply {
            putExtra(Intent.EXTRA_INTENT, contenido)
            putExtra(Intent.EXTRA_TITLE, getString(R.string.elegir_archivo))
            if (camara != null) putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(camara))
        }
    }

    private fun intentCamara(): Intent? {
        val captura = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        if (captura.resolveActivity(packageManager) == null) return null
        return try {
            val carpeta = File(cacheDir, "fotos").apply { mkdirs() }
            val archivo = File.createTempFile("foto_", ".jpg", carpeta)
            val uri = FileProvider.getUriForFile(this, "$packageName.fotos", archivo)
            fotoCamara = uri
            captura.putExtra(MediaStore.EXTRA_OUTPUT, uri)
            captura.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            captura
        } catch (e: Exception) {
            null
        }
    }

    private fun descargar(url: String, userAgent: String, disposicion: String?, mime: String?) {
        try {
            val nombre = URLUtil.guessFileName(url, disposicion, mime)
            val cookie = CookieManager.getInstance().getCookie(url)
            val pedido = DownloadManager.Request(Uri.parse(url)).apply {
                setMimeType(mime)
                addRequestHeader("User-Agent", userAgent)
                if (cookie != null) addRequestHeader("Cookie", cookie)
                setTitle(nombre)
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nombre)
            }
            (getSystemService(DOWNLOAD_SERVICE) as DownloadManager).enqueue(pedido)
            Toast.makeText(this, R.string.descargando, Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            abrirFuera(Uri.parse(url))
        }
    }
}
