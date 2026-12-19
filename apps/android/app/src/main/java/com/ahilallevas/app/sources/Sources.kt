package com.ahilallevas.app.sources

import android.content.Context
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.ahilallevas.app.AlmacenSesion
import com.ahilallevas.app.ApiApp
import com.ahilallevas.app.BuildConfig
import com.ahilallevas.app.SubidaActividades
import com.ahilallevas.app.TransporteHttp
import com.ahilallevas.app.Urls
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.time.Instant
import java.util.concurrent.TimeUnit

/**
 * The small API of the Health Connect sync (docs/PLAN_FUENTES.md, F4). The connect screen (F4b) uses:
 * - [status] / [isAvailable]: is Health Connect there (`HealthConnectClient.SDK_AVAILABLE` etc.)
 * - [Permissions.ALL]: the permissions to request (`PermissionController.createRequestPermissionResultContract()`)
 * - [connect] after the person granted them (starts from now, no history), [disconnect] to stop and forget the token, [isConnected]
 */
object Sources {
    private const val PERIODIC = "sources_hc_periodic"
    private const val ONCE = "sources_hc_once"

    fun isConnected(context: Context): Boolean = PrefsSyncStore(context.applicationContext).connected

    fun status(context: Context): Int = HealthConnectSource.status(context)

    fun isAvailable(context: Context): Boolean = HealthConnectSource(context.applicationContext).available()

    /** Starts reading from this moment on: a fresh token is taken by the first run. */
    fun connect(context: Context) {
        val c = context.applicationContext
        val store = PrefsSyncStore(c)
        store.reset()
        store.connected = true
        store.connectedAt = Instant.now()
        schedule(c)
    }

    fun disconnect(context: Context) {
        val c = context.applicationContext
        PrefsSyncStore(c).also { it.reset(); it.connected = false }
        WorkManager.getInstance(c).cancelUniqueWork(PERIODIC)
        WorkManager.getInstance(c).cancelUniqueWork(ONCE)
    }

    /** Every time the app opens: when connected, make sure the periodic work exists and run once now. */
    fun onAppOpen(context: Context) {
        val c = context.applicationContext
        if (PrefsSyncStore(c).connected) schedule(c)
    }

    private fun schedule(c: Context) {
        val network = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val wm = WorkManager.getInstance(c)
        wm.enqueueUniquePeriodicWork(
            PERIODIC, ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<SourcesWorker>(15, TimeUnit.MINUTES).setConstraints(network).build(),
        )
        wm.enqueueUniqueWork(
            ONCE, ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<SourcesWorker>().setConstraints(network)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build(),
        )
    }
}

/** The periodic and «app opened» run: builds the real pieces around [SourceSync]. */
class SourcesWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val c = applicationContext
        val store = PrefsSyncStore(c)
        if (!store.connected) return@withContext Result.success()
        val session = AlmacenSesion(c).leer() ?: return@withContext Result.success()   // signed out: nothing to upload to
        val api = ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), session))
        val uploader = Uploader { body ->
            when (val r = withContext(Dispatchers.IO) { api.subirActividades(body) }) {
                is SubidaActividades.Ok -> UploadResult.Ok(r.avisos.map { NewActivity(it.first, it.second) })
                is SubidaActividades.Reintentar -> UploadResult.Retry(r.codigo)
                is SubidaActividades.Rechazada -> UploadResult.Rejected(r.codigo)
            }
        }
        val sync = SourceSync(
            HealthConnectSource(c), store, uploader, ActivityNotifier(c),
            DeviceInfo(BuildConfig.VERSION_NAME, Build.VERSION.SDK_INT, Build.MODEL ?: ""),
        )
        // A failed run is retried by the next periodic tick (15 min); no extra backoff needed.
        DataRefresh.afterRun(sync.run())
        Result.success()
    }
}
