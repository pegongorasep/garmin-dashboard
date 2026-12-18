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
 * Ignora puntos con precisión > 30 m y saltos imposibles (> 12 m/s).
 */
class SalidaEnVivo {
    private val trazo = ArrayList<PuntoGps>()
    private var anterior: PuntoGps? = null
    private val ventana = ArrayDeque<Pair<Long, Double>>() // (tMs, distancia acumulada)

    var distanciaM = 0.0
        private set

    /** Devuelve true si el punto se aceptó. */
    fun agregar(p: PuntoGps): Boolean {
        if (p.precision > PRECISION_MAX_M || p.precision < 0) return false
        val a = anterior
        if (a != null) {
            val dt = (p.tMs - a.tMs) / 1000.0
            if (dt <= 0) return false
            val d = distanciaM(a, p)
            if (d / dt > VELOCIDAD_MAX_MS) return false
            distanciaM += d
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

    /** El ritmo solo se muestra si va más rápido que 9:00 min/km. */
    fun ritmoParaMostrar(): Double? = ritmoReciente()?.takeIf { it < RITMO_CORRIDA_S_KM }

    fun trazoCopia(): List<PuntoGps> = ArrayList(trazo)

    companion object {
        const val PRECISION_MAX_M = 30.0
        const val VELOCIDAD_MAX_MS = 12.0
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

/** El «caminito»: proyección equirectangular simple, ajustada al cuadro. */
object Caminito {
    /** Devuelve (x, y) en el cuadro `ancho` x `alto`, con `margen` en los bordes; el norte queda arriba. */
    fun proyectar(puntos: List<PuntoGps>, ancho: Float, alto: Float, margen: Float): List<Pair<Float, Float>> {
        if (puntos.isEmpty()) return emptyList()
        val lat0 = puntos.map { it.lat }.average()
        val k = cos(Math.toRadians(lat0))
        val xs = puntos.map { it.lon * k }
        val ys = puntos.map { it.lat }
        val minX = xs.min(); val maxX = xs.max()
        val minY = ys.min(); val maxY = ys.max()
        val dx = maxX - minX
        val dy = maxY - minY
        val libreX = max(ancho - 2 * margen, 1f)
        val libreY = max(alto - 2 * margen, 1f)
        val escala = when {
            dx < 1e-9 && dy < 1e-9 -> 0.0
            dx < 1e-9 -> libreY / dy
            dy < 1e-9 -> libreX / dx
            else -> min(libreX / dx, libreY / dy)
        }
        val offX = (ancho - dx * escala) / 2
        val offY = (alto - dy * escala) / 2
        return puntos.indices.map { i ->
            val x = (offX + (xs[i] - minX) * escala).toFloat()
            val y = (offY + (maxY - ys[i]) * escala).toFloat()
            x to y
        }
    }
}

/** Textos de números (sin recursos: unidades y formato de reloj). */
object FormatoSalida {
    fun distancia(m: Double): String = String.format(Locale.US, "%.2f", m / 1000.0)

    fun tiempo(ms: Long): String {
        val s = max(ms, 0L) / 1000
        val h = s / 3600
        val m = (s % 3600) / 60
        val seg = s % 60
        return if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, seg)
        else String.format(Locale.US, "%02d:%02d", m, seg)
    }

    fun ritmo(sKm: Double): String {
        val s = sKm.toInt()
        return String.format(Locale.US, "%d:%02d", s / 60, s % 60)
    }

    fun notificacion(m: Double, ms: Long): String =
        String.format(Locale.US, "%.1f km · %d min", m / 1000.0, max(ms, 0L) / 60_000)
}
