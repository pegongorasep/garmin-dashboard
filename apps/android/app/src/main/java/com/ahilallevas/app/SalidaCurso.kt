package com.ahilallevas.app

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** Lo que la pantalla y la notificación leen de la salida en curso. */
data class VistaSalida(
    val estado: EstadoSalida,
    val distanciaM: Double,
    val ritmoSKm: Double?,
    /** Sube con cada punto aceptado: la pantalla redibuja el caminito. */
    val version: Int,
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
    private val _vista = MutableStateFlow(armar())
    val vista: StateFlow<VistaSalida> = _vista

    private fun armar() = VistaSalida(estado, vivo.distanciaM, vivo.ritmoParaMostrar(), version)

    /** Punto del GPS (tMs relativo al inicio). Ignorado en pausa o si ya terminó. */
    fun punto(p: PuntoGps) {
        if (estado.pausado || estado.terminada || p.tMs < 0) return
        carpeta.agregarPunto(p)
        if (vivo.agregar(p)) version++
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
    @Volatile var actual: SalidaActiva? = null
}
