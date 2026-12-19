package com.ahilallevas.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.os.Looper
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Servicio en primer plano (tipo `location`). Lo arranca solo el toque de «Empezar» (o «Seguir» al
 * recuperar) y se detiene al Terminar o Descartar. Lee la salida de `SalidaCurso.actual`.
 */
class ServicioSalida : Service() {
    override fun attachBaseContext(base: Context) = super.attachBaseContext(IdiomaApp.envolver(base))

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var escuchando = false
    private val cliente by lazy { LocationServices.getFusedLocationProviderClient(this) }

    private val callback = object : LocationCallback() {
        override fun onLocationResult(r: LocationResult) {
            val s = SalidaCurso.actual ?: return
            for (l in r.locations) {
                s.punto(
                    PuntoGps(
                        tMs = l.time - s.estado.inicioMs,
                        lat = l.latitude,
                        lon = l.longitude,
                        precision = if (l.hasAccuracy()) l.accuracy.toDouble() else 999.0,
                        alt = if (l.hasAltitude()) l.altitude else null,
                    ),
                )
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val salida = SalidaCurso.actual
        if (salida == null || !tienePermiso(this)) {
            stopSelf()
            return START_NOT_STICKY
        }
        crearCanal()
        ServiceCompat.startForeground(
            this, ID_NOTIF, notificacion(salida),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION,
        )
        scope.launch {
            salida.vista.map { !it.estado.pausado }.distinctUntilChanged().collect { activo ->
                if (activo) escuchar() else dejarDeEscuchar()
            }
        }
        scope.launch {
            salida.vista.map { it.ultimoKm?.number }.distinctUntilChanged().collect { if (it != null) vibrar() }
        }
        scope.launch {
            while (isActive) {
                delay(5_000)
                val nm = getSystemService(NotificationManager::class.java)
                nm.notify(ID_NOTIF, notificacion(salida))
            }
        }
        return START_NOT_STICKY
    }

    @SuppressLint("MissingPermission")
    private fun escuchar() {
        if (escuchando) return
        if (!tienePermiso(this)) {
            stopSelf()
            return
        }
        val pedido = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 1_000L)
            .setMinUpdateIntervalMillis(1_000L)
            .build()
        try {
            cliente.requestLocationUpdates(pedido, callback, Looper.getMainLooper())
            escuchando = true
        } catch (e: SecurityException) {
            stopSelf()
        }
    }

    private fun dejarDeEscuchar() {
        if (!escuchando) return
        cliente.removeLocationUpdates(callback)
        escuchando = false
    }

    /** Vibración corta al cumplir un km (suena aunque la pantalla esté apagada). */
    private fun vibrar() {
        val v: Vibrator? = if (Build.VERSION.SDK_INT >= 31) {
            getSystemService(VibratorManager::class.java)?.defaultVibrator
        } else {
            @Suppress("DEPRECATION") getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
        }
        v?.vibrate(VibrationEffect.createOneShot(250L, VibrationEffect.DEFAULT_AMPLITUDE))
    }

    override fun onDestroy() {
        dejarDeEscuchar()
        scope.cancel()
        super.onDestroy()
    }

    private fun notificacion(s: SalidaActiva): Notification {
        val ahora = System.currentTimeMillis()
        val v = s.vista.value
        var texto = FormatoSalida.notificacion(v.distanciaM, s.estado.tiempoActivoMs(ahora))
        v.ultimoKm?.let { texto += " · " + getString(R.string.salida_notif_ultimo_km, FormatoSalida.parcialKm(it.ms)) }
        val abrir = PendingIntent.getActivity(
            this, 0,
            Intent(this, SalidaActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        return NotificationCompat.Builder(this, CANAL)
            .setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(getString(if (s.estado.pausado) R.string.salida_notif_pausa else R.string.salida_notif_titulo))
            .setContentText(texto)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(NotificationCompat.CATEGORY_WORKOUT)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .setContentIntent(abrir)
            .build()
    }

    private fun crearCanal() = crearCanal(this)

    companion object {
        /** Creates (or renames, when the app language changed) the outing channel; same id keeps the user's channel settings. */
        fun crearCanal(c: Context) {
            c.getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(CANAL, c.getString(R.string.salida_canal), NotificationManager.IMPORTANCE_LOW),
            )
        }

        private const val CANAL = "salida"
        private const val ID_NOTIF = 1001

        fun tienePermiso(c: Context) =
            ContextCompat.checkSelfPermission(c, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

        fun arrancar(c: Context) {
            ContextCompat.startForegroundService(c, Intent(c, ServicioSalida::class.java))
        }

        fun detener(c: Context) {
            c.stopService(Intent(c, ServicioSalida::class.java))
        }
    }
}
