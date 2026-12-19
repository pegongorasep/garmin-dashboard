package com.ahilallevas.app

import com.ahilallevas.app.outing.Fix
import com.ahilallevas.app.outing.OutingEngine
import com.ahilallevas.app.outing.OutingSnapshot
import com.ahilallevas.app.outing.PauseSpan
import com.ahilallevas.app.outing.Split
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** Lo que la pantalla y la notificación leen de la salida en curso. */
data class VistaSalida(
    val estado: EstadoSalida,
    val distanciaM: Double,
    /** Sube con cada punto aceptado: la pantalla redibuja el caminito. */
    val version: Int,
    val ritmoPromSKm: Double? = null,
    /** Último km cumplido en esta sesión (no los de antes de recuperar la salida). */
    val ultimoKm: Split? = null,
)

/** Glue between what the app saves on disk (`PuntoGps`, `EstadoSalida`) and the outing engine. */
object OutingAdapter {
    fun fixOf(p: PuntoGps): Fix = Fix(p.tMs, p.lat, p.lon, p.precision, p.alt)

    fun pointOf(f: Fix): PuntoGps = PuntoGps(f.tMs, f.lat, f.lon, f.accuracyM, f.altM)

    /** The pauses of the saved state, in time since the start of the outing. */
    fun pausesOf(estado: EstadoSalida): List<PauseSpan> =
        estado.pausas.map { PauseSpan(it.iniMs - estado.inicioMs, it.finMs?.let { end -> end - estado.inicioMs }) }

    /** The outing as it was saved: the same result live, after the app comes back and in the summary. */
    fun replay(puntos: List<PuntoGps>, estado: EstadoSalida): OutingEngine =
        OutingEngine.replay(puntos.map { fixOf(it) }, pausesOf(estado), estado.rules)

    fun distanceM(puntos: List<PuntoGps>, estado: EstadoSalida): Double = replay(puntos, estado).distanceM

    fun trail(puntos: List<PuntoGps>, estado: EstadoSalida): List<PuntoGps> =
        replay(puntos, estado).countedFixes().map { pointOf(it) }

    /** Times of the route points that follow a signal gap or a pause (the route is dashed up to them). */
    fun gaps(puntos: List<PuntoGps>, estado: EstadoSalida): Set<Long> = replay(puntos, estado).gapBeforeMs()
}

/** La salida en curso. Todo corre en el hilo principal (servicio y pantalla). */
class SalidaActiva(
    val carpeta: CarpetaSalida,
    estadoInicial: EstadoSalida,
    previos: List<PuntoGps>,
    private val reloj: () -> Long = System::currentTimeMillis,
) {
    var estado: EstadoSalida = estadoInicial
        private set
    private val engine: OutingEngine = OutingAdapter.replay(previos, estadoInicial)
    private var version = 0
    private val _vista = MutableStateFlow(armar())
    val vista: StateFlow<VistaSalida> = _vista

    private fun armar() = VistaSalida(estado, engine.distanceM, version, engine.avgPaceSKm(), engine.lastSplit)

    private fun relativo(ms: Long): Long = ms - estado.inicioMs

    /** What the screen shows at the wall-clock time `ahoraMs`. */
    fun snapshot(ahoraMs: Long): OutingSnapshot = engine.snapshot(relativo(ahoraMs))

    /** The fixes that counted, to draw the route. */
    fun trazo(): List<PuntoGps> = engine.countedFixes().map { OutingAdapter.pointOf(it) }

    /** Times of the route points that follow a signal gap or a pause (dashed). */
    fun huecos(): Set<Long> = engine.gapBeforeMs()

    /** Punto del GPS (tMs relativo al inicio). Ignorado en pausa (solo cuenta para la luz del GPS) o si ya terminó. */
    fun punto(p: PuntoGps) {
        if (estado.terminada || p.tMs < 0) return
        if (!estado.pausado) carpeta.agregarPunto(p)
        if (engine.add(OutingAdapter.fixOf(p), relativo(reloj()))) version++
        _vista.value = armar()
    }

    fun pausar() {
        val ahora = reloj()
        engine.pause(relativo(ahora))
        cambiar(estado.pausar(ahora))
    }

    fun seguir() {
        val ahora = reloj()
        engine.resume(relativo(ahora))
        cambiar(estado.seguir(ahora))
    }

    fun terminar(): EstadoSalida {
        val ahora = reloj()
        engine.finish(relativo(ahora))
        cambiar(estado.terminar(ahora))
        return estado
    }

    private fun cambiar(nuevo: EstadoSalida) {
        estado = nuevo
        carpeta.guardarEstado(nuevo)
        _vista.value = armar()
    }
}

object SalidaCurso {
    private val flujo = MutableStateFlow<SalidaActiva?>(null)

    /** Observable view of [actual] (the strip over the web observes it; no polling). */
    val enCurso: StateFlow<SalidaActiva?> = flujo

    var actual: SalidaActiva?
        get() = flujo.value
        set(v) { flujo.value = v }
}
