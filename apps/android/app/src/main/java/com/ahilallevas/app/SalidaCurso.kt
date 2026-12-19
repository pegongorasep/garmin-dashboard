package com.ahilallevas.app

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** Lo que la pantalla y la notificación leen de la salida en curso. */
data class VistaSalida(
    val estado: EstadoSalida,
    val distanciaM: Double,
    /** Recent pace in s/km at any speed (walking included); the screen decides when to show it. */
    val ritmoSKm: Double?,
    /** Sube con cada punto aceptado: la pantalla redibuja el caminito. */
    val version: Int,
    /** Ritmo reciente sin el corte de 9:00 (para saber si camina o corre). */
    val ritmoRealSKm: Double? = null,
    val ritmoPromSKm: Double? = null,
    /** Último km cumplido en esta sesión (no los de antes de recuperar la salida). */
    val ultimoKm: ParcialKm? = null,
    /** Reloj de pared del último punto que contó. */
    val ultimoMovMs: Long = 0L,
    /** Wall clock of the last GPS fix (any accuracy), 0 if none yet; with [ultimaPrecisionM] it drives the GPS light. */
    val ultimoFixMs: Long = 0L,
    val ultimaPrecisionM: Double = -1.0,
)

/** La salida en curso. Todo corre en el hilo principal (servicio y pantalla). */
class SalidaActiva(
    val carpeta: CarpetaSalida,
    estadoInicial: EstadoSalida,
    previos: List<PuntoGps>,
    private val reloj: () -> Long = System::currentTimeMillis,
) {
    var estado: EstadoSalida = estadoInicial
        private set
    val vivo: SalidaEnVivo = SalidaEnVivo.desdePuntos(previos, estadoInicial)
    private var version = 0
    private var kmsVistos = vivo.kms.size
    private var ultimoKm: ParcialKm? = null
    private var ultimoMovMs = 0L
    private var ultimoFixMs = 0L
    private var ultimaPrecisionM = -1.0
    private val _vista = MutableStateFlow(armar())
    val vista: StateFlow<VistaSalida> = _vista

    private fun armar() = VistaSalida(
        estado, vivo.distanciaM, vivo.ritmoReciente(), version,
        vivo.ritmoReciente(), vivo.ritmoPromedio(), ultimoKm, ultimoMovMs, ultimoFixMs, ultimaPrecisionM,
    )

    /** Punto del GPS (tMs relativo al inicio). Ignorado en pausa o si ya terminó. */
    fun punto(p: PuntoGps) {
        if (estado.terminada || p.tMs < 0) return
        ultimoFixMs = reloj()
        ultimaPrecisionM = p.precision
        if (estado.pausado) {
            _vista.value = armar()
            return
        }
        carpeta.agregarPunto(p)
        if (vivo.agregar(p)) {
            version++
            ultimoMovMs = reloj()
            if (vivo.kms.size > kmsVistos) {
                ultimoKm = vivo.kms.last()
                kmsVistos = vivo.kms.size
            }
        }
        _vista.value = armar()
    }

    fun pausar() = cambiar(estado.pausar(reloj()))

    fun seguir() {
        vivo.cortarTramo()
        cambiar(estado.seguir(reloj()))
    }

    fun terminar(): EstadoSalida {
        cambiar(estado.terminar(reloj()))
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
