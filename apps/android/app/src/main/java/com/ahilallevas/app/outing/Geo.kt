package com.ahilallevas.app.outing

import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Distances on the Earth. */
object Geo {
    private const val DEGREES_TO_RADIANS = 0.017453292519943295

    /** Great-circle distance in meters (haversine). */
    fun distanceM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val phi1 = lat1 * DEGREES_TO_RADIANS
        val phi2 = lat2 * DEGREES_TO_RADIANS
        val deltaPhi = (lat2 - lat1) * DEGREES_TO_RADIANS
        val deltaLambda = (lon2 - lon1) * DEGREES_TO_RADIANS
        val h = sin(deltaPhi / 2) * sin(deltaPhi / 2) + cos(phi1) * cos(phi2) * sin(deltaLambda / 2) * sin(deltaLambda / 2)
        return 2 * OutingRules.EARTH_RADIUS_M * atan2(sqrt(h), sqrt(1 - h))
    }

    fun distanceM(a: Fix, b: Fix): Double = distanceM(a.lat, a.lon, b.lat, b.lon)
}
