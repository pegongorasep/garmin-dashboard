package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TemaAppTest {
    @Test fun temaValidoDistintoSeAplica() {
        assertEquals("light", TemaApp.decidir("light", false))
        assertEquals("dark", TemaApp.decidir(" DARK ", true))
    }

    @Test fun igualAlActualNoHaceNada() {
        assertNull(TemaApp.decidir("dark", false))
        assertNull(TemaApp.decidir("light", true))
    }

    @Test fun invalidoSeIgnora() {
        assertNull(TemaApp.decidir(null, false))
        assertNull(TemaApp.decidir("", true))
        assertNull(TemaApp.decidir("claro", false))
        assertNull(TemaApp.decidir("auto", true))
    }

    @Test fun nothingSavedFollowsSystemAndSavedWins() {
        assertEquals(true, TemaApp.inicialClaro(null, true))
        assertEquals(false, TemaApp.inicialClaro(null, false))
        assertEquals(false, TemaApp.inicialClaro("dark", true))
        assertEquals(true, TemaApp.inicialClaro("light", false))
    }
}
