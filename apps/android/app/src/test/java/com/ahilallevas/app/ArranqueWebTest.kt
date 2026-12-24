package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ArranqueWebTest {
    @Test fun splashWaitsWhileTheScreenIsUnknown() {
        assertTrue(ArranqueWeb.mantener(pantallaDefinida = false, enWeb = false, webPintada = false, agotado = false))
    }

    @Test fun splashWaitsForTheWebPaintOnlyOnTheWebScreen() {
        assertTrue(ArranqueWeb.mantener(true, true, false, false))
        assertFalse(ArranqueWeb.mantener(true, true, true, false))
        assertFalse(ArranqueWeb.mantener(true, false, false, false))   // native sign-in: nothing to wait for
    }

    @Test fun theTimeoutAlwaysReleasesTheSplash() {
        assertFalse(ArranqueWeb.mantener(false, false, false, true))
        assertFalse(ArranqueWeb.mantener(true, true, false, true))
    }

    @Test fun onlyTrueMeansPainted() {
        assertTrue(ArranqueWeb.pintada("true"))
        assertTrue(ArranqueWeb.pintada(" true "))
        assertFalse(ArranqueWeb.pintada("false"))
        assertFalse(ArranqueWeb.pintada("null"))
        assertFalse(ArranqueWeb.pintada(null))
    }

    @Test fun limitIsTwoAndAHalfSeconds() = assertEquals(2500L, ArranqueWeb.LIMITE_MS)

    @Test fun capCountsFromTheActivityStartOnAClock() {
        assertFalse(ArranqueWeb.agotado(10_000L, 12_499L))
        assertTrue(ArranqueWeb.agotado(10_000L, 12_500L))
        assertTrue(ArranqueWeb.agotado(10_000L, 30_000L))   // a main thread that was busy for 20 s still ends the wait at once
    }

    @Test fun probeIgnoresTheBlankPage() = assertTrue(ArranqueWeb.SONDA.contains("https?:"))
}
