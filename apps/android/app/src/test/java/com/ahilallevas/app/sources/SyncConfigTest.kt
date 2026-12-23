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

class SyncConfigTest {
    private val now = Instant.parse("2026-11-25T15:00:00Z")
    private val zone = ZoneId.of("America/Mexico_City")
    private val hc = FakeHc()
    private val store = FakeStore()
    private val bodies = mutableListOf<JSONObject>()
    private var answer: SyncConfig? = null
    private val uploader = Uploader { b -> bodies += JSONObject(b.toString()); UploadResult.Ok(emptyList(), answer?.rescan, answer) }

    private fun parse(fuentes: String, extra: String = "") = SyncConfig.parse(JSONObject("""{"fuentes": $fuentes $extra}"""))

    private fun run(sleepUploader: Uploader? = null) = runBlocking {
        SourceSync(hc, store, uploader, {}, DeviceInfo("0.1.0", 35, "Pixel"), { zone }, { now }, sleepUploader).run()
    }

    private fun session(id: String, daysAgo: Long = 0, minutes: Long = 30) = HcSession(
        id, now.minusSeconds(daysAgo * 86400), now.minusSeconds(daysAgo * 86400 - minutes * 60), ZoneOffset.UTC, ZoneOffset.UTC, 56, "com.x",
    )

    private fun connect() {
        run()
        bodies.clear()
    }

    @Test fun missingFuentesGivesTheCompiledDefaults() {
        val c = SyncConfig.parse(JSONObject("{}"))
        assertEquals(SyncConfig(), c)
        assertFalse(c.fromServer)
        assertTrue(c.activa)
        assertEquals(30, c.maxRescanDays)
        assertEquals(20, c.batch)
        assertEquals(15, c.periodicMinutes)
        assertEquals(25, c.minBpm)
        assertEquals(250, c.maxBpm)
    }

    @Test fun readsEveryNumberOfTheServer() {
        val c = parse("""{"activa": false, "max_dias_releer": 45, "lote": 10, "cada_min": 360, "fc_min": 30, "fc_max": 220, "extras": ["a"]}""")
        assertTrue(c.fromServer)
        assertFalse(c.activa)
        assertEquals(45, c.maxRescanDays)
        assertEquals(10, c.batch)
        assertEquals(360, c.periodicMinutes)
        assertEquals(30, c.minBpm)
        assertEquals(220, c.maxBpm)
        assertEquals(listOf("a"), c.extras)
    }

    @Test fun everyNumberIsClamped() {
        val high = parse("""{"max_dias_releer": 500, "lote": 500, "cada_min": 99999, "fc_min": 400, "fc_max": 900}""")
        assertEquals(90, high.maxRescanDays)
        assertEquals(50, high.batch)
        assertEquals(1440, high.periodicMinutes)
        val low = parse("""{"max_dias_releer": 0, "lote": -3, "cada_min": 1, "fc_min": 1, "fc_max": 21}""")
        assertEquals(1, low.maxRescanDays)
        assertEquals(1, low.batch)
        assertEquals(15, low.periodicMinutes)
        assertEquals(20, low.minBpm)
        assertEquals(21, low.maxBpm)
    }

    @Test fun badValuesFallBackToTheDefault() {
        val c = parse("""{"activa": "no", "max_dias_releer": "x", "lote": null, "cada_min": [1], "fc_min": {}, "fc_max": true, "extras": 5}""")
        assertEquals(SyncConfig().copy(fromServer = true), c)
    }

    @Test fun minBpmNotBelowMaxBpmBringsBackBothDefaults() {
        val c = parse("""{"fc_min": 200, "fc_max": 100}""")
        assertEquals(25, c.minBpm)
        assertEquals(250, c.maxBpm)
        assertEquals(25, parse("""{"fc_min": 120, "fc_max": 120}""").minBpm)
    }

    @Test fun unknownKeysAreIgnored() {
        val c = parse("""{"lote": 7, "algo_nuevo": {"x": 1}, "otro": [1, 2]}""", ""","raiz": 1""")
        assertEquals(7, c.batch)
        assertEquals(30, c.maxRescanDays)
    }

    @Test fun extrasKeepOnlyShortTextNames() {
        val c = parse("""{"extras": ["HKElevationAscended", 5, "", null, "${"x".repeat(81)}", "HKIndoorWorkout"]}""")
        assertEquals(listOf("HKElevationAscended", "HKIndoorWorkout"), c.extras)
    }

    @Test fun releerInsideFuentesWinsOverTheTopLevelOne() {
        val c = parse("""{"releer": {"id": 5, "dias": 10}}""", ""","releer": {"id": 3, "dias": 30}""")
        assertEquals(RescanRequest(5, 10), c.rescan)
    }

    @Test fun topLevelReleerIsTheFallback() {
        assertEquals(RescanRequest(3, 30), parse("{}", ""","releer": {"id": 3, "dias": 30}""").rescan)
        assertEquals(RescanRequest(3, 30), SyncConfig.parse(JSONObject("""{"releer": {"id": 3, "dias": 30}}""")).rescan)
        assertNull(parse("""{"releer": {"id": "x"}}""").rescan)
    }

    @Test fun theDiagnosticRequestIsRead() {
        assertEquals(4, parse("""{"diagnostico": {"id": 4}}""").diagnosticId)
        assertNull(parse("""{"diagnostico": {"id": "a"}}""").diagnosticId)
        assertNull(parse("""{"diagnostico": {"id": -1}}""").diagnosticId)
        assertNull(parse("{}").diagnosticId)
    }

