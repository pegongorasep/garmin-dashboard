package com.ahilallevas.app

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.graphics.Paint
import android.graphics.Typeface
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.compose.ui.graphics.toArgb
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.clickable
import androidx.compose.ui.unit.IntOffset
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.nativeCanvas
import com.ahilallevas.app.outing.GpsStatus
import com.ahilallevas.app.outing.OutingEngine
import com.ahilallevas.app.outing.Split
import kotlin.math.max
import kotlin.math.min
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.sp
import androidx.work.WorkInfo
import androidx.work.WorkManager
import java.io.File
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// Colores de diseno/tokens.json (tema oscuro), como en Entrada.kt.
private val Fondo get() = Paleta.fondo
private val Superficie get() = Paleta.superficie
private val Tinta get() = Paleta.tinta
private val Tinta2 get() = Paleta.tinta2
private val Acento get() = Paleta.acento
private val Aviso get() = Paleta.error
private val COLOR_BORDE_TRAZO get() = Paleta.bordeTrazo
private val MonoRopa = Color(0xFF2B3358)
private val MonoAtras = Color(0xFF1B2140)
private val Tenis = Color(0xFFE0503C)

/** Lo que muestra el resumen de una salida terminada (números del celular). */
class DatosResumen(val id: String, val distanciaM: Double, val duracionMs: Long, val trazo: List<PuntoGps>, val huecos: Set<Long> = emptySet(),
    val ritmoPromSKm: Double? = null, val ultimoKm: Split? = null,
)

private const val MONITO_DP = 64

// Layout D geometry (dp). The top card has a fixed height; the map frames the route in the free band between it
// and the bottom controls (76 dp button + 6 dp gap + 18 dp label + 40 dp from the bottom + 12 dp air).
private const val TARJETA_DP = 134
private const val BAJO_TARJETA_DP = 16 + TARJETA_DP + 10
private const val RESERVA_ARRIBA_DP = 16 + TARJETA_DP + 12
private const val RESERVA_ABAJO_DP = 40 + 18 + 6 + 76 + 12

/** Translucent floating surface of layout D (cards, round buttons, label pills): dark 0.88, light 0.92. */
private val Flota get() = if (TemaApp.claro) Paleta.superficie.copy(alpha = 0.92f) else Paleta.fondo.copy(alpha = 0.88f)

/** Simple vector icons for the outing controls (drawn, no icon library). */
private enum class Glifo { JUGAR, PAUSA, ALTO, BATERIA, AJUSTAR }

@Composable
private fun IconoSalida(glifo: Glifo, color: Color, tam: Dp) {
    Canvas(Modifier.size(tam)) {
        val u = size.width / 24f
        fun o(x: Float, y: Float) = Offset(x * u, y * u)
        val w = 2f * u
        val trazo = Stroke(width = w, cap = StrokeCap.Round, join = StrokeJoin.Round)
        when (glifo) {
            Glifo.JUGAR -> drawPath(Path().apply { moveTo(8 * u, 5 * u); lineTo(8 * u, 19 * u); lineTo(19 * u, 12 * u); close() }, color)
            Glifo.PAUSA -> {
                drawRoundRect(color, o(6f, 5f), Size(4f * u, 14f * u), CornerRadius(u))
                drawRoundRect(color, o(14f, 5f), Size(4f * u, 14f * u), CornerRadius(u))
            }
            Glifo.ALTO -> drawRoundRect(color, o(6f, 6f), Size(12f * u, 12f * u), CornerRadius(2f * u))
            Glifo.BATERIA -> {
                drawRoundRect(color, o(3f, 7f), Size(16f * u, 10f * u), CornerRadius(2f * u), style = trazo)
                drawLine(color, o(22f, 11f), o(22f, 13f), w, StrokeCap.Round)
                drawPath(Path().apply { moveTo(11 * u, 9 * u); lineTo(9 * u, 12 * u); lineTo(13 * u, 12 * u); lineTo(11 * u, 15 * u) }, color, style = trazo)
            }
            // Four corners pointing outwards: "zoom out / fit everything".
            Glifo.AJUSTAR -> drawPath(
                Path().apply {
                    moveTo(4 * u, 9 * u); lineTo(4 * u, 4 * u); lineTo(9 * u, 4 * u)
                    moveTo(15 * u, 4 * u); lineTo(20 * u, 4 * u); lineTo(20 * u, 9 * u)
                    moveTo(20 * u, 15 * u); lineTo(20 * u, 20 * u); lineTo(15 * u, 20 * u)
                    moveTo(9 * u, 20 * u); lineTo(4 * u, 20 * u); lineTo(4 * u, 15 * u)
                },
                color, style = trazo,
            )
        }
    }
}

/** Everything the caminito needs to host the monito overlay; `alTocar` is null with fewer than two zones (nothing to pick). */
class MonitoVista(
    val carpeta: CarpetaMonito, val recarga: Int, val estado: EstadoMonito,
    val listo: Boolean, val alListo: (Boolean) -> Unit, val alTocar: (() -> Unit)?,
)

private sealed class Fase {
    /** Ready: the live layout with a start button; GPS warms up but nothing is recorded. */
    object Listo : Fase()
    class Bateria(val volver: Fase) : Fase()
    class Recuperar(val carpeta: CarpetaSalida, val estado: EstadoSalida) : Fase()
    object Curso : Fase()
    class Resumen(val datos: DatosResumen) : Fase()
    class Subida(val datos: DatosResumen) : Fase()
}

class SalidaActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    private var fase by mutableStateOf<Fase>(Fase.Listo)
    private var permisoNegado by mutableStateOf(false)
    private var sinNotificaciones by mutableStateOf(false)
    private var conPermiso by mutableStateOf(false)
    private var pidioPermiso = false
    private var visible = false
    private var fixListo by mutableStateOf<FixListo?>(null)
    private val escucha by lazy { EscuchaListo(this) { fixListo = it } }

    private val pedirPermisos =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { r ->
            permisoNegado = r[Manifest.permission.ACCESS_FINE_LOCATION] != true
            sinNotificaciones = Build.VERSION.SDK_INT >= 33 && r[Manifest.permission.POST_NOTIFICATIONS] == false
            conPermiso = ServicioSalida.tienePermiso(this)
            decidir()
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.barras(this)
        MonitoPaquete.sincronizar(this)
        decidir()
        setContent { BarrasDelTema(this); Contenido() }
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                val f = fase
                if (f is Fase.Bateria) fase = f.volver else irAApp()
            }
        })
    }

    /** Back to the web app without touching the outing (service and state keep running). */
    private fun irAApp() {
        startActivity(
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP),
        )
        finish()
    }

    companion object {
        /** Opens the outing screen; if it already exists it is brought to front (never a second one). */
        fun intentAbrir(c: Context): Intent =
            Intent(c, SalidaActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT or Intent.FLAG_ACTIVITY_SINGLE_TOP)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (fase !is Fase.Bateria) decidir()
    }

    override fun onResume() {
        super.onResume()
        val antes = conPermiso
        conPermiso = ServicioSalida.tienePermiso(this)
        if (conPermiso != antes) permisoNegado = false // came back from Settings
        sincronizarEscucha()
    }

    override fun onStart() {
        super.onStart()
        visible = true
        sincronizarEscucha()
    }

    override fun onStop() {
        visible = false
        sincronizarEscucha()
        super.onStop()
    }

    /** Ready-screen location updates run only while this screen is the ready one, visible and permitted. */
    private fun sincronizarEscucha() {
        if (visible && fase is Fase.Listo && ServicioSalida.tienePermiso(this)) escucha.iniciar() else escucha.detener()
    }

    // ---------- Decisiones ----------

    private fun decidir() {
        val actual = SalidaCurso.actual
        if (actual != null && !actual.estado.terminada) {
            fase = Fase.Curso
            return
        }
        for (c in CarpetaSalida.todas(filesDir)) {
            val e = c.leerEstado() ?: continue
            when {
                e.terminada && e.guardada -> {
                    SubidaSalida.encolar(applicationContext, e.id)
                    fase = Fase.Subida(datosDe(c, e))
                    return
                }
                e.terminada -> {
                    fase = Fase.Resumen(datosDe(c, e))
                    return
                }
                else -> {
                    fase = Fase.Recuperar(c, e)
                    return
                }
            }
        }
        fase = Fase.Listo
        conPermiso = ServicioSalida.tienePermiso(this)
        if (!conPermiso && !pidioPermiso) { // no explanatory screen: the system dialog right away
            pidioPermiso = true
            pedir()
        }
        sincronizarEscucha()
    }

    private fun datosDe(c: CarpetaSalida, e: EstadoSalida): DatosResumen {
        val puntos = c.leerPuntos()
        val motor = OutingAdapter.replay(puntos, e)
        return DatosResumen(
            e.id, motor.distanceM, e.tiempoActivoMs(0), motor.countedFixes().map { OutingAdapter.pointOf(it) }, motor.gapBeforeMs(),
            motor.avgPaceSKm(), motor.lastSplit,
        )
    }

    private fun pedir() {
        val lista = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) lista.add(Manifest.permission.POST_NOTIFICATIONS)
        pedirPermisos.launch(lista.toTypedArray())
    }

    private fun abrirAjustes() {
        startActivity(
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)),
        )
    }

    private fun empezar() {
        if (!ServicioSalida.tienePermiso(this)) {
            if (permisoNegado) abrirAjustes() else pedir()
            return
        }
        escucha.detener()
        val ahora = System.currentTimeMillis()
        val estado = EstadoSalida(
            UUID.randomUUID().toString(), ahora, java.time.ZoneId.systemDefault().id,
            rules = GpsRulesStore(this).current(),   // frozen for this outing
        )
        val carpeta = CarpetaSalida(File(CarpetaSalida.raiz(filesDir), estado.id))
        carpeta.guardarEstado(estado)
        SalidaCurso.actual = SalidaActiva(carpeta, estado, emptyList())
        ServicioSalida.arrancar(this)
        MonitoPaquete.sincronizar(this)   // in the background; the outing never waits for it
        fase = Fase.Curso
    }

    private fun seguirRecuperada(c: CarpetaSalida, e: EstadoSalida) {
        if (!ServicioSalida.tienePermiso(this)) {
            if (permisoNegado) abrirAjustes() else pedir()
            return
        }
        val puntos = c.leerPuntos()
        val ultimo = e.inicioMs + (puntos.lastOrNull()?.tMs ?: 0L)
        val nuevo = e.recuperar(ultimo, System.currentTimeMillis())
        c.guardarEstado(nuevo)
        SalidaCurso.actual = SalidaActiva(c, nuevo, puntos)
        ServicioSalida.arrancar(this)
        fase = Fase.Curso
    }

    private fun terminarRecuperada(c: CarpetaSalida, e: EstadoSalida) {
        val ultimo = e.inicioMs + (c.leerPuntos().lastOrNull()?.tMs ?: 0L)
        val fin = e.terminar(ultimo)
        c.guardarEstado(fin)
        fase = Fase.Resumen(datosDe(c, fin))
    }

    private fun terminar() {
        val s = SalidaCurso.actual ?: return
        val e = s.terminar()
        SalidaCurso.actual = null
        ServicioSalida.detener(this)
        fase = Fase.Resumen(datosDe(s.carpeta, e))
    }

    private fun guardar(d: DatosResumen) {
        val c = CarpetaSalida(File(CarpetaSalida.raiz(filesDir), d.id))
        val e = c.leerEstado() ?: return
        c.guardarEstado(e.copy(guardada = true))
        SubidaSalida.encolar(applicationContext, d.id)
        fase = Fase.Subida(d)
    }

    private fun descartar(id: String) {
        CarpetaSalida(File(CarpetaSalida.raiz(filesDir), id)).borrar()
        decidir()
    }

    private fun abrirBateria() {
        val f = fase
        fase = Fase.Bateria(f)
    }

    /** Solo si la persona toca el botón. Se usa la pantalla de ajustes (no pide permiso especial en Play). */
    private fun abrirAjustesBateria() {
        try {
            startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
        } catch (e: ActivityNotFoundException) {
            abrirAjustes()
        }
    }

    // ---------- Pantallas ----------

    @Composable
    private fun Contenido() {
        LaunchedEffect(fase) { sincronizarEscucha() }
        when (val f = fase) {
            // Layout D: the map fills the whole screen and the cards float over it (edge to edge).
            Fase.Listo -> Box(Modifier.fillMaxSize().background(Fondo)) { PantallaListo() }
            Fase.Curso -> Box(Modifier.fillMaxSize().background(Fondo)) { PantallaCurso() }
            else -> Column(Modifier.fillMaxSize().background(Fondo).systemBarsPadding().padding(horizontal = 24.dp)) {
                TextButton(onClick = { irAApp() }) {
                    Text(stringResource(R.string.salida_ir_app), color = Tinta2, fontSize = 14.sp)
                }
                when (f) {
                    is Fase.Bateria -> PantallaBateria(f)
                    is Fase.Recuperar -> PantallaRecuperar(f)
                    is Fase.Resumen -> PantallaResumen(f.datos)
                    is Fase.Subida -> PantallaSubida(f.datos)
                    else -> Unit
                }
            }
        }
    }

    @Composable
    private fun PantallaBateria(f: Fase.Bateria) = Centrado {
        Titulo(stringResource(R.string.salida_bateria_titulo))
        Parrafo(stringResource(R.string.salida_bateria_texto))
        Spacer(Modifier.height(16.dp))
        Lleno(stringResource(R.string.salida_bateria_abrir)) { abrirAjustesBateria() }
        Spacer(Modifier.height(8.dp))
        Contorno(stringResource(R.string.salida_bateria_entendido)) { fase = f.volver }
    }

    @Composable
    private fun PantallaRecuperar(f: Fase.Recuperar) = Centrado {
        Titulo(stringResource(R.string.salida_recuperar_titulo))
        Parrafo(stringResource(R.string.salida_recuperar_texto))
        Spacer(Modifier.height(16.dp))
        Lleno(stringResource(R.string.salida_recuperar_seguir)) { seguirRecuperada(f.carpeta, f.estado) }
        Spacer(Modifier.height(8.dp))
        Contorno(stringResource(R.string.salida_terminar)) { terminarRecuperada(f.carpeta, f.estado) }
    }

    @Composable
    private fun PantallaCurso() {
        val salida = SalidaCurso.actual
        if (salida == null) {
            LaunchedEffect(Unit) { decidir() }
            return
        }
        val vista by salida.vista.collectAsState()
        var ahora by remember { mutableLongStateOf(System.currentTimeMillis()) }
        var confirmar by remember { mutableStateOf(false) }
        LaunchedEffect(Unit) {
            while (true) {
                ahora = System.currentTimeMillis()
                delay(1_000)
            }
        }
        val trazo = remember(vista.version) { salida.trazo() }
        val huecos = remember(vista.version) { salida.huecos() }
        val pausado = vista.estado.pausado
        val ahoraSalida = salida.snapshot(ahora)
        val marcha = Marcha.de(ahoraSalida.gait)
        val unidad = DistanceUnit.KM // the web will decide the unit later (like language); only KM is wired today
        var avisoKm by remember { mutableStateOf<Split?>(null) }
        val kmNuevo = vista.ultimoKm
        LaunchedEffect(kmNuevo?.number) {
            if (kmNuevo != null) {
                avisoKm = kmNuevo
                delay(4_000)
                avisoKm = null
            }
        }
        MonitoEleccion(marcha, trazo) { monito ->
            Box(Modifier.fillMaxSize()) {
                DibujoCaminito(
                    trazo, Modifier.fillMaxSize(), vivo = true,
                    marcha = marcha, monito = monito, huecos = huecos, pantallaCompleta = true, conAjuste = true,
                )
                val (colorGps, textoGps) = estadoGps(ahoraSalida.gpsStatus)
                TarjetaSalida(
                    colorGps, stringResource(if (pausado) R.string.salida_en_pausa else textoGps),
                    stringResource(if (marcha == Marcha.CORRE) R.string.salida_tipo_corrida else R.string.salida_tipo_caminata),
                    FormatoSalida.tiempo(vista.estado.tiempoActivoMs(ahora)),
                    FormatoSalida.distancia(vista.distanciaM, unidad), FormatoSalida.unidadDistancia(unidad),
                    FormatoSalida.ritmoOVacio(ahoraSalida.currentPaceSKm, unidad), FormatoSalida.unidadRitmo(unidad),
                    Modifier.align(Alignment.TopCenter),
                ) {
                    Text(
                        stringResource(
                            R.string.salida_promedio_fila,
                            FormatoSalida.ritmoOVacio(vista.ritmoPromSKm, unidad), FormatoSalida.unidadRitmo(unidad),
                        ),
                        color = Tinta2, fontSize = 14.sp, maxLines = 1, softWrap = false,
                    )
                    Spacer(Modifier.weight(1f))
                    avisoKm?.let {
                        Text(
                            stringResource(R.string.salida_km_fila, it.number, FormatoSalida.parcialKm(it.ms, unidad)),
                            color = Acento, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, softWrap = false,
                        )
                    }
                }
                ControlesSalida(
                    pausado = pausado, listo = false,
                    alPrincipal = { if (pausado) salida.seguir() else salida.pausar() },
                    alTerminar = { confirmar = true },
                    modifier = Modifier.align(Alignment.BottomCenter),
                )
            }
        }
        if (confirmar) {
            AlertDialog(
                onDismissRequest = { confirmar = false },
                title = { Text(stringResource(R.string.salida_confirma_titulo)) },
                confirmButton = {
                    TextButton(onClick = { confirmar = false; terminar() }) {
                        Text(stringResource(R.string.salida_terminar), color = Acento)
                    }
                },
                dismissButton = {
                    TextButton(onClick = { confirmar = false }) {
                        Text(stringResource(R.string.salida_cancelar), color = Tinta2)
                    }
                },
                containerColor = Superficie, titleContentColor = Tinta,
            )
        }
    }

    /**
     * Ready state: the live layout (clock at 0:00, 0.0 km, map centered on the current fix, monito) with a start button
     * where the live controls go. Location updates here only warm up the GPS; nothing is recorded until ▶.
     * Every note has a fixed slot, so the layout never changes height.
     */
    @Composable
    private fun PantallaListo() {
        var ahora by remember { mutableLongStateOf(System.currentTimeMillis()) }
        LaunchedEffect(Unit) {
            while (true) {
                ahora = System.currentTimeMillis()
                delay(1_000)
            }
        }
        val fix = fixListo
        val trazo = remember(fix) { listOfNotNull(fix?.punto) }
        val senal = OutingEngine.gpsStatus(fix?.punto?.precision, fix?.let { ahora - it.tomadoMs }, remember { GpsRulesStore(this@SalidaActivity).current() })
        MonitoEleccion(Marcha.QUIETO, trazo) { monito ->
            Box(Modifier.fillMaxSize()) {
                // Centrar sits to the left of the battery button (36 dp + 8 dp gap), or of the wider permission pill.
                DibujoCaminito(
                    trazo, Modifier.fillMaxSize(), vivo = true, marcha = Marcha.QUIETO, monito = monito, pantallaCompleta = true,
                    centrarDesplazaDp = if (conPermiso) 44 else 160,
                )
                val buscando = conPermiso && senal != GpsStatus.GOOD
                val (colorGps, textoGps) = estadoGps(senal)
                TarjetaSalida(
                    colorGps, stringResource(if (buscando) R.string.salida_buscando_gps else textoGps),
                    stringResource(R.string.salida_tipo_caminata),
                    FormatoSalida.tiempo(0L), FormatoSalida.distancia(0.0), FormatoSalida.unidadDistancia(),
                    FormatoSalida.ritmoOVacio(null), FormatoSalida.unidadRitmo(),
                    Modifier.align(Alignment.TopCenter),
                ) {
                    // One fixed slot: the most important note wins.
                    when {
                        !conPermiso -> Text(stringResource(R.string.salida_listo_sin_permiso), color = Aviso, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        sinNotificaciones -> Text(stringResource(R.string.salida_notif_negada), color = Tinta2, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        senal != GpsStatus.GOOD -> Text(stringResource(R.string.salida_espera_luz), color = Tinta2, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                // Battery link as a round icon under the card; without the location permission, the essential text pill instead.
                Box(Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(top = BAJO_TARJETA_DP.dp, end = 12.dp)) {
                    if (conPermiso) {
                        val desc = stringResource(R.string.salida_bateria_link)
                        Box(
                            Modifier.size(36.dp).shadow(6.dp, CircleShape).background(Flota, CircleShape).clip(CircleShape)
                                .semantics { contentDescription = desc; role = Role.Button }
                                .clickable { abrirBateria() },
                            contentAlignment = Alignment.Center,
                        ) { IconoSalida(Glifo.BATERIA, Tinta2, 18.dp) }
                    } else {
                        Box(
                            Modifier.height(36.dp).shadow(6.dp, RoundedCornerShape(18.dp)).background(Flota, RoundedCornerShape(18.dp))
                                .clip(RoundedCornerShape(18.dp)).clickable { if (permisoNegado) abrirAjustes() else pedir() }
                                .padding(horizontal = 14.dp),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                stringResource(if (permisoNegado) R.string.salida_ir_ajustes else R.string.salida_dar_permiso),
                                color = Acento, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1,
                            )
                        }
                    }
                }
                ControlesSalida(
                    pausado = false, listo = true, alPrincipal = { empezar() }, alTerminar = {},
                    modifier = Modifier.align(Alignment.BottomCenter),
                )
            }
        }
    }

    /** Local monito overlay (S4) state plus the zone picker dialog; [contenido] gets the monito view (null = native monito). */
    @Composable
    private fun MonitoEleccion(marcha: Marcha, trazo: List<PuntoGps>, contenido: @Composable (MonitoVista?) -> Unit) {
        val carpetaMonito = remember { MonitoPaquete.carpeta(applicationContext) }
        val recarga by MonitoPaquete.version.collectAsState()
        val datosMonito = remember(recarga) { if (carpetaMonito.listo()) carpetaMonito.datos() else null }
        val prefsMonito = remember { getSharedPreferences("monito", Context.MODE_PRIVATE) }
        var zonaGuardada by remember { mutableStateOf(prefsMonito.getString("zona", null)) }
        var overlayListo by remember(recarga) { mutableStateOf(false) }
        var eligiendo by remember { mutableStateOf(false) }
        val mira = remember { intArrayOf(1) }.also { it[0] = Lados.de(Caminito.aMetros(Caminito.suavizar(trazo)), it[0]) }[0]
        val monito = datosMonito?.let { d ->
            MonitoVista(
                carpetaMonito, recarga, EstadoMonito(ReglasMonito.zonaElegida(zonaGuardada, d), ReglasMonito.pose(marcha), ReglasMonito.lado(mira)),
                overlayListo, { overlayListo = it }, if (ReglasMonito.hayQueElegir(d)) ({ eligiendo = true }) else null,
            )
        }
        contenido(monito)
        if (eligiendo && datosMonito != null) {
            val actual = ReglasMonito.zonaElegida(zonaGuardada, datosMonito)
            AlertDialog(
                onDismissRequest = { eligiendo = false },
                title = { Text(stringResource(R.string.monito_zona_titulo)) },
                text = {
                    Column {
                        for (z in datosMonito.zonas) {
                            TextButton(onClick = {
                                zonaGuardada = z.id
                                prefsMonito.edit().putString("zona", z.id).apply()
                                eligiendo = false
                            }) {
                                Text(
                                    (if (z.id == actual) "✓ " else "") + z.nombre,
                                    color = if (z.id == actual) Acento else Tinta2,
                                    fontWeight = if (z.id == actual) FontWeight.SemiBold else FontWeight.Normal,
                                )
                            }
                        }
                    }
                },
                confirmButton = {
                    TextButton(onClick = { eligiendo = false }) { Text(stringResource(R.string.salida_cerrar), color = Tinta2) }
                },
                containerColor = Superficie, titleContentColor = Tinta,
            )
        }
    }

    private fun estadoGps(senal: GpsStatus): Pair<Color, Int> = when (senal) {
        GpsStatus.GOOD -> Color(0xFF0CA30C) to R.string.salida_gps_bueno
        GpsStatus.WEAK -> Color(0xFFFAB219) to R.string.salida_gps_debil
        GpsStatus.NONE -> Color(0xFFD03B3B) to R.string.salida_gps_sin_senal
    }

    /**
     * Layout D top card (fixed height [TARJETA_DP], translucent): GPS light + status and activity type, the three numbers
     * (time | distance | pace) and a 20 dp slot for [fila3]. Shared by the ready and live screens so nothing jumps on start.
     */
    @Composable
    private fun TarjetaSalida(
        colorGps: Color, estado: String, tipo: String,
        tiempo: String, distancia: String, unidadDist: String, ritmo: String, unidadRitmo: String,
        modifier: Modifier, fila3: @Composable RowScope.() -> Unit,
    ) {
        val forma = RoundedCornerShape(18.dp)
        Column(
            modifier.statusBarsPadding().padding(top = 16.dp, start = 12.dp, end = 12.dp).fillMaxWidth().height(TARJETA_DP.dp)
                .shadow(6.dp, forma).background(Flota, forma).padding(horizontal = 14.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(Modifier.fillMaxWidth().height(20.dp), verticalAlignment = Alignment.CenterVertically) {
                Canvas(Modifier.size(8.dp)) { drawCircle(colorGps) }
                Spacer(Modifier.width(6.dp))
                Text(estado, color = Tinta2, fontSize = 13.sp, maxLines = 1, softWrap = false, fontWeight = FontWeight.Medium)
                Spacer(Modifier.weight(1f))
                Text(tipo, color = Tinta2, fontSize = 13.sp, maxLines = 1, softWrap = false)
            }
            Row(Modifier.fillMaxWidth().height(54.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Cifra(stringResource(R.string.salida_label_tiempo), tiempo, "", Alignment.Start, Modifier.weight(1f))
                Cifra(stringResource(R.string.salida_label_distancia), distancia, unidadDist, Alignment.CenterHorizontally, Modifier.weight(1f))
                Cifra(stringResource(R.string.salida_label_ritmo), ritmo, unidadRitmo, Alignment.End, Modifier.weight(1f))
            }
            Row(Modifier.fillMaxWidth().height(20.dp), verticalAlignment = Alignment.CenterVertically, content = fila3)
        }
    }

    /** One number of the card: 12 sp label over a 36 dp value row; the value shrinks (never wraps) when it is long. */
    @Composable
    private fun Cifra(etiqueta: String, valor: String, unidad: String, alinea: Alignment.Horizontal, modifier: Modifier) {
        val tam = if (valor.length <= 6) 30.sp else 24.sp
        Column(modifier, horizontalAlignment = alinea, verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(etiqueta, color = Tinta2, fontSize = 12.sp, maxLines = 1, softWrap = false, modifier = Modifier.height(16.dp))
            Row(Modifier.height(36.dp), verticalAlignment = Alignment.Bottom) {
                Text(
                    valor, color = Tinta, fontSize = tam, lineHeight = 36.sp, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false,
                    style = androidx.compose.ui.text.TextStyle(fontFeatureSettings = "tnum"),
                )
                if (unidad.isNotEmpty()) {
                    Text(" $unidad", color = Tinta2, fontSize = 14.sp, maxLines = 1, softWrap = false, modifier = Modifier.padding(bottom = 6.dp))
                }
            }
        }
    }

    /**
     * Layout D bottom controls (no card): a 76 dp accent round button with a pill label under it. Ready: Start.
     * Live: Pause; while paused, Resume with a 60 dp Finish button to its left (a spacer on the right keeps Resume centered).
     */
    @Composable
    private fun ControlesSalida(pausado: Boolean, listo: Boolean, alPrincipal: () -> Unit, alTerminar: () -> Unit, modifier: Modifier) {
        Row(
            modifier.fillMaxWidth().navigationBarsPadding().padding(bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(28.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.Top,
        ) {
            if (pausado) BotonRedondo(60.dp, stringResource(R.string.salida_terminar), Glifo.ALTO, false, alTerminar)
            BotonRedondo(
                76.dp,
                stringResource(if (listo) R.string.salida_empezar else if (pausado) R.string.salida_seguir else R.string.salida_pausa),
                if (!pausado && !listo) Glifo.PAUSA else Glifo.JUGAR, true, alPrincipal,
            )
            if (pausado) Spacer(Modifier.width(60.dp))
        }
    }

    @Composable
    private fun BotonRedondo(tam: Dp, etiqueta: String, glifo: Glifo, acento: Boolean, alTocar: () -> Unit) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
            // The 60 dp button gets 8 dp above and below so its label lines up with the 76 dp one.
            val aire = (76.dp - tam) / 2
            Box(
                Modifier.padding(vertical = aire).size(tam).shadow(6.dp, CircleShape)
                    .background(if (acento) Acento else Flota, CircleShape).clip(CircleShape)
                    .semantics { contentDescription = etiqueta; role = Role.Button }
                    .clickable(onClick = alTocar),
                contentAlignment = Alignment.Center,
            ) { IconoSalida(glifo, if (acento) Paleta.sobreAcento else Tinta, tam * 0.4f) }
            Box(Modifier.height(18.dp).background(Flota, RoundedCornerShape(9.dp)).padding(horizontal = 8.dp), contentAlignment = Alignment.Center) {
                Text(etiqueta, color = Tinta, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, softWrap = false)
            }
        }
    }

    @Composable
    private fun PantallaResumen(d: DatosResumen) {
        var descartando by remember { mutableStateOf(false) }
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            Spacer(Modifier.height(24.dp))
            Titulo(stringResource(R.string.salida_resumen_titulo))
            NumerosResumen(d.distanciaM, d.duracionMs, d.ritmoPromSKm, d.ritmoPromSKm, d.ultimoKm)
            Spacer(Modifier.height(12.dp))
            DibujoCaminito(d.trazo, Modifier.weight(1f).fillMaxWidth(), huecos = d.huecos)
            LeyendaRitmo()
            Spacer(Modifier.height(12.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Contorno(stringResource(R.string.salida_descartar), Modifier.weight(1f)) { descartando = true }
                Lleno(stringResource(R.string.salida_guardar), Modifier.weight(1f)) { guardar(d) }
            }
            Spacer(Modifier.height(12.dp))
        }
        if (descartando) {
            AlertDialog(
                onDismissRequest = { descartando = false },
                title = { Text(stringResource(R.string.salida_descartar_titulo)) },
                text = { Text(stringResource(R.string.salida_descartar_texto)) },
                confirmButton = {
                    TextButton(onClick = { descartando = false; descartar(d.id) }) {
                        Text(stringResource(R.string.salida_descartar), color = Aviso)
                    }
                },
                dismissButton = {
                    TextButton(onClick = { descartando = false }) {
                        Text(stringResource(R.string.salida_cancelar), color = Tinta2)
                    }
                },
                containerColor = Superficie, titleContentColor = Tinta, textContentColor = Tinta2,
            )
        }
    }

    @Composable
    private fun PantallaSubida(d: DatosResumen) {
        val ctx = applicationContext
        val scope = rememberCoroutineScope()
        var servidor by remember { mutableStateOf<SalidaServidor?>(null) }
        var tipo by remember { mutableStateOf<String?>(null) }
        var falloCambio by remember { mutableStateOf(false) }
        // Upload state shown under the numbers: null = fine, "retrying" = tried and will retry, "failed" = gave up (retry button).
        var fallo by remember { mutableStateOf<String?>(null) }
        LaunchedEffect(d.id) {
            WorkManager.getInstance(ctx).getWorkInfosForUniqueWorkFlow(SubidaSalida.nombre(d.id)).collect { lista ->
                val w = lista.lastOrNull()
                fallo = when {
                    w == null -> null
                    w.state == WorkInfo.State.FAILED -> "failed"
                    w.state == WorkInfo.State.ENQUEUED && w.runAttemptCount > 0 -> "retrying"
                    else -> null
                }
                val ok = lista.firstOrNull { it.state == WorkInfo.State.SUCCEEDED }
                if (ok != null && servidor == null) {
                    servidor = SubidaSalida.servidorDe(ok.outputData)
                    tipo = servidor?.tipo
                }
            }
        }
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            Spacer(Modifier.height(24.dp))
            Titulo(stringResource(R.string.salida_resumen_titulo))
            val s = servidor
            if (s == null) {
                NumerosResumen(d.distanciaM, d.duracionMs, d.ritmoPromSKm, d.ritmoPromSKm, d.ultimoKm)
                // Fixed-height slot: the status text and the retry button never change the layout height.
                Row(Modifier.height(48.dp), verticalAlignment = Alignment.CenterVertically) {
                    when (fallo) {
                        "failed" -> {
                            Text(stringResource(R.string.salida_subida_fallo), color = Aviso, fontSize = 14.sp)
                            // Same outing id: the server saves it once, so retrying never duplicates.
                            TextButton(onClick = { SubidaSalida.encolar(ctx, d.id) }) {
                                Text(stringResource(R.string.salida_reintentar), color = Acento, fontSize = 14.sp)
                            }
                        }
                        "retrying" -> Text(stringResource(R.string.salida_subida_reintentando), color = Aviso, fontSize = 14.sp)
                        else -> Text(stringResource(R.string.salida_por_subir), color = Acento, fontSize = 14.sp)
                    }
                }
            } else {
                NumerosResumen(
                    s.distanciaM, (s.movimientoS * 1000).toLong().takeIf { it > 0 } ?: (s.duracionS * 1000).toLong(),
                    s.ritmoSKm, s.ritmoSKm, d.ultimoKm,
                )
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        stringResource(if (tipo == "correr") R.string.salida_tipo_corrida else R.string.salida_tipo_caminata),
                        color = Tinta, fontSize = 20.sp, fontWeight = FontWeight.SemiBold,
                    )
                    TextButton(onClick = {
                        val nuevo = if (tipo == "correr") "caminar" else "correr"
                        scope.launch {
                            val r = withContext(Dispatchers.IO) { apiConSesion()?.cambiarTipo(d.id, nuevo) }
                            if (r is Resultado.Ok) { tipo = nuevo; falloCambio = false } else falloCambio = true
                        }
                    }) { Text(stringResource(R.string.salida_cambiar), color = Tinta2, fontSize = 13.sp) }
                }
                if (falloCambio) Text(stringResource(R.string.salida_cambiar_error), color = Aviso, fontSize = 13.sp)
            }
            Spacer(Modifier.height(12.dp))
            DibujoCaminito(d.trazo, Modifier.weight(1f).fillMaxWidth(), huecos = d.huecos)
            LeyendaRitmo()
            Spacer(Modifier.height(12.dp))
            Lleno(stringResource(R.string.salida_cerrar)) { finish() }
            Spacer(Modifier.height(12.dp))
        }
    }

    private fun apiConSesion(): ApiApp? {
        val sesion = AlmacenSesion(applicationContext).leer() ?: return null
        return ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), sesion))
    }

    // ---------- Piezas ----------

    /**
     * Summary numbers in the live card style: time | distance | pace (average of the whole outing) over a fixed 20 dp row
     * with the average and the last km. Fixed height: a missing value shows the dash placeholder, never collapses.
     */
    @Composable
    private fun NumerosResumen(distanciaM: Double, duracionMs: Long, ritmoSKm: Double?, promedioSKm: Double?, ultimoKm: Split?) {
        val unidad = DistanceUnit.KM // same wiring as the live screen
        Column(Modifier.fillMaxWidth().padding(horizontal = 26.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth().height(54.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Cifra(stringResource(R.string.salida_label_tiempo), FormatoSalida.tiempo(duracionMs), "", Alignment.Start, Modifier.weight(1f))
                Cifra(
                    stringResource(R.string.salida_label_distancia), FormatoSalida.distancia(distanciaM, unidad),
                    FormatoSalida.unidadDistancia(unidad), Alignment.CenterHorizontally, Modifier.weight(1f),
                )
                Cifra(
                    stringResource(R.string.salida_label_ritmo), FormatoSalida.ritmoOVacio(ritmoSKm, unidad),
                    FormatoSalida.unidadRitmo(unidad), Alignment.End, Modifier.weight(1f),
                )
            }
            Row(Modifier.fillMaxWidth().height(20.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    stringResource(R.string.salida_promedio_fila, FormatoSalida.ritmoOVacio(promedioSKm, unidad), FormatoSalida.unidadRitmo(unidad)),
                    color = Tinta2, fontSize = 14.sp, maxLines = 1, softWrap = false,
                )
                Spacer(Modifier.weight(1f))
                ultimoKm?.let {
                    Text(
                        stringResource(R.string.salida_km_fila, it.number, FormatoSalida.parcialKm(it.ms, unidad)),
                        color = Acento, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, softWrap = false,
                    )
                }
            }
        }
    }

    /** Small «slow -> fast» legend for the pace-colored route (fixed height). */
    @Composable
    private fun LeyendaRitmo() {
        val degradado = remember {
            Brush.horizontalGradient(listOf(Color(MapaSalida.COLOR_LENTO), Color(MapaSalida.COLOR_MEDIO), Color(MapaSalida.COLOR_RAPIDO)))
        }
        Row(Modifier.fillMaxWidth().height(24.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.salida_leyenda_lento), color = Tinta2, fontSize = 12.sp)
            Spacer(Modifier.width(8.dp))
            Box(Modifier.width(96.dp).height(6.dp).background(degradado, RoundedCornerShape(3.dp)))
            Spacer(Modifier.width(8.dp))
            Text(stringResource(R.string.salida_leyenda_rapido), color = Tinta2, fontSize = 12.sp)
        }
    }

    /**
     * `vivo`: el cuadro sube por escalones (animado ~300 ms), solo se aleja y se recentra al pasar el 80 %.
     * Si no, la ruta completa ajustada (mínimo 500 m).
     */
    @Composable
    private fun DibujoCaminito(
        puntos: List<PuntoGps>, modifier: Modifier, vivo: Boolean = false, marcha: Marcha = Marcha.QUIETO,
        monito: MonitoVista? = null, huecos: Set<Long> = emptySet(),
        pantallaCompleta: Boolean = false, conAjuste: Boolean = false, centrarDesplazaDp: Int = 0,
    ) {
        val densidad = LocalDensity.current
        val margen = with(densidad) { 20.dp.toPx() }
        var tam by remember { mutableStateOf(IntSize.Zero) }
        // Layout D: the map covers the whole screen; the route is framed in the band left free by the cards.
        val barraAbajo = if (pantallaCompleta) WindowInsets.navigationBars.getBottom(densidad) else 0
        val reservaArriba = if (pantallaCompleta) WindowInsets.statusBars.getTop(densidad) + with(densidad) { RESERVA_ARRIBA_DP.dp.toPx() } else 0f
        val reservaAbajo = if (pantallaCompleta) barraAbajo + with(densidad) { RESERVA_ABAJO_DP.dp.toPx() } else 0f
        val altoLibre = (tam.height - reservaArriba - reservaAbajo).coerceAtLeast(1f)
        // "Fit the whole route" (live): frame everything instead of following the runner, until Center.
        var ajusteTodo by remember { mutableStateOf(false) }
        val encuadreVivo = remember { EncuadreVivo() }
        val suave = remember(puntos) { Caminito.suavizar(puntos) }
        val m = remember(suave) { Caminito.aMetros(suave) }
        val niveles = remember(suave, huecos) { MapaSalida.niveles(suave, huecos) }
        // Reused between frames: one path per color level plus one for the gaps (no per-frame allocation of paths).
        val caminos = remember { Array(MapaSalida.NIVELES + 1) { Path() } }
        val ultimoFin = remember { IntArray(MapaSalida.NIVELES + 1) }
        val pincel = remember { Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Tinta2.toArgb(); typeface = Typeface.DEFAULT_BOLD } }
        val libreX = (tam.width - 2 * margen).toDouble().coerceAtLeast(1.0)
        val libreY = (altoLibre - 2 * margen).toDouble().coerceAtLeast(1.0)
        val auto = if (vivo && ajusteTodo && tam != IntSize.Zero) Caminito.ajustar(m, libreX, libreY)
        else if (vivo && tam == IntSize.Zero) encuadreVivo.actual
        else if (vivo) encuadreVivo.actualizar(m, libreX, libreY)
        else Caminito.ajustar(m, libreX, libreY)
        // Pinch zoom + pan on top of the auto framing (ZoomMapa / VistaMapa); z == 1 without pan is the auto framing.
        // Live: auto follows the runner; once the person pans, the centre stays where they left it until «Center».
        var vista by remember { mutableStateOf(VistaMapa.AUTO) }
        val gesto = remember { mutableStateOf(false) }
        val zMax = ZoomMapa.zoomMax(auto.ladoM, libreX, libreY, tam.width.toDouble())
        val z = vista.zoom.coerceIn(ZoomMapa.ZOOM_MIN, max(1.0, zMax))
        val ladoObjetivo = ZoomMapa.lado(auto.ladoM, z, zMax)
        val pxPorM = min(libreX, libreY) / ladoObjetivo
        val seguir = if (vivo && !vista.conPan && z != 1.0) m.lastOrNull() else null
        var cxObj = vista.panX ?: seguir?.x ?: auto.cx
        var cyObj = vista.panY ?: seguir?.y ?: auto.cy
        if (vista.conPan && m.isNotEmpty()) {
            cxObj = ZoomMapa.limitarCentro(cxObj, m.minOf { it.x }, m.maxOf { it.x }, tam.width / 2.0 / pxPorM)
            cyObj = ZoomMapa.limitarCentro(cyObj, m.minOf { it.y }, m.maxOf { it.y }, altoLibre / 2.0 / pxPorM)
        }
        val objetivo = Encuadre(cxObj, cyObj, ladoObjetivo)
        val anim: androidx.compose.animation.core.AnimationSpec<Float> = if (gesto.value) androidx.compose.animation.core.snap() else tween(300)
        val cx by animateFloatAsState(objetivo.cx.toFloat(), anim, label = "cx")
        val cy by animateFloatAsState(objetivo.cy.toFloat(), anim, label = "cy")
        val lado by animateFloatAsState(objetivo.ladoM.toFloat(), anim, label = "lado")
        val lado0 = remember { intArrayOf(1) }
        val mira = Lados.de(m, lado0[0]).also { lado0[0] = it }
        val ctx = androidx.compose.ui.platform.LocalContext.current
        val reducido = remember { Settings.Global.getFloat(ctx.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
        val anima = vivo && marcha != Marcha.QUIETO && !reducido
        val paso = androidx.compose.animation.core.rememberInfiniteTransition(label = "paso").animateFloat(
            0f, (2 * Math.PI).toFloat(),
            androidx.compose.animation.core.infiniteRepeatable(
                tween(if (marcha == Marcha.CORRE) 560 else 1000, easing = androidx.compose.animation.core.LinearEasing),
            ),
            label = "fase",
        )
        val overlayListo = monito != null && monito.listo
        Box((if (pantallaCompleta) modifier else modifier.clip(RoundedCornerShape(16.dp))).background(Superficie)) {
        // Latest-state callbacks for the single gesture detector (its pointerInput block never restarts).
        val alGesto = rememberUpdatedState<(Double, Offset) -> Unit> { escala, pan ->
            vista = vista.gesto(escala, zMax, cxObj, cyObj, pan.x.toDouble(), pan.y.toDouble(), pxPorM)
        }
        val alFin = rememberUpdatedState<() -> Unit> { vista = vista.alTerminar(zMax) }
        val alDobleToque = rememberUpdatedState<() -> Unit> { vista = VistaMapa.AUTO }
        if (BuildConfig.HAS_MAPS_KEY && m.isNotEmpty() && tam != IntSize.Zero) {
            // Street map behind the canvas; same center and metres-per-dp as the canvas projection.
            val origen = suave.first()
            val libreMin = min(tam.width - 2 * margen, altoLibre - 2 * margen).coerceAtLeast(1f).toDouble()
            // The route centre sits (reservaArriba - reservaAbajo) / 2 px below the screen centre; the map's own centre is
            // another barraAbajo / 2 higher because of its bottom content padding (keeps the Google logo above the nav bar).
            val bajaPx = (reservaArriba - reservaAbajo) / 2.0 + barraAbajo / 2.0
            MapaFondo(
                MapCamera.latOf(origen.lat, cy.toDouble() + bajaPx * lado / libreMin),
                MapCamera.lonOf(origen.lat, origen.lon, cx.toDouble()),
                MapCamera.metersPerDp(libreMin / lado, densidad.density.toDouble()),
                Modifier.fillMaxSize(),
                bottomPad = with(densidad) { barraAbajo.toDp() },
            )
        }
        Canvas(
            Modifier.fillMaxSize().onSizeChanged { tam = it }
                .pointerInput(Unit) { detectarMapa(gesto, alGesto, alFin, alDobleToque) },
        ) {
            if (m.isEmpty()) return@Canvas
            val xy = Caminito.aPantalla(m, Encuadre(cx.toDouble(), cy.toDouble(), lado.toDouble()), size.width, size.height - reservaArriba - reservaAbajo, margen, reservaArriba)
            val trazoPx = 7.dp.toPx()
            val bordePx = 11.dp.toPx()
            caminos.forEach { it.rewind() }
            ultimoFin.fill(-1)
            for (i in niveles.indices) {
                val b = if (niveles[i] < 0) MapaSalida.NIVELES else niveles[i]
                val c = caminos[b]
                if (ultimoFin[b] != i) c.moveTo(xy[i].first, xy[i].second)
                c.lineTo(xy[i + 1].first, xy[i + 1].second)
                ultimoFin[b] = i + 1
            }
            clipRect {
                // Dark outline under the whole trail so GPS jitter between passes reads as one path.
                for (b in 0 until MapaSalida.NIVELES) {
                    drawPath(caminos[b], COLOR_BORDE_TRAZO, style = Stroke(width = bordePx, cap = StrokeCap.Round, join = StrokeJoin.Round))
                }
                for (b in 0 until MapaSalida.NIVELES) {
                    drawPath(caminos[b], Color(MapaSalida.colorNivel(b)), style = Stroke(width = trazoPx, cap = StrokeCap.Round, join = StrokeJoin.Round))
                }
                drawPath(
                    caminos[MapaSalida.NIVELES], Color(MapaSalida.COLOR_GAP),
                    style = Stroke(width = trazoPx * 0.75f, cap = StrokeCap.Butt, pathEffect = PathEffect.dashPathEffect(floatArrayOf(trazoPx * 2f, trazoPx * 2f))),
                )
                if (xy.size == 1) drawCircle(COLOR_BORDE_TRAZO, bordePx / 2f, Offset(xy[0].first, xy[0].second))
                if (xy.size == 1) drawCircle(Color(MapaSalida.colorNivel(MapaSalida.NIVELES / 2)), trazoPx / 2f, Offset(xy[0].first, xy[0].second))
                if (!vivo) {
                    val fin = xy.last()
                    drawCircle(Tinta, 6.dp.toPx(), Offset(fin.first, fin.second))
                }
            }
            // Scale bar, bottom-right above the nav bar (the Google logo sits bottom-left; Center / Show all sit elsewhere).
            val libre = min(size.width - 2 * margen, size.height - reservaArriba - reservaAbajo - 2 * margen).coerceAtLeast(1f)
            MapaSalida.escala(libre.toDouble() / lado, size.width.toDouble())?.let { b ->
                val x1 = size.width - 12.dp.toPx(); val y = size.height - barraAbajo - 14.dp.toPx(); val x0 = x1 - b.px.toFloat()
                val w = 2.dp.toPx(); val tick = 5.dp.toPx()
                drawLine(Tinta2, Offset(x0, y), Offset(x1, y), w)
                drawLine(Tinta2, Offset(x0, y - tick), Offset(x0, y), w)
                drawLine(Tinta2, Offset(x1, y - tick), Offset(x1, y), w)
                pincel.textSize = 11.sp.toPx()
                drawContext.canvas.nativeCanvas.drawText(b.etiqueta, x0, y - tick - 3.dp.toPx(), pincel)
            }
            if (vivo && !overlayListo) {   // native faceless monito: fallback until the local package page is loaded
                val fin = xy.last()
                val fase = if (anima) paso.value.toDouble() else 0.0
                dibujarMonito(PoseMonito.de(marcha, fase), Offset(fin.first, fin.second), 44.dp.toPx() / PoseMonito.ALTO, mira)
            }
        }
        // «Center» (live) / «Show all» (summary): fixed slot, always laid out, only drawn once the view is not the auto one.
        val centrar = vivo && (!vista.esAuto || ajusteTodo)
        val ranura = if (pantallaCompleta) Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(top = BAJO_TARJETA_DP.dp, end = (12 + centrarDesplazaDp).dp)
        else Modifier.align(Alignment.TopEnd).padding(8.dp)
        Box(ranura.width(if (vivo) 88.dp else 128.dp).height(32.dp), contentAlignment = Alignment.CenterEnd) {
            if (centrar || (!vivo && !vista.esAuto)) {
                TextButton(
                    onClick = { vista = VistaMapa.AUTO; ajusteTodo = false },
                    Modifier.fillMaxSize().then(if (pantallaCompleta) Modifier.background(Flota, RoundedCornerShape(16.dp)) else Modifier),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 8.dp),
                ) {
                    Text(stringResource(if (vivo) R.string.salida_centrar else R.string.salida_ver_todo), color = Tinta2, fontSize = 12.sp)
                }
            }
        }
        if (conAjuste) {
            // Round «fit the whole route» button, at the height of the big control button, bottom-right.
            val desc = stringResource(R.string.salida_ver_todo)
            Box(
                Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(end = 14.dp, bottom = 80.dp).size(44.dp)
                    .shadow(6.dp, CircleShape).background(Flota, CircleShape).clip(CircleShape)
                    .semantics { contentDescription = desc; role = Role.Button }
                    .clickable { vista = VistaMapa.AUTO; ajusteTodo = true },
                contentAlignment = Alignment.Center,
            ) { IconoSalida(Glifo.AJUSTAR, Tinta, 22.dp) }
        }
        if (monito != null && vivo && m.isNotEmpty() && tam != IntSize.Zero) {
            val fin = Caminito.aPantalla(m, Encuadre(cx.toDouble(), cy.toDouble(), lado.toDouble()), tam.width.toFloat(), altoLibre, margen, reservaArriba).last()
            val lado64 = with(densidad) { MONITO_DP.dp.roundToPx() }
            // The feet sit at 91 % of the page height (viewBox -80..8, feet at y = 0); centered on the position.
            val dx = (fin.first - lado64 / 2f).toInt()
            val dy = (fin.second - lado64 * 0.91f).toInt()
            Box(Modifier.offset { IntOffset(dx, dy) }.size(MONITO_DP.dp)) {
                MonitoSuperpuesto(monito.carpeta, monito.recarga, monito.estado, monito.listo, monito.alListo, Modifier.fillMaxSize())
                if (monito.alTocar != null) Box(Modifier.fillMaxSize().clickable { monito.alTocar.invoke() })
            }
        }
        }
    }

    /** El monito de la web, simplificado: trazos redondeados con borde blanco; `mira` +1 derecha, -1 izquierda. */
    private fun DrawScope.dibujarMonito(pose: Pose, pies: Offset, e: Float, mira: Int) {
        val halo = Color.White
        fun o(p: P2) = Offset(pies.x + p.x * mira * e, pies.y + p.y * e)
        fun trazo(a: P2, b: P2, ancho: Float, color: Color) {
            drawLine(halo, o(a), o(b), (ancho + 4.8f) * e, StrokeCap.Round)
            drawLine(color, o(a), o(b), ancho * e, StrokeCap.Round)
        }
        fun lado(i: Int, pierna: Color, brazo: Color, soloAtras: Boolean) {
            trazo(pose.cadera, pose.rodillas[i], 7f, pierna)
            trazo(pose.rodillas[i], pose.pies[i], 5.5f, pierna)
            drawCircle(Tenis, 3.2f * e, o(pose.pies[i]))
            if (!soloAtras) return
            trazo(pose.hombro, pose.codos[i], 5f, brazo)
            trazo(pose.codos[i], pose.manos[i], 5f, brazo)
        }
        lado(1, MonoAtras, MonoAtras, true)
        trazo(pose.cadera, pose.hombro, 12f, Acento)
        lado(0, MonoRopa, MonoRopa, true)
        val c = o(pose.cabeza)
        val r = PoseMonito.CABEZA_R * e
        drawCircle(halo, r + 2.4f * e, c)
        drawCircle(Acento, r, c)
        drawLine(halo, Offset(c.x - r * 0.93f, c.y - r * 0.3f), Offset(c.x + r * 0.93f, c.y - r * 0.3f), r * 0.22f, StrokeCap.Round)
    }

    @Composable
    private fun Centrado(contenido: @Composable () -> Unit) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) { contenido() }
    }

    @Composable
    private fun Titulo(texto: String) {
        Text(texto, color = Tinta, fontSize = 24.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
        Spacer(Modifier.height(12.dp))
    }

    @Composable
    private fun Parrafo(texto: String) {
        Text(texto, color = Tinta2, fontSize = 15.sp, textAlign = TextAlign.Center)
        Spacer(Modifier.height(10.dp))
    }

    @Composable
    private fun Lleno(texto: String, modifier: Modifier = Modifier.fillMaxWidth(), alTocar: () -> Unit) {
        Button(
            onClick = alTocar,
            modifier = modifier.height(52.dp),
            colors = ButtonDefaults.buttonColors(containerColor = Acento, contentColor = Paleta.sobreAcento),
        ) { Text(texto, fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
    }

    @Composable
    private fun Contorno(texto: String, modifier: Modifier = Modifier.fillMaxWidth(), alTocar: () -> Unit) {
        OutlinedButton(
            onClick = alTocar,
            modifier = modifier.height(52.dp),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = Tinta),
        ) { Text(texto, fontSize = 16.sp) }
    }
}

/**
 * One detector for the whole map: pinch (accumulated freely, snapped to auto only when the fingers lift), one-finger
 * pan (after the touch slop) and double tap (back to auto). A single pointerInput so nothing eats the pinch.
 */
private suspend fun androidx.compose.ui.input.pointer.PointerInputScope.detectarMapa(
    gesto: androidx.compose.runtime.MutableState<Boolean>,
    alGesto: androidx.compose.runtime.State<(Double, Offset) -> Unit>,
    alFin: androidx.compose.runtime.State<() -> Unit>,
    alDobleToque: androidx.compose.runtime.State<() -> Unit>,
) {
    val holgura = viewConfiguration.touchSlop
    var ultimoToque = -1_000_000L
    var ultimaPos = Offset.Zero
    awaitEachGesture {
        val abajo = awaitFirstDown(requireUnconsumed = false)
        gesto.value = true
        var recorrido = Offset.Zero
        var moviendo = false
        var varios = false
        var ultimoMs = abajo.uptimeMillis
        do {
            val e = awaitPointerEvent()
            ultimoMs = e.changes.maxOf { it.uptimeMillis }
            if (e.changes.count { it.pressed } > 1) varios = true
            val escala = e.calculateZoom()
            val pan = e.calculatePan()
            if (!moviendo && !varios) {
                recorrido += pan
                if (recorrido.getDistance() > holgura) moviendo = true
            }
            if (moviendo || varios) {
                alGesto.value(escala.toDouble(), pan)
                e.changes.forEach { if (it.positionChanged()) it.consume() }
            }
        } while (e.changes.any { it.pressed })
        gesto.value = false
        if (moviendo || varios) {
            alFin.value()
        } else if (ultimoMs - abajo.uptimeMillis < 300) {
            if (abajo.uptimeMillis - ultimoToque < 300 && (abajo.position - ultimaPos).getDistance() < holgura * 6) {
                ultimoToque = -1_000_000L
                alDobleToque.value()
            } else {
                ultimoToque = ultimoMs
                ultimaPos = abajo.position
            }
        }
    }
}
