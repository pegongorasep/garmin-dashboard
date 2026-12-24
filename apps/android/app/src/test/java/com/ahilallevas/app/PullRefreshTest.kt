package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PullRefreshTest {
    @Test fun pullsOnlyAtTop() {
        assertTrue(PullRefresh.canPull(0, false))
        assertFalse(PullRefresh.canPull(5, false))
        assertFalse(PullRefresh.canPull(0, true))
    }

    @Test fun reloadsCurrentThenLastThenBase() {
        val base = "https://ahilallevas.com"
        assertEquals("https://ahilallevas.com/plan", PullRefresh.reloadTarget("https://ahilallevas.com/plan", "x", base))
        assertEquals("https://ahilallevas.com/hoy", PullRefresh.reloadTarget(null, "https://ahilallevas.com/hoy", base))
        assertEquals("https://ahilallevas.com/hoy", PullRefresh.reloadTarget("about:blank", "https://ahilallevas.com/hoy", base))
        assertEquals(base, PullRefresh.reloadTarget(null, null, base))
    }

    @Test fun reloadsAtOnceUnlessTheWebAcceptedTheRefresh() {
        assertFalse(PullRefresh.recargarYa("\"espera\""))
        assertTrue(PullRefresh.recargarYa("\"falta\""))
        assertTrue(PullRefresh.recargarYa("null"))
        assertTrue(PullRefresh.recargarYa(null))
    }

    @Test fun onlyATrueAnswerSkipsTheReload() {
        assertFalse(PullRefresh.recargarTras(true))
        assertTrue(PullRefresh.recargarTras(false))
    }
}
