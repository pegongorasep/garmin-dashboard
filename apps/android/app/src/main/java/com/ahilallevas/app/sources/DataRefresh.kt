package com.ahilallevas.app.sources

/**
 * Tells the open page to quietly re-fetch its data after a native sync changed something on the server (F4c).
 * The main activity sets [listener] while it is resumed (it runs `AhiDatos.refrescar()` in the WebView); with no page open nothing happens.
 */
object DataRefresh {
    @Volatile var listener: (() -> Unit)? = null

    /** Only a run that uploaded or deleted something (or new resting heart rate, sleep or HRV) changes what the page shows. */
    fun changedData(result: RunResult): Boolean = result is RunResult.Done && (result.sent > 0 || result.deleted > 0 || result.resting > 0 || result.sleep)

    fun afterRun(result: RunResult) {
        if (changedData(result)) listener?.invoke()
    }
}
