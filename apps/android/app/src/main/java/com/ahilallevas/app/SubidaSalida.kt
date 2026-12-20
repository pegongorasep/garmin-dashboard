package com.ahilallevas.app

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.CoroutineWorker
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Sube una salida guardada. Con red; reintenta con backoff; al subir bien borra la carpeta local. */
class SubidaSalidaWorker(contexto: Context, params: WorkerParameters) : CoroutineWorker(contexto, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val id = inputData.getString(ID) ?: return@withContext Result.failure()
        val carpeta = CarpetaSalida(java.io.File(CarpetaSalida.raiz(applicationContext.filesDir), id))
        val estado = carpeta.leerEstado() ?: return@withContext Result.failure()
        if (!estado.terminada) return@withContext Result.failure()
        val sesion = AlmacenSesion(applicationContext).leer() ?: return@withContext Result.failure()

        val puntos = carpeta.leerPuntos()
        val distancia = OutingAdapter.distanceM(puntos, estado)
        val api = ApiApp(
            BuildConfig.BASE_URL,
            TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), sesion),
        )
        when (val r = api.guardarSalida(ContratoSalida.json(estado, puntos, distancia))) {
            is Resultado.Ok -> {
                carpeta.borrar()
                val s = r.valor
                Result.success(
                    workDataOf(
                        DISTANCIA to s.distanciaM, DURACION to s.duracionS, MOVIMIENTO to s.movimientoS,
                        RITMO to (s.ritmoSKm ?: -1.0), TIPO to s.tipo, ACTIVIDAD to s.actividadId,
                    ),
                )
            }
            Resultado.Red, Resultado.Tiempo, Resultado.Servidor, Resultado.Limite -> Result.retry()
            Resultado.Invalido -> Result.failure() // sesión vencida o rechazo: se reintenta al abrir la app
        }
    }

    companion object {
        const val ID = "id"
        const val DISTANCIA = "distancia_m"
        const val DURACION = "duracion_s"
        const val MOVIMIENTO = "movimiento_s"
        const val RITMO = "ritmo_s_km"
        const val TIPO = "tipo"
        const val ACTIVIDAD = "actividad_id"
    }
}

object SubidaSalida {
    fun nombre(id: String) = "subir_$id"

    fun encolar(c: Context, id: String) {
        val pedido = OneTimeWorkRequestBuilder<SubidaSalidaWorker>()
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .setInputData(workDataOf(SubidaSalidaWorker.ID to id))
            .build()
        WorkManager.getInstance(c).enqueueUniqueWork(nombre(id), ExistingWorkPolicy.KEEP, pedido)
    }

    /** Al abrir la app: lo guardado que no subió (reinicio, sesión vencida) vuelve a la cola. */
    fun reencolarPendientes(c: Context) {
        for (carpeta in CarpetaSalida.todas(c.filesDir)) {
            val e = carpeta.leerEstado() ?: continue
            if (e.terminada && e.guardada) encolar(c, e.id)
        }
    }

    /** Lo que el servidor contestó, leído de la salida del trabajo. */
    fun servidorDe(d: androidx.work.Data): SalidaServidor? {
        val tipo = d.getString(SubidaSalidaWorker.TIPO) ?: return null
        val ritmo = d.getDouble(SubidaSalidaWorker.RITMO, -1.0)
        return SalidaServidor(
            d.getDouble(SubidaSalidaWorker.DISTANCIA, 0.0),
            d.getDouble(SubidaSalidaWorker.DURACION, 0.0),
            d.getDouble(SubidaSalidaWorker.MOVIMIENTO, 0.0),
            ritmo.takeIf { it >= 0 },
            tipo,
            d.getLong(SubidaSalidaWorker.ACTIVIDAD, 0),
        )
    }
}
