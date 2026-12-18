package com.ahilallevas.app

import kotlin.math.max
import kotlin.math.min

/** GPS quality shown next to the clock. */
enum class SenalGps { BUENA, DEBIL, SIN_SENAL }

/** Pure helpers for the outing map overlays (GPS light, scale bar, pace colors). No Android, testable on the JVM. */
object MapaSalida {
    const val GPS_BUENO_M = 10.0
    const val GPS_DEBIL_M = 20.0
    const val GPS_BUENO_MS = 3_000L
    const val GPS_DEBIL_MS = 10_000L

    /**
     * Traffic light: good = accuracy <= 10 m and a fix in the last 3 s; weak = 10-20 m or 3-10 s without a fix;
     * none = > 20 m or > 10 s without a fix (or no fix at all: [precisionM] null / [edadMs] null).
     */
    fun senal(precisionM: Double?, edadMs: Long?): SenalGps {
        if (precisionM == null || edadMs == null || precisionM < 0) return SenalGps.SIN_SENAL
        if (precisionM > GPS_DEBIL_M || edadMs > GPS_DEBIL_MS) return SenalGps.SIN_SENAL
        if (precisionM <= GPS_BUENO_M && edadMs <= GPS_BUENO_MS) return SenalGps.BUENA
        return SenalGps.DEBIL
    }

    // ---------- Scale bar ----------

    val ESCALAS_M = intArrayOf(20, 50, 100, 200, 500, 1_000, 2_000, 5_000)
    const val ESCALA_MIN_FRAC = 0.20
    const val ESCALA_MAX_FRAC = 0.35

    /** Round length in metres and its length in px at the current zoom. */
    data class BarraEscala(val metros: Int, val px: Double) {
        val etiqueta: String get() = if (metros >= 1_000) "${metros / 1_000} km" else "$metros m"
    }

    /**
     * The nicest round value whose bar fits 20-35 % of the canvas width ([pxPorM] pixels per metre): the longest
     * one that is <= 35 %; if none is, the shortest one. Null when the zoom is not known yet.
     */
    fun escala(pxPorM: Double, anchoPx: Double): BarraEscala? {
        if (pxPorM <= 0.0 || anchoPx <= 0.0 || pxPorM.isNaN()) return null
        val tope = ESCALA_MAX_FRAC * anchoPx
        val elegido = ESCALAS_M.lastOrNull { it * pxPorM <= tope } ?: ESCALAS_M.first()
        return BarraEscala(elegido, elegido * pxPorM)
    }

    // ---------- Route colored by pace ----------

    const val NIVELES = 12
    const val GAP = -1
    const val GAP_MAX_MS = 10_000L
    const val P_LENTO = 0.10
    const val P_RAPIDO = 0.90
    private const val SUAVIZADO_VEL = 3 // segments of the moving average of the speed

    // diseno/tokens.json (oscuro): z1 -> accent -> oro (slow -> fast), and caminata for the gaps.
    const val COLOR_LENTO = 0xFF3987E5.toInt()
    const val COLOR_MEDIO = 0xFF52CFC2.toInt()
    const val COLOR_RAPIDO = 0xFFFAB219.toInt()
    const val COLOR_GAP = 0xFF8A8882.toInt()

    /** Value at fraction [f] (0..1) of the sorted array, linear interpolation. */
    fun percentil(ordenados: DoubleArray, f: Double): Double {
        if (ordenados.isEmpty()) return 0.0
        val pos = f.coerceIn(0.0, 1.0) * (ordenados.size - 1)
        val i = pos.toInt()
        val j = min(i + 1, ordenados.size - 1)
        return ordenados[i] + (ordenados[j] - ordenados[i]) * (pos - i)
    }

    /**
     * One level per segment between consecutive points: [GAP] when the time between them exceeds 10 s, otherwise
     * 0 (slowest) .. [NIVELES]-1 (fastest), relative to this outing: smoothed speed scaled between its 10th and
     * 90th percentile. [puntos] should already be smoothed in position.
     */
    fun niveles(puntos: List<PuntoGps>): IntArray {
        val n = puntos.size - 1
        if (n <= 0) return IntArray(0)
        val vel = DoubleArray(n)
        val hueco = BooleanArray(n)
        for (i in 0 until n) {
            val a = puntos[i]; val b = puntos[i + 1]
            val dt = (b.tMs - a.tMs)
            if (dt > GAP_MAX_MS || dt <= 0) { hueco[i] = true; continue }
            vel[i] = SalidaEnVivo.distanciaM(a, b) / (dt / 1000.0)
        }
        // Moving average over neighbours that are not gaps.
        val r = SUAVIZADO_VEL / 2
        val suave = DoubleArray(n)
        val validas = ArrayList<Double>(n)
        for (i in 0 until n) {
            if (hueco[i]) continue
            var s = 0.0; var c = 0
            for (j in max(0, i - r)..min(n - 1, i + r)) if (!hueco[j]) { s += vel[j]; c++ }
            suave[i] = s / c
            validas.add(suave[i])
        }
        val out = IntArray(n) { GAP }
        if (validas.isEmpty()) return out
        val orden = validas.toDoubleArray().also { it.sort() }
        val lo = percentil(orden, P_LENTO)
        val hi = percentil(orden, P_RAPIDO)
        val span = hi - lo
        for (i in 0 until n) {
            if (hueco[i]) continue
            val f = if (span < 0.05) 0.5 else ((suave[i] - lo) / span).coerceIn(0.0, 1.0)
            out[i] = min(NIVELES - 1, (f * NIVELES).toInt())
        }
        return out
    }

    /** ARGB color of a level: slow blue -> brand teal -> fast gold. */
    fun colorNivel(nivel: Int): Int {
        if (nivel < 0) return COLOR_GAP
        val f = (nivel.coerceIn(0, NIVELES - 1) + 0.5) / NIVELES
        return if (f < 0.5) mezcla(COLOR_LENTO, COLOR_MEDIO, f * 2) else mezcla(COLOR_MEDIO, COLOR_RAPIDO, (f - 0.5) * 2)
    }

    private fun mezcla(a: Int, b: Int, t: Double): Int {
        fun canal(sh: Int): Int {
            val x = (a shr sh) and 0xFF; val y = (b shr sh) and 0xFF
            return (x + (y - x) * t).toInt().coerceIn(0, 255)
        }
        return (0xFF shl 24) or (canal(16) shl 16) or (canal(8) shl 8) or canal(0)
    }
}
