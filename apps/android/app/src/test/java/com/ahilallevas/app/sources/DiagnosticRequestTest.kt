package com.ahilallevas.app.sources

import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

class DiagnosticRequestTest {
    private val now = Instant.parse("2026-11-25T15:00:00Z")
    private val zone = ZoneId.of("America/Mexico_City")
    private val hc = FakeHc()
    private val store = FakeStore()
    private val bodies = mutableListOf<JSONObject>()
    private var diagnosticId: Int? = null
    private var failNext = false
    private val uploader = Uploader { b ->
        bodies += JSONObject(b.toString())
        if (failNext) UploadResult.Retry("http_500") else UploadResult.Ok(emptyList(), null, answer())
    }

    private fun answer(): SyncConfig = SyncConfig.parse(
        JSONObject().put("fuentes", JSONObject().apply { diagnosticId?.let { put("diagnostico", JSONObject().put("id", it)) } }),
    )

    private fun run() = runBlocking {
        SourceSync(hc, store, uploader, {}, DeviceInfo("0.1.0", 35, "Pixel"), { zone }, { now }).run()
    }

    /** The first run only takes the token; later runs with the same answers upload what is pending. */
    private fun connect() {
        run()
        bodies.clear()
    }

    private var fresh = 0

    /** A run with one new workout: only an upload gets an answer from the server, and the answer carries `fuentes`. */
    private fun runWithNewWorkout() {
        val id = "w${fresh++}"
        val session = HcSession(id, now, now.plusSeconds(1800), null, null, 56, "com.x")
        hc.pages[store.token!!] = ChangesPage(listOf(HcChange.SessionUpsert(session)), "next$fresh", false)
        run()
    }

    private fun diagnosticOnly() = bodies.filter { it.has("diagnostico") && (it.optJSONArray("actividades")?.length() ?: 0) == 0 }

    @Test fun firstConnectionOnlyStoresTheId() {
        diagnosticId = 4
        run()
        assertEquals(4, store.diagnosticId)
        assertEquals(1, bodies.size)   // the connection diagnostic that always goes
        run()
        assertEquals(1, bodies.size)
    }

    @Test fun higherIdSendsOneDiagnosticOnlyUploadNow() {
        diagnosticId = 1
        connect()
        diagnosticId = 2
        runWithNewWorkout()
        assertEquals(2, store.diagnosticId)
        assertEquals(1, diagnosticOnly().size)
        val sent = diagnosticOnly().first()
        assertEquals("hc", sent.getString("fuente"))
        assertEquals("0.1.0", sent.getJSONObject("diagnostico").getString("app"))
        assertEquals(0, sent.getJSONArray("actividades").length())
    }

    @Test fun theIdIsStoredOnlyWhenTheSendSucceeded() {
        diagnosticId = 1
        connect()
        diagnosticId = 2
        store.syncConfig = store.syncConfig.copy(diagnosticId = 2)
        failNext = true
        run()
        assertEquals(1, store.diagnosticId)
        failNext = false
        run()
        assertEquals(2, store.diagnosticId)
    }

    @Test fun sameIdOrNoIdSendsNothing() {
        diagnosticId = 3
        connect()
        runWithNewWorkout()
        assertTrue(diagnosticOnly().isEmpty())
        diagnosticId = null
        store.syncConfig = SyncConfig()
        runWithNewWorkout()
        assertTrue(diagnosticOnly().isEmpty())
        assertEquals(3, store.diagnosticId)
    }

    @Test fun obeyingOnceDoesNotLoop() {
        diagnosticId = 1
        connect()
        diagnosticId = 2
        runWithNewWorkout()
        runWithNewWorkout()
        runWithNewWorkout()
        assertEquals(1, diagnosticOnly().size)
    }

    @Test fun theVersionCheckAsksForASyncWhenTheIdIsHigher() {
        diagnosticId = 1
        connect()
        val body = """{"accion": "nada", "fuentes": {"diagnostico": {"id": 2}}}"""
        assertTrue(VersionOrders.fromVersionBody(store, body, now))
        assertEquals(1, store.diagnosticId)   // stored only once the diagnostic went out
        diagnosticId = 2
        run()
        assertEquals(2, store.diagnosticId)
        assertEquals(1, diagnosticOnly().size)
        assertFalse(VersionOrders.fromVersionBody(store, body, now))
    }

    @Test fun theVersionCheckOfAFreshConnectionOnlyStoresTheId() {
        store.connected = true
        assertFalse(VersionOrders.fromVersionBody(store, """{"fuentes": {"diagnostico": {"id": 7}}}""", now))
        assertNull(store.diagnosticId)
        store.token = "t1"
        store.diagnosticId = 7
        assertFalse(VersionOrders.fromVersionBody(store, """{"fuentes": {"diagnostico": {"id": 7}}}""", now))
    }

    @Test fun theKillSwitchHoldsTheDiagnosticBack() {
        diagnosticId = 1
        connect()
        store.syncConfig = SyncConfig(activa = false, diagnosticId = 2)
        assertEquals(RunResult.Paused, run())
        assertTrue(bodies.isEmpty())
        assertEquals(1, store.diagnosticId)
    }

    @Test fun resetForgetsTheId() {
        store.diagnosticId = 5
        store.reset()
        assertNull(store.diagnosticId)
    }
}
