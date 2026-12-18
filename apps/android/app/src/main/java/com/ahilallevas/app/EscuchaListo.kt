package com.ahilallevas.app

import android.annotation.SuppressLint
import android.content.Context
import android.os.Looper
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority

/** A GPS fix seen while the outing is not started yet: the point and the wall-clock time it was taken. */
class FixListo(val punto: PuntoGps, val tomadoMs: Long)

/**
 * Location updates for the ready screen only: they warm up the GPS and center the map. Owned by the activity
 * (no service, nothing is recorded or saved) and stopped whenever the screen is left or hidden.
 */
class EscuchaListo(context: Context, private val alFix: (FixListo) -> Unit) {
    private val cliente = LocationServices.getFusedLocationProviderClient(context.applicationContext)
    private var activa = false

    private val callback = object : LocationCallback() {
        override fun onLocationResult(r: LocationResult) {
            r.lastLocation?.let { alFix(aFix(it)) }
        }
    }

    private fun aFix(l: android.location.Location) = FixListo(
        PuntoGps(0L, l.latitude, l.longitude, if (l.hasAccuracy()) l.accuracy.toDouble() else 999.0, null),
        l.time,
    )

    @SuppressLint("MissingPermission")
    fun iniciar() {
        if (activa) return
        try {
            val pedido = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 1_000L).setMinUpdateIntervalMillis(1_000L).build()
            cliente.requestLocationUpdates(pedido, callback, Looper.getMainLooper())
            cliente.lastLocation.addOnSuccessListener { l -> if (l != null && activa) alFix(aFix(l)) }
            activa = true
        } catch (e: SecurityException) {
            activa = false
        }
    }

    fun detener() {
        if (!activa) return
        cliente.removeLocationUpdates(callback)
        activa = false
    }
}
