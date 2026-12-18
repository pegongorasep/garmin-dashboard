package com.ahilallevas.app

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/**
 * Pure zoom / pan math for the outing map (no Android, testable on the JVM).
 * The zoom is a factor `z` applied on top of the auto framing: the framed side becomes `autoLadoM / z`.
 * z = 1 is the auto framing (whole route / follows the runner). z < 1 zooms out (down to [ZOOM_MIN]), z > 1 zooms in.
 */
object ZoomMapa {
    /** Visible map width (metres) at the maximum zoom, so the scale bar shows 20 m. */
    const val ANCHO_MIN_M = 100.0

    /** Farthest zoom out: twice the auto framing side (the whole route plus margin). */
    const val ZOOM_MIN = 0.5

    /** When a gesture ends within this factor of 1 (either side) the zoom snaps to the auto framing. */
    const val UMBRAL_AUTO = 1.05

    /** The view centre may go this fraction of half a view past the route's bounding box (a sliver stays visible). */
    const val MARGEN_RUTA = 0.8

    /**
     * Framed short side (metres) at which the canvas (`anchoPx` wide, short free side `min(libreX, libreY)` px)
     * shows exactly [ANCHO_MIN_M] metres across.
     */
    fun ladoMinM(libreX: Double, libreY: Double, anchoPx: Double): Double {
        if (anchoPx <= 0.0) return Caminito.LADO_MIN_M
        return min(libreX, libreY).coerceAtLeast(1.0) * ANCHO_MIN_M / anchoPx
    }

    /** Largest zoom factor: from the auto framing down to the 100 m width. Never below 1 (a tiny route cannot zoom in). */
    fun zoomMax(autoLadoM: Double, libreX: Double, libreY: Double, anchoPx: Double): Double {
        if (autoLadoM <= 0.0) return 1.0
        return max(1.0, autoLadoM / ladoMinM(libreX, libreY, anchoPx))
    }

    private fun limitar(z: Double, zMax: Double) = z.coerceIn(ZOOM_MIN, max(1.0, zMax))

    /** New factor after a pinch step of [escala] (>1 = fingers apart). Accumulates freely: no snapping mid-gesture. */
    fun aplicar(z: Double, escala: Double, zMax: Double): Double {
        if (escala <= 0.0 || escala.isNaN()) return limitar(z, zMax)
        return limitar(z * escala, zMax)
    }

    /** Factor once the fingers lift: near 1 it snaps to exactly 1 (auto framing). */
    fun alTerminar(z: Double, zMax: Double): Double {
        val n = limitar(z, zMax)
        return if (n < UMBRAL_AUTO && n > 1.0 / UMBRAL_AUTO) 1.0 else n
    }

    /** Framed side for factor [z] (z is clamped to [ZOOM_MIN]..[zMax]). */
    fun lado(autoLadoM: Double, z: Double, zMax: Double): Double = autoLadoM / limitar(z, zMax)

    /** Keeps a view centre coordinate so the route's extent [minR]..[maxR] never leaves the view entirely. */
    fun limitarCentro(c: Double, minR: Double, maxR: Double, mitadVistaM: Double): Double {
        val margen = MARGEN_RUTA * mitadVistaM
        return c.coerceIn(minR - margen, maxR + margen)
    }

    /**
     * Centre after dragging the map by ([dxPx], [dyPx]) screen pixels (finger right = map right, so the centre goes
     * left; screen y grows down, world y grows north).
     */
    fun mover(cx: Double, cy: Double, dxPx: Double, dyPx: Double, pxPorM: Double): Pair<Double, Double> {
        if (pxPorM <= 0.0 || pxPorM.isNaN()) return cx to cy
        return (cx - dxPx / pxPorM) to (cy + dyPx / pxPorM)
    }
}

/**
 * What the person did to the map: pinch factor and, once they pan, a fixed centre (metres). Without a pan the centre
 * is the auto one (route centre / the runner). `esAuto` = untouched, which is when the «Center» / «Show all» chip hides.
 */
data class VistaMapa(val zoom: Double = 1.0, val panX: Double? = null, val panY: Double? = null) {
    val esAuto: Boolean get() = zoom == 1.0 && panX == null
    val conPan: Boolean get() = panX != null && panY != null

    fun conZoom(escala: Double, zMax: Double) = copy(zoom = ZoomMapa.aplicar(zoom, escala, zMax))

    fun conCentro(x: Double, y: Double) = copy(panX = x, panY = y)

    fun alTerminar(zMax: Double) = copy(zoom = ZoomMapa.alTerminar(zoom, zMax))

    /** Applies one frame of a two-finger / one-finger gesture: zoom [escala] and drag of [dx], [dy] px. */
    fun gesto(escala: Double, zMax: Double, baseX: Double, baseY: Double, dxPx: Double, dyPx: Double, pxPorM: Double): VistaMapa {
        val v = conZoom(escala, zMax)
        if (dxPx == 0.0 && dyPx == 0.0) return v
        val (x, y) = ZoomMapa.mover(baseX, baseY, dxPx, dyPx, pxPorM)
        return v.conCentro(x, y)
    }

    /** Is the pinch factor within a hair of [otro]? (for tests / animation) */
    fun cerca(otro: Double) = abs(zoom - otro) < 1e-9

    companion object { val AUTO = VistaMapa() }
}