    @Test fun theStoredFormReadsBackTheSameNumbers() {
        val c = parse("""{"activa": false, "max_dias_releer": 45, "lote": 10, "cada_min": 360, "fc_min": 30, "fc_max": 220, "extras": ["a"], "diagnostico": {"id": 3}}""")
        assertEquals(c.copy(rescan = null), SyncConfig.parse(JSONObject().put("fuentes", c.toJson())))
    }

    @Test fun theStoreAnswersCompiledDefaultsUntilTheServerSpeaks() {
        assertEquals(SyncConfig(), store.syncConfig)
    }

    @Test fun anAnswerWithFuentesIsKeptAndOneWithoutLeavesTheStoredOne() {
        answer = parse("""{"lote": 7}""")
        connect()
        assertEquals(7, store.syncConfig.batch)
        answer = SyncConfig.parse(JSONObject("{}"))
        hc.pages[store.token!!] = ChangesPage(listOf(HcChange.SessionUpsert(session("a"))), "n1", false)
        run()
        assertEquals(7, store.syncConfig.batch)
    }

    @Test fun theSyncUploadsInBatchesOfTheStoredSize() {
        store.syncConfig = SyncConfig(batch = 2)
        connect()
        hc.pages[store.token!!] = ChangesPage((1..5).map { HcChange.SessionUpsert(session("s$it")) }, "n1", false)
        run()
        assertEquals(listOf(2, 2, 1), bodies.map { it.getJSONArray("actividades").length() })
    }

    @Test fun theRescanWindowIsCappedByTheStoredDays() {
        store.syncConfig = SyncConfig(maxRescanDays = 7)
        connect()
        store.rescanSince = now.minusSeconds(20 * 86400)
        store.rescanAll = true
        run()
        assertEquals(now.minusSeconds(7 * 86400), hc.betweenAsked)
    }

    @Test fun heartRateIsKeptInsideTheStoredRange() {
        store.syncConfig = SyncConfig(minBpm = 40, maxBpm = 200)
        connect()
        hc.pages[store.token!!] = ChangesPage(listOf(HcChange.SessionUpsert(session("a"))), "n1", false)
        hc.samples = listOf(30L, 40L, 120L, 200L, 210L).mapIndexed { i, bpm -> HrSample(now.plusSeconds(i * 10L), bpm) }
        run()
        val bpm = bodies.first().getJSONArray("actividades").getJSONObject(0).getJSONArray("fc").let { a -> List(a.length()) { a.getJSONArray(it).getInt(1) } }
        assertEquals(listOf(40, 120, 200), bpm)
    }

    @Test fun killSwitchReadsNothingAndUploadsNothing() {
        connect()
        val token = store.token
        store.syncConfig = SyncConfig(activa = false)
        hc.pages[token!!] = ChangesPage(listOf(HcChange.SessionUpsert(session("a"))), "n1", false)
        hc.sleep = listOf(HcSleep(now.minusSeconds(28800), now, "com.x", listOf(HcStage(5, now.minusSeconds(28800), now))))
        val sleepBodies = mutableListOf<JSONObject>()
        val result = run(Uploader { b -> sleepBodies += b; UploadResult.Ok(emptyList()) })
        assertEquals(RunResult.Paused, result)
        assertTrue(bodies.isEmpty())
        assertTrue(sleepBodies.isEmpty())
        assertNull(hc.sleepAsked)
        assertNull(hc.betweenAsked)
        assertEquals(token, store.token)
        assertTrue(store.connected)
    }

    @Test fun killSwitchTurnedOffAgainReadsTheChangesThatWaited() {
        connect()
        val token = store.token!!
        store.syncConfig = SyncConfig(activa = false)
        hc.pages[token] = ChangesPage(listOf(HcChange.SessionUpsert(session("a"))), "n1", false)
        run()
        store.syncConfig = SyncConfig(activa = true)
        run()
        assertEquals(listOf("a"), bodies.flatMap { b -> b.getJSONArray("actividades").let { a -> List(a.length()) { a.getJSONObject(it).getString("id") } } })
    }

    @Test fun theVersionCheckKeepsTheConfigAndAsksForASyncOnlyWhenActive() {
        connect()
        val body = """{"accion": "nada", "fuentes": {"activa": false, "lote": 9, "releer": {"id": 5, "dias": 10}}}"""
        assertFalse(VersionOrders.fromVersionBody(store, body, now))   // paused: nothing to start
        assertFalse(store.syncConfig.activa)
        assertEquals(9, store.syncConfig.batch)
        assertEquals(5, store.rescanId)   // the order is still remembered for when it is on again
        val on = """{"accion": "nada", "fuentes": {"activa": true, "lote": 9, "releer": {"id": 6, "dias": 10}}}"""
        assertTrue(VersionOrders.fromVersionBody(store, on, now))
        assertTrue(store.syncConfig.activa)
    }

    @Test fun theVersionCheckWithoutFuentesKeepsTheStoredConfig() {
        store.syncConfig = SyncConfig(batch = 9)
        assertFalse(VersionOrders.fromVersionBody(store, """{"accion": "nada"}""", now))
        assertEquals(9, store.syncConfig.batch)
        assertFalse(VersionOrders.fromVersionBody(store, "not json", now))
        assertEquals(9, store.syncConfig.batch)
    }
}
