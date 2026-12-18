package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class InicioTest {
    private val base = "https://ahilallevas.com"

    @Test fun pantallaInicialSegunSesion() {
        assertEquals(Pantalla.ENTRADA, Inicio.pantallaInicial(null))
        assertEquals(Pantalla.ENTRADA, Inicio.pantallaInicial(""))
        assertEquals(Pantalla.WEB, Inicio.pantallaInicial("abc"))
    }

    @Test fun cookieAppMarcaAndroidYVersion() {
        val c = Inicio.cookieApp("1.2", base)
        assertTrue(c.startsWith("ahi_app=android/1.2;") && c.contains("HttpOnly") && c.contains("Secure"))
        assertFalse(Inicio.cookieApp("1.2", "http://10.0.2.2:8000").contains("Secure"))
    }

    @Test fun cookieSecureSoloEnHttps() {
        val c = Inicio.cookie("v", base)
        assertEquals("sesion=v; Path=/; Max-Age=5184000; HttpOnly; SameSite=Lax; Secure", c)
        assertFalse(Inicio.cookie("v", "http://10.0.2.2:8000").contains("Secure"))
    }

    @Test fun correoYCodigo() {
        assertTrue(Inicio.correoValido(" a@b.com "))
        assertFalse(Inicio.correoValido("a@b"))
        assertFalse(Inicio.correoValido("hola"))
        assertEquals("123456", Inicio.soloCodigo("12 3a456789"))
    }

    @Test fun detectaEntrar() {
        assertTrue(Inicio.esEntrar("https://ahilallevas.com/entrar", base))
        assertTrue(Inicio.esEntrar("https://ahilallevas.com/entrar?x=1", base))
        assertFalse(Inicio.esEntrar("https://ahilallevas.com/entrar-no", base))
        assertFalse(Inicio.esEntrar("https://ahilallevas.com/", base))
        assertFalse(Inicio.esEntrar("https://otro.com/entrar", base))
        assertFalse(Inicio.esEntrar(null, base))
    }
}
