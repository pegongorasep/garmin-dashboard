package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EnlacesAppTest {
    private val base = "https://ahilallevas.com"

    @Test fun groupInviteOpens() {
        assertEquals("https://ahilallevas.com/grupos/unirse/abc-1_X", EnlacesApp.destino("https://ahilallevas.com/grupos/unirse/abc-1_X", base))
    }

    @Test fun debugBaseSwapsOriginKeepsQuery() {
        assertEquals("http://10.0.2.2:8000/grupos/unirse/abc?x=1", EnlacesApp.destino("https://ahilallevas.com/grupos/unirse/abc?x=1", "http://10.0.2.2:8000/"))
    }

    @Test fun otherPathsAreNotOurs() {
        for (p in listOf("/entrar", "/entrar/liga/abc", "/oauth/authorize", "/mcp", "/admin", "/api/app/x", "/invitacion/abc", "/", "/grupos/unirse/", "/grupos/unirse", "/grupos/unirse/../../admin"))
            assertNull(p, EnlacesApp.destino("https://ahilallevas.com$p", base))
    }

    @Test fun otherHostsAndSchemesAreNotOurs() {
        assertNull(EnlacesApp.destino("https://evil.com/grupos/unirse/abc", base))
        assertNull(EnlacesApp.destino("https://ahilallevas.com.evil.com/grupos/unirse/abc", base))
        assertNull(EnlacesApp.destino("http://ahilallevas.com/grupos/unirse/abc", base))
        assertNull(EnlacesApp.destino("https://user@ahilallevas.com/grupos/unirse/abc", base))
        assertNull(EnlacesApp.destino("https://ahilallevas.com:8443/grupos/unirse/abc", base))
        assertNull(EnlacesApp.destino(null, base))
    }
}
