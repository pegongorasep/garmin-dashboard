package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PushTest {
    private val base = "https://ahilallevas.com"

    @Test fun sinUrlNoNavega() = assertNull(Push.destino(null, base))
    @Test fun rutaRelativa() = assertEquals("$base/grupo/3", Push.destino("/grupo/3", base))
    @Test fun urlDelMismoSitio() = assertEquals("$base/chat?x=1", Push.destino("$base/chat?x=1", base))
    @Test fun otroSitioVaALaBase() = assertEquals(base, Push.destino("https://malo.com/x", base))
    @Test fun esquemaRaroVaALaBase() = assertEquals(base, Push.destino("intent://x", base))
    @Test fun dobleBarraVaALaBase() = assertEquals(base, Push.destino("//malo.com/x", base))
    @Test fun baseConBarraFinal() = assertEquals("$base/hoy", Push.destino("/hoy", "$base/"))

    @Test fun tagVacioEsNulo() {
        assertNull(Push.tagDe(mapOf("tag" to " ")))
        assertEquals("chat-1", Push.tagDe(mapOf("tag" to "chat-1")))
        assertNull(Push.tagDe(emptyMap()))
    }

    @Test fun textoVacioNoSeMuestra() {
        assertNull(Push.textoDe(null, ""))
        assertEquals("T" to "", Push.textoDe("T", null))
    }

    @Test fun cuerposDelContrato() {
        val a = ApiApp.cuerpoDispositivo("abc", true)
        assertEquals("abc", a.getString("token_fcm"))
        assertEquals("android", a.getString("plataforma"))
        assertEquals(2, a.length())
        val b = ApiApp.cuerpoDispositivo("abc", false)
        assertEquals(1, b.length())
        assertEquals("abc", b.getString("token_fcm"))
    }
}
