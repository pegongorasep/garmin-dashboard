package com.ahilallevas.app

import android.view.HapticFeedbackConstants
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HapticaTest {
    @Test fun toqueIsOneLightTap() {
        assertEquals(listOf(Haptica.Paso(HapticFeedbackConstants.KEYBOARD_TAP, 0)), Haptica.pasos("toque", 34))
    }

    @Test fun listoUsesConfirmWhereItExists() {
        assertEquals(listOf(Haptica.Paso(HapticFeedbackConstants.CONFIRM, 0)), Haptica.pasos("listo", 30))
        assertEquals(listOf(Haptica.Paso(HapticFeedbackConstants.LONG_PRESS, 0)), Haptica.pasos("listo", 26))
    }

    @Test fun festejoIsLongerThanListo() {
        val pasos = Haptica.pasos("festejo", 34)
        assertEquals(3, pasos.size)
        assertTrue(pasos.last().retrasoMs > Haptica.pasos("listo", 34).last().retrasoMs)
        assertEquals(pasos.sortedBy { it.retrasoMs }, pasos)
    }

    @Test fun unknownKindsAreIgnored() {
        assertTrue(Haptica.pasos("otro", 34).isEmpty())
        assertTrue(Haptica.pasos("", 34).isEmpty())
        assertTrue(Haptica.pasos(null, 34).isEmpty())
        assertTrue(Haptica.pasos("TOQUE", 34).isEmpty())
    }
}
