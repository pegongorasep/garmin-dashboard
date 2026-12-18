package com.ahilallevas.app

import kotlin.math.max
import kotlin.math.min

/**
 * Pure pinch-zoom math for the outing map (no Android, testable on the JVM).
 * The zoom is a factor `z >= 1` applied on top of the auto framing: the framed side becomes `autoLadoM / z`.
 * z = 1 is the auto framing (whole route / follows the runner) and is also the farthest-out limit.
 */
object ZoomMapa {
    /** Visible map width (metres) at the maximum zoom, so the scale bar shows 50 m. */
    const val ANCHO_MIN_M = 200.0

    /** Below this factor the view snaps back to the auto framing. */
    const val UMBRAL_AUTO = 1.05

    /**
     * Framed short side (metres) at which the canvas (`anchoPx` wide, short free side `min(libreX, libreY)` px)
     * shows exactly [ANCHO_MIN_M] metres across.
     */
    fun ladoMinM(libreX: Double, libreY: Double, anchoPx: Double): Double {
        if (anchoPx <= 0.0) return Caminito.LADO_MIN_M
        return min(libreX, libreY).coerceAtLeast(1.0) * ANCHO_MIN_M / anchoPx
    }

    /** Largest zoom factor: from the auto framing down to the 200 m width. Never below 1 (a tiny route cannot zoom). */
    fun zoomMax(autoLadoM: Double, libreX: Double, libreY: Double, anchoPx: Double): Double {
        if (autoLadoM <= 0.0) return 1.0
        return max(1.0, autoLadoM / ladoMinM(libreX, libreY, anchoPx))
    }

    /** New factor after a pinch of [escala] (>1 = fingers apart), clamped to 1..[zMax]; near 1 it snaps to exactly 1. */
    fun aplicar(z: Double, escala: Double, zMax: Double): Double {
        if (escala <= 0.0 || escala.isNaN()) return z.coerceIn(1.0, max(1.0, zMax))
        val n = (z * escala).coerceIn(1.0, max(1.0, zMax))
        return if (n < UMBRAL_AUTO) 1.0 else n
    }

    fun activo(z: Double): Boolean = z > 1.0

    /** Framed side for factor [z] (z is clamped to 1..[zMax]). */
    fun lado(autoLadoM: Double, z: Double, zMax: Double): Double = autoLadoM / z.coerceIn(1.0, max(1.0, zMax))
}
