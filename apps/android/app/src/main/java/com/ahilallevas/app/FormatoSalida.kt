package com.ahilallevas.app

import java.util.Locale
import kotlin.math.max

/** Distance system of the outing screen. The web will decide it (like language); only KM is wired today. */
enum class DistanceUnit(val metersPerUnit: Double) {
    KM(1000.0),
    MILES(1609.344),
}

/** Textos de números (sin recursos: unidades y formato de reloj). */
object FormatoSalida {
    fun distancia(m: Double, unit: DistanceUnit = DistanceUnit.KM): String =
        String.format(Locale.US, "%.2f", m / unit.metersPerUnit)

    fun unidadDistancia(unit: DistanceUnit = DistanceUnit.KM): String = if (unit == DistanceUnit.KM) "km" else "mi"

    fun unidadRitmo(unit: DistanceUnit = DistanceUnit.KM): String = "/" + unidadDistancia(unit)

    fun tiempo(ms: Long): String {
        val s = max(ms, 0L) / 1000
        val h = s / 3600
        val m = (s % 3600) / 60
        val seg = s % 60
        return if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, seg)
        else String.format(Locale.US, "%02d:%02d", m, seg)
    }

    const val SIN_RITMO = "–:––"

    /** m:ss of a pace given in seconds per km, expressed per [unit]; "–:––" when unknown. */
    fun ritmoOVacio(sKm: Double?, unit: DistanceUnit = DistanceUnit.KM): String =
        if (sKm == null) SIN_RITMO else ritmo(sKm, unit)

    fun parcialKm(ms: Long, unit: DistanceUnit = DistanceUnit.KM): String = ritmo(ms / 1000.0, unit)

    /** [sKm] is always seconds per km; one mile takes 1.609344 times as long. */
    fun ritmo(sKm: Double, unit: DistanceUnit = DistanceUnit.KM): String {
        val s = (sKm * unit.metersPerUnit / 1000.0).toInt()
        return String.format(Locale.US, "%d:%02d", s / 60, s % 60)
    }

    fun notificacion(m: Double, ms: Long, unit: DistanceUnit = DistanceUnit.KM): String =
        String.format(Locale.US, "%.1f %s · %d min", m / unit.metersPerUnit, unidadDistancia(unit), max(ms, 0L) / 60_000)
}
