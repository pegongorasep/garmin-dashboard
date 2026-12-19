package com.ahilallevas.app

import android.location.Location
import com.ahilallevas.app.outing.NO_ACCURACY_M

/**
 * The one place where an Android `Location` becomes a saved GPS point. The outing service and the ready screen
 * both use it, so a fix reads the same everywhere (the Swift port does the same with `CLLocation`).
 */
object FixSource {
    /**
     * `timeMs` is the wall-clock time of the fix and `startMs` the start of the outing: the point's `tMs` is the
     * difference. A fix with no accuracy gets [NO_ACCURACY_M] (so the engine ignores it); no altitude stays null.
     */
    fun point(
        timeMs: Long,
        latitude: Double,
        longitude: Double,
        accuracyM: Float?,
        altitudeM: Double?,
        startMs: Long,
    ): PuntoGps = PuntoGps(timeMs - startMs, latitude, longitude, accuracyM?.toDouble() ?: NO_ACCURACY_M, altitudeM)

    fun point(location: Location, startMs: Long): PuntoGps = point(
        timeMs = location.time,
        latitude = location.latitude,
        longitude = location.longitude,
        accuracyM = if (location.hasAccuracy()) location.accuracy else null,
        altitudeM = if (location.hasAltitude()) location.altitude else null,
        startMs = startMs,
    )
}
