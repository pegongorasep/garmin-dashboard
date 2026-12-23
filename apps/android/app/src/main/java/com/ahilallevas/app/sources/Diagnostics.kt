package com.ahilallevas.app.sources

/** The diagnostic that goes with each batch: scalars and short lists of text only, nothing personal (web/sources/standard.py `diagnostic`). */
object Diagnostics {
    /** The `permisos` list: short names, sorted. */
    fun permissions(granted: Set<String>): List<String> = granted.map { it.substringAfterLast('.') }.sorted().take(20)

    fun build(
        device: DeviceInfo,
        granted: Set<String>,
        background: Boolean,
        activities: List<StdActivity>,
        lastError: String?,
        sleep: SleepStats? = null,
    ): Map<String, Any> = buildMap {
        put("app", device.appVersion)
        put("android", device.android)
        put("modelo", device.model.take(60))
        put("permisos", permissions(granted))
        put("segundo_plano", if (background) "si" else "no")
        put("origenes", activities.groupingBy { it.app }.eachCount().entries.sortedByDescending { it.value }.take(10)
            .map { "${it.key.takeLast(70)}:${it.value}" })
        activities.filter { it.hr.isNotEmpty() }.maxByOrNull { it.start }?.hrPerMinute()
            ?.let { put("fc_por_min", Math.round(it * 10) / 10.0) }
        put("actividades", activities.size)
        if (activities.any { it.segments > 0 }) {
            put("segmentos", activities.sumOf { it.segments })
            put("segmentos_pausa", activities.sumOf { it.pauseSegments })
        }
        if (sleep != null) {
            put("sueno_sesiones", sleep.sessions)
            put("sueno_tipos", sleep.types)
            put("sueno_origenes", sleep.origins)
            put("vfc_muestras", sleep.samples)
        }
        if (lastError != null) put("error", lastError.take(80))
    }
}
