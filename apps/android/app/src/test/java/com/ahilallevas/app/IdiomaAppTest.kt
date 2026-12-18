package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class IdiomaAppTest {
    @Test fun codigoValidoDistintoSeAplica() {
        assertEquals("es", IdiomaApp.decidir("es", "en"))
        assertEquals("en", IdiomaApp.decidir(" EN ", null))
    }

    @Test fun igualAlActualNoHaceNada() {
        assertNull(IdiomaApp.decidir("es", "es"))
        assertNull(IdiomaApp.decidir("en", "en-US"))
    }

    @Test fun invalidoSeIgnora() {
        assertNull(IdiomaApp.decidir(null, "en"))
        assertNull(IdiomaApp.decidir("", "en"))
        assertNull(IdiomaApp.decidir("fr", "en"))
        assertNull(IdiomaApp.decidir("es-MX", "en"))
    }
}
