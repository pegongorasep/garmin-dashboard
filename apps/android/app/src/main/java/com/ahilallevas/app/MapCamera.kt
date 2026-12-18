package com.ahilallevas.app

import kotlin.math.cos
import kotlin.math.ln

/** Pure camera math that keeps the Google Maps background aligned with our own canvas framing (JVM-testable). */
object MapCamera {
    /** Web Mercator metres per 256-dp tile pixel at zoom 0 on the equator (Android Maps uses 256-dp tiles). */
    const val M_PER_DP_ZOOM0 = 156543.03392

    /** Metres per degree used by [Caminito.aMetros] (spherical earth, 6371 km). */
    const val M_PER_DEGREE = 111_195.0

    /** Zoom whose ground resolution at [latDeg] equals [metersPerDp]. */
    fun zoomFor(metersPerDp: Double, latDeg: Double): Double {
        if (metersPerDp <= 0.0 || metersPerDp.isNaN()) return 0.0
        val c = cos(Math.toRadians(latDeg)).coerceAtLeast(1e-6)
        return (ln(M_PER_DP_ZOOM0 * c / metersPerDp) / ln(2.0)).coerceIn(0.0, 21.0)
    }

    /** Our canvas: [pxPerM] pixels per metre at screen density [density] (px per dp) -> metres per dp. */
    fun metersPerDp(pxPerM: Double, density: Double): Double = if (pxPerM <= 0.0) 0.0 else density / pxPerM

    /** Latitude of a local-metres point (y north) around the reference latitude [lat0]. */
    fun latOf(lat0: Double, yM: Double): Double = lat0 + yM / M_PER_DEGREE

    /** Longitude of a local-metres point (x east) around the reference point. */
    fun lonOf(lat0: Double, lon0: Double, xM: Double): Double =
        lon0 + xM / (M_PER_DEGREE * cos(Math.toRadians(lat0)).coerceAtLeast(1e-6))
}
