package com.ahilallevas.app

import android.view.HapticFeedbackConstants

/**
 * `AhiApp.vibra(kind)`: what each kind of haptic does. Pure so it can be unit tested; [paso] lists are played by PuenteJs.
 * Uses `View.performHapticFeedback` predefined constants: no VIBRATE permission, and the system's touch-feedback
 * setting is respected (with it off, nothing vibrates).
 */
object Haptica {
    /** One pulse: a [HapticFeedbackConstants] value and how long after the call it plays. */
    data class Paso(val constante: Int, val retrasoMs: Long)

    private const val CONFIRM_MIN_SDK = 30

    /** The pulses for [tipo] ("toque" | "listo" | "festejo") on this [sdk]; empty for anything else (ignored). */
    fun pasos(tipo: String?, sdk: Int): List<Paso> {
        val listo = if (sdk >= CONFIRM_MIN_SDK) HapticFeedbackConstants.CONFIRM else HapticFeedbackConstants.LONG_PRESS
        return when (tipo) {
            "toque" -> listOf(Paso(HapticFeedbackConstants.KEYBOARD_TAP, 0))
            "listo" -> listOf(Paso(listo, 0))
            "festejo" -> listOf(Paso(listo, 0), Paso(HapticFeedbackConstants.KEYBOARD_TAP, 120), Paso(listo, 240))
            else -> emptyList()
        }
    }
}
