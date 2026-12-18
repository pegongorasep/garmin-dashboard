package com.ahilallevas.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Recibe los avisos FCM: con la app abierta o cerrada muestra la notificación; tocar abre la `url`. */
class ServicioPush : FirebaseMessagingService() {
    override fun attachBaseContext(base: Context) = super.attachBaseContext(IdiomaApp.envolver(base))


    override fun onNewToken(token: String) {
        if (AlmacenSesion(applicationContext).leer() != null) RegistroPush.encolar(applicationContext, token)
    }

    override fun onMessageReceived(mensaje: RemoteMessage) {
        val texto = Push.textoDe(mensaje.notification?.title, mensaje.notification?.body) ?: return
        crearCanal(this)
        val destino = Push.destino(mensaje.data["url"], BuildConfig.BASE_URL) ?: BuildConfig.BASE_URL
        val tag = Push.tagDe(mensaje.data)
        val toque = PendingIntent.getActivity(
            this,
            (tag ?: destino).hashCode(),
            Intent(this, MainActivity::class.java)
                .putExtra(Push.EXTRA_URL, destino)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val n = NotificationCompat.Builder(this, CANAL)
            .setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(texto.first)
            .setContentText(texto.second)
            .setStyle(NotificationCompat.BigTextStyle().bigText(texto.second))
            .setContentIntent(toque)
            .setAutoCancel(true)
            .build()
        val nm = getSystemService(NotificationManager::class.java)
        try {
            // Mismo tag = reemplaza la anterior; sin tag, una nueva cada vez.
            if (tag != null) nm.notify(tag, 0, n) else nm.notify(null, (System.nanoTime() and 0x7fffffff).toInt(), n)
        } catch (e: SecurityException) {
            // permiso de notificaciones negado
        }
    }

    companion object {
        const val CANAL = "avisos"

        fun crearCanal(c: Context) {
            c.getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(CANAL, c.getString(R.string.push_canal), NotificationManager.IMPORTANCE_DEFAULT),
            )
        }
    }
}
