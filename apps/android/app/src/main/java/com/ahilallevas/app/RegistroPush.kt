package com.ahilallevas.app

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Registra el token FCM en el servidor (con reintentos) y lo quita al cerrar sesión. */
object RegistroPush {
    private const val TRABAJO = "push_registrar"

    /** false si no hay `google-services.json` en la compilación: sin push, sin error. */
    fun disponible(c: Context): Boolean = try {
        FirebaseApp.getApps(c).isNotEmpty()
    } catch (e: Exception) {
        false
    }

    private fun api(sesion: String?) = ApiApp(
        BuildConfig.BASE_URL,
        TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), sesion),
    )

    /** Pide el token vigente y lo registra (tras el login y en cada arranque con sesión). */
    fun sincronizar(c: Context) {
        if (!disponible(c)) return
        try {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { t ->
                if (!t.isNullOrEmpty()) encolar(c.applicationContext, t)
            }
        } catch (e: Exception) {
            // sin Google Play services: sin push
        }
    }

    fun encolar(c: Context, token: String) {
        val pedido = OneTimeWorkRequestBuilder<RegistroPushWorker>()
            .setInputData(workDataOf(RegistroPushWorker.TOKEN to token))
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()
        WorkManager.getInstance(c).enqueueUniqueWork(TRABAJO, ExistingWorkPolicy.REPLACE, pedido)
    }

    /**
     * Cierre de sesión (hilo de fondo): quita el token en el servidor con la sesión que se va a borrar
     * (best effort) y luego `deleteToken()`. Después la sesión local se borra.
     */
    fun quitar(c: Context, sesion: String?) {
        WorkManager.getInstance(c).cancelUniqueWork(TRABAJO)
        val almacen = AlmacenPush(c)
        val token = almacen.tokenRegistrado
        if (token != null && sesion != null) {
            try { api(sesion).borrarDispositivo(token) } catch (e: Exception) { /* best effort */ }
        }
        almacen.tokenRegistrado = null
        if (disponible(c)) {
            try {
                com.google.android.gms.tasks.Tasks.await(
                    FirebaseMessaging.getInstance().deleteToken(), 10, TimeUnit.SECONDS,
                )
            } catch (e: Exception) { /* best effort */ }
        }
    }

    class RegistroPushWorker(contexto: Context, params: WorkerParameters) : CoroutineWorker(contexto, params) {
        override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
            val token = inputData.getString(TOKEN) ?: return@withContext Result.failure()
            val sesion = AlmacenSesion(applicationContext).leer() ?: return@withContext Result.failure()
            when (api(sesion).registrarDispositivo(token)) {
                is Resultado.Ok -> {
                    AlmacenPush(applicationContext).tokenRegistrado = token
                    Result.success()
                }
                Resultado.Red, Resultado.Tiempo, Resultado.Servidor, Resultado.Limite -> Result.retry()
                Resultado.Invalido -> Result.failure()
            }
        }

        companion object { const val TOKEN = "token" }
    }
}
