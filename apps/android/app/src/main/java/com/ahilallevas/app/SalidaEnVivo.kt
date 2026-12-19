package com.ahilallevas.app

import java.util.Locale
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/** Un punto de GPS. `tMs` es relativo al inicio de la salida. */
data class PuntoGps(val tMs: Long, val lat: Double, val lon: Double, val precision: Double, val alt: Double?)

/**
 * Cálculo en vivo (solo para mostrar; los números oficiales los da el servidor).
 * Un punto cuenta solo si su precisión es <= 20 m, está a >= 5 m del último que contó y no es un salto
 * imposible (> 12 m/s). Parado (< 0.5 m/s respecto al punto crudo anterior) no suma ni mueve el caminito.
 */
class SalidaEnVivo {
    private val trazo = ArrayList<PuntoGps>()
    private var anterior: PuntoGps? = null
    private var crudo: PuntoGps? = null // último punto con buena precisión, cuente o no (para la velocidad)
    private val ventana = ArrayDeque<Pair<Long, Double>>() // (tMs, distancia acumulada)

    private val marcador = MarcadorKm()

    var distanciaM = 0.0
        private set

    /** Tiempo en movimiento (ms): suma los tramos entre puntos buenos que van a >= 0.5 m/s (sin pausas ni paradas). */
    var movimientoMs = 0L
        private set

    /** Cada km cumplido, en orden. */
    val kms: List<ParcialKm> get() = marcador.parciales

    /** Devuelve true si el punto se aceptó. */
    fun agregar(p: PuntoGps): Boolean {
        if (p.precision > PRECISION_MAX_M || p.precision < 0) return false
        val c = crudo
        if (c != null && p.tMs <= c.tMs) return false
        crudo = p
        if (c != null) {
            val dtC = (p.tMs - c.tMs) / 1000.0
            val v = distanciaM(c, p) / dtC
            if (dtC <= MOV_GAP_MAX_S && v >= VELOCIDAD_MIN_MS && v <= VELOCIDAD_MAX_MS) movimientoMs += (dtC * 1000).toLong()
        }
        val a = anterior
        if (a != null) {
            val dt = (p.tMs - a.tMs) / 1000.0
            if (dt <= 0) return false
            val d = distanciaM(a, p)
            if (d / dt > VELOCIDAD_MAX_MS) return false
            if (d < DISTANCIA_MIN_M) return false
            if (c != null && distanciaM(c, p) / ((p.tMs - c.tMs) / 1000.0) < VELOCIDAD_MIN_MS) return false
            distanciaM += d
            marcador.registrar(distanciaM, movimientoMs)
        }
        anterior = p
        trazo.add(p)
        ventana.addLast(p.tMs to distanciaM)
        while (ventana.size > 1 && ventana.first().first < p.tMs - VENTANA_MS) ventana.removeFirst()
        return true
    }

    /** Tras una pausa: el siguiente punto no suma distancia desde el anterior. */
    fun cortarTramo() {
        anterior = null
        crudo = null
        ventana.clear()
    }

    /** Segundos por km de los últimos ~30 s, o null si no hay datos suficientes. */
    fun ritmoReciente(): Double? {
        if (ventana.size < 2) return null
        val (t0, d0) = ventana.first()
        val (t1, d1) = ventana.last()
        val dt = (t1 - t0) / 1000.0
        val d = d1 - d0
        if (dt < 10.0 || d < 5.0) return null
        return dt / (d / 1000.0)
    }

    /** Segundos por km de toda la salida, o null sin dato confiable. */
    fun ritmoPromedio(): Double? = Ritmos.promedio(distanciaM, movimientoMs)

    fun trazoCopia(): List<PuntoGps> = ArrayList(trazo)

    companion object {
        const val PRECISION_MAX_M = 20.0
        const val DISTANCIA_MIN_M = 5.0
        const val VELOCIDAD_MIN_MS = 0.5
        const val VELOCIDAD_MAX_MS = 12.0
        const val MOV_GAP_MAX_S = 15.0
        const val VENTANA_MS = 30_000L
        const val RITMO_CORRIDA_S_KM = 540.0
        private const val RADIO_TIERRA_M = 6_371_000.0

        fun distanciaM(a: PuntoGps, b: PuntoGps): Double = haversine(a.lat, a.lon, b.lat, b.lon)

        fun haversine(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
            val f1 = Math.toRadians(lat1)
            val f2 = Math.toRadians(lat2)
            val df = Math.toRadians(lat2 - lat1)
            val dl = Math.toRadians(lon2 - lon1)
            val h = sin(df / 2) * sin(df / 2) + cos(f1) * cos(f2) * sin(dl / 2) * sin(dl / 2)
            return 2 * RADIO_TIERRA_M * atan2(sqrt(h), sqrt(1 - h))
        }

        /** Reconstruye desde el archivo: salta puntos dentro de una pausa y corta el tramo al cruzarla. */
        fun desdePuntos(puntos: List<PuntoGps>, estado: EstadoSalida): SalidaEnVivo {
            val v = SalidaEnVivo()
            var previoMs = Long.MIN_VALUE
            for (p in puntos) {
                val abs = estado.inicioMs + p.tMs
                if (estado.pausas.any { abs >= it.iniMs && abs < (it.finMs ?: Long.MAX_VALUE) }) {
                    previoMs = abs
                    continue
                }
                if (estado.pausas.any { it.iniMs > previoMs && it.iniMs <= abs }) v.cortarTramo()
                v.agregar(p)
                previoMs = abs
            }
            return v
        }
    }
}

/** Distance system of the outing screen. The web will decide it (like language); only KM is wired today. */
enum class DistanceUnit(val metersPerUnit: Double) {
    KM(1000.0),
    MILES(1609.344),
}

/** Textos de números (sin recursos: unidades y formato de reloj). */
object FormatoSalida {
    fun distancia(m: Double, unit: DistanceUnit = DistanceUnit.KM): String =
        String.format(Locale.US, "%.2f", m / unit.metersPerUnit)

    fun unidadDistancia(unit: DistanceUnit = DistanceUnit.KM): String = if (unit == DistanceUnit.KM) "km" else "mi"

    fun unidadRitmo(unit: DistanceUnit = DistanceUnit.KM): String = "/" + unidadDistancia(unit)

    fun tiempo(ms: Long): String {
        val s = max(ms, 0L) / 1000
        val h = s / 3600
        val m = (s % 3600) / 60
        val seg = s % 60
        return if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, seg)
        else String.format(Locale.US, "%02d:%02d", m, seg)
    }

    const val SIN_RITMO = "–:––"

    /** m:ss of a pace given in seconds per km, expressed per [unit]; "–:––" when unknown. */
    fun ritmoOVacio(sKm: Double?, unit: DistanceUnit = DistanceUnit.KM): String =
        if (sKm == null) SIN_RITMO else ritmo(sKm, unit)

    fun parcialKm(ms: Long, unit: DistanceUnit = DistanceUnit.KM): String = ritmo(ms / 1000.0, unit)

    /** [sKm] is always seconds per km; one mile takes 1.609344 times as long. */
    fun ritmo(sKm: Double, unit: DistanceUnit = DistanceUnit.KM): String {
        val s = (sKm * unit.metersPerUnit / 1000.0).toInt()
        return String.format(Locale.US, "%d:%02d", s / 60, s % 60)
    }

    fun notificacion(m: Double, ms: Long, unit: DistanceUnit = DistanceUnit.KM): String =
        String.format(Locale.US, "%.1f %s · %d min", m / unit.metersPerUnit, unidadDistancia(unit), max(ms, 0L) / 60_000)
}
