package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UrlsTest {
    private val base = "https://ahilallevas.com"

    @Test fun mismoDominioEsInterno() {
        assertTrue(Urls.esInterna("https://ahilallevas.com/plan", base))
        assertTrue(Urls.esInterna("https://AhiLaLlevas.com/", base))
    }

    @Test fun otroDominioEsExterno() {
        assertFalse(Urls.esInterna("https://garmin.com/x", base))
        assertFalse(Urls.esInterna("https://ahilallevas.com.malo.com/", base))
        assertFalse(Urls.esInterna("https://www.ahilallevas.com/", base))
    }

    @Test fun otroEsquemaEsExterno() {
        assertFalse(Urls.esInterna("http://ahilallevas.com/", base))
        assertFalse(Urls.esInterna("mailto:a@b.com", base))
        assertFalse(Urls.esInterna("intent://x#Intent;end", base))
    }

    @Test fun urlRotaEsExterna() {
        assertFalse(Urls.esInterna("no es url", base))
        assertFalse(Urls.esInterna("", base))
    }

    @Test fun baseDeDebugConPuerto() {
        val local = "http://10.0.2.2:8000"
        assertTrue(Urls.esInterna("http://10.0.2.2:8000/data.json", local))
        assertFalse(Urls.esInterna("http://10.0.2.2:9000/", local))
    }

    @Test fun puenteSoloEnElSitio() {
        assertTrue(Urls.puedeUsarPuente("https://ahilallevas.com/hoy", base))
        assertFalse(Urls.puedeUsarPuente("https://otro.com/", base))
        assertFalse(Urls.puedeUsarPuente(null, base))
    }

    @Test fun userAgentLlevaLaMarca() {
        assertEquals(
            "Mozilla/5.0 Chrome/1 AhiLaLlevasApp/0.1.0 (android)",
            Urls.userAgent("Mozilla/5.0 Chrome/1", "0.1.0"),
        )
    }
}
