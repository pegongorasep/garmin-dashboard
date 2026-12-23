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
import java.time.ZoneOffset

class ServerRescanTest {
    private val now = Instant.parse("2026-11-25T15:00:00Z")
    private val zone = ZoneId.of("America/Mexico_City")
    private val hc = FakeHc()
    private val store = FakeStore()
    private val bodies = mutableListOf<JSONObject>()
    private var rescan: RescanRequest? = null
    private val uploader = Uploader { b -> bodies += JSONObject(b.toString()); UploadResult.Ok(emptyList(), rescan) }

    private fun run() = runBlocking {
        SourceSync(hc, store, uploader, {}, DeviceInfo("0.1.0", 35, "Pixel"), { zone }, { now }).run()
    }

    private fun old(id: String, daysAgo: Long) = HcSession(
        id, now.minusSeconds(daysAgo * 86400), now.minusSeconds(daysAgo * 86400 - 1800), ZoneOffset.UTC, ZoneOffset.UTC, 56, "com.x",
    )

    private var fresh = 0

    /** A run with one new workout: only an upload gets an answer from the server, and the answer carries `releer`. */
    private fun runWithNewWorkout() {
        hc.pages[store.token!!] = ChangesPage(listOf(HcChange.SessionUpsert(old("new${fresh++}", 0))), "next${fresh}", false)
        run()
    }

    private fun activityIds() = bodies.flatMap { b -> b.optJSONArray("actividades")?.let { a -> List(a.length()) { a.getJSONObject(it).getString("id") } } ?: emptyList() }

    @Test fun firstConnectionStoresTheIdAndDoesNotRescan() {
        rescan = RescanRequest(1, 30)
        hc.all = listOf(old("a", 5))
        run()
        assertEquals(1, store.rescanId)
        assertNull(store.rescanSince)
        assertFalse(store.rescanAll)
        assertTrue(activityIds().isEmpty())
        assertNull(hc.betweenAsked)
    }

    @Test fun higherIdReReadsPastSessionsAtOnce() {
        rescan = RescanRequest(1, 30)
        run()
        bodies.clear()
        hc.all = listOf(old("a", 5), old("b", 20))   // not modified: only the full-window read finds them
        hc.modified = emptyList()
        rescan = RescanRequest(2, 10)
        runWithNewWorkout()
        assertEquals(2, store.rescanId)
        assertEquals(setOf("new0", "a", "b"), activityIds().toSet())
        assertEquals(now.minusSeconds(10 * 86400), hc.betweenAsked)
        assertNull(store.rescanSince)
        assertFalse(store.rescanAll)
    }

    @Test fun anOrderThatArrivesFromTheVersionCheckDuringARunIsNotLost() {
        rescan = RescanRequest(1, 30)
        run()
        bodies.clear()
        // The version check obeys a new order while this run is uploading: the run must not clear it when it finishes.
        val racing = Uploader { b -> bodies += JSONObject(b.toString()); RescanRule.apply(store, RescanRequest(2, 30), now); UploadResult.Ok(emptyList(), null) }
        hc.pages[store.token!!] = ChangesPage(listOf(HcChange.SessionUpsert(old("new", 0))), "next", false)
        runBlocking { SourceSync(hc, store, racing, {}, DeviceInfo("0.1.0", 35, "Pixel"), { zone }, { now }).run() }
        assertEquals(now.minusSeconds(30 * 86400), store.rescanSince)
        assertTrue(store.rescanAll)
    }

    @Test fun sameIdDoesNothing() {
        rescan = RescanRequest(3, 30)
        run()
        bodies.clear()
        hc.all = listOf(old("a", 5))
        runWithNewWorkout()
        runWithNewWorkout()
        assertEquals(listOf("new0", "new1"), activityIds())
        assertNull(hc.betweenAsked)
        assertEquals(3, store.rescanId)
    }

    @Test fun answerWithoutReleerDoesNothing() {
        rescan = null
        run()
        hc.all = listOf(old("a", 5))
        runWithNewWorkout()
        assertNull(store.rescanId)
        assertEquals(listOf("new0"), activityIds())
        assertNull(hc.betweenAsked)
    }

    @Test fun obeyingOnceDoesNotLoop() {
        rescan = RescanRequest(1, 30)
        run()
        bodies.clear()
        hc.all = listOf(old("a", 5))
        rescan = RescanRequest(2, 30)
        runWithNewWorkout()
        assertEquals(setOf("new0", "a"), activityIds().toSet())
        bodies.clear()
        hc.betweenAsked = null
        runWithNewWorkout()   // the server keeps answering id 2
        assertEquals(listOf("new1"), activityIds())
        assertNull(hc.betweenAsked)
    }

    @Test fun neverReadsFromBeforeTheConnection() {
        rescan = RescanRequest(1, 30)
        run()
        store.connectedAt = now.minusSeconds(3 * 86400)
        hc.all = emptyList()
        rescan = RescanRequest(2, 30)
        runWithNewWorkout()
        assertEquals(now.minusSeconds(3 * 86400), hc.betweenAsked)
    }

    @Test fun disconnectForgetsTheId() {
        rescan = RescanRequest(4, 30)
        run()
        ConnectionLifecycle.disconnect(store)
        assertNull(store.rescanId)
        assertFalse(store.rescanAll)
    }
}

class VersionRescanTest {
    private val now = Instant.parse("2026-11-25T15:00:00Z")
    private val store = FakeStore().also { it.token = "t1"; it.connected = true }
    private fun body(id: Int) = """{"accion":"nada","build":9,"releer":{"id":$id,"dias":14}}"""

    @Test fun higherIdSetsTheRescanAndAsksForARun() {
        store.rescanId = 1
        assertTrue(RescanRule.fromVersionBody(store, body(2), now))
        assertEquals(2, store.rescanId)
        assertEquals(now.minusSeconds(14 * 86400), store.rescanSince)
        assertTrue(store.rescanAll)
    }

    @Test fun noStoredIdCountsAsHigher() {
        assertTrue(RescanRule.fromVersionBody(store, body(1), now))
        assertEquals(1, store.rescanId)
    }

    @Test fun sameIdDoesNothing() {
        store.rescanId = 2
        assertFalse(RescanRule.fromVersionBody(store, body(2), now))
        assertNull(store.rescanSince)
        assertFalse(store.rescanAll)
    }

    @Test fun notConnectedDoesNothingAndDoesNotStoreTheId() {
        store.token = null
        assertFalse(RescanRule.fromVersionBody(store, body(5), now))
        assertNull(store.rescanId)
        store.token = "t1"
        store.connected = false
        assertFalse(RescanRule.fromVersionBody(store, body(5), now))
        assertNull(store.rescanId)
    }

    @Test fun missingOrBrokenAnswerDoesNothing() {
        assertFalse(RescanRule.fromVersionBody(store, """{"accion":"nada"}""", now))
        assertFalse(RescanRule.fromVersionBody(store, "nope", now))
        assertNull(store.rescanId)
    }

    @Test fun keepsAnEarlierPendingRescan() {
        val earlier = now.minusSeconds(20 * 86400)
        store.rescanSince = earlier
        assertTrue(RescanRule.fromVersionBody(store, body(1), now))
        assertEquals(earlier, store.rescanSince)
    }
}
