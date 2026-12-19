package com.ahilallevas.app.sources

import android.Manifest
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.ahilallevas.app.MainActivity
import com.ahilallevas.app.R
import com.ahilallevas.app.ServicioPush
import java.util.Locale

/** «Llegó tu corrida: 5.2 km»: one notification per new visible run or walk; tapping opens the app. */
class ActivityNotifier(private val context: Context) : Notifier {
    override fun show(items: List<NewActivity>) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        ServicioPush.crearCanal(context)
        val nm = context.getSystemService(NotificationManager::class.java)
        val open = PendingIntent.getActivity(
            context, 0, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        for (item in items) {
            val text = context.getString(
                if (item.type == "caminar") R.string.sources_llego_caminata else R.string.sources_llego_corrida,
                kmText(item.km),
            )
            val n = NotificationCompat.Builder(context, ServicioPush.CANAL)
                .setSmallIcon(R.drawable.ic_notif)
                .setContentTitle(context.getString(R.string.app_name))
                .setContentText(text)
                .setContentIntent(open)
                .setAutoCancel(true)
                .build()
            try {
                nm.notify(null, (System.nanoTime() and 0x7fffffff).toInt(), n)
            } catch (e: SecurityException) {
                return   // notifications denied
            }
        }
    }

    companion object {
        /** One decimal, with the phone's decimal mark. */
        fun kmText(km: Double, locale: Locale = Locale.getDefault()): String = String.format(locale, "%.1f", km)
    }
}
