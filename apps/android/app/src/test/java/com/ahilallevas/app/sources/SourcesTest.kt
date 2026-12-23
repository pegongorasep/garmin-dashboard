package com.ahilallevas.app.sources

import androidx.health.connect.client.records.ExerciseSessionRecord as E
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset

private val T0 = Instant.parse("2026-11-25T13:00:00Z")   // 07:00 in UTC-6
private val NOW = Instant.parse("2026-11-25T15:00:00Z")
private val MX = ZoneOffset.ofHours(-6)
private val ZONE = ZoneId.of("America/Mexico_City")
private const val GARMIN = "com.garmin.android.apps.connectmobile"

private fun session(id: String = "s1", type: Int = E.EXERCISE_TYPE_RUNNING, minutes: Long = 30, start: Instant = T0, origin: String = GARMIN) =
    HcSession(id, start, start.plusSeconds(minutes * 60), MX, MX, type, origin)

private fun hr(vararg secs: Pair<Long, Long>, start: Instant = T0) = secs.map { HrSample(start.plusSeconds(it.first), it.second) }

class FakeStore : SyncStore {
    override var connected = true
    override var token: String? = null
    override var tokenKinds: String? = null
    override var sentIds: List<String> = emptyList()
    override var rescanSince: Instant? = null
    override var rescanAll: Boolean = false
    override var rescanId: Int? = null
    override var syncConfig: SyncConfig = SyncConfig()
    override var diagnosticId: Int? = null
    override var lastSuccess: Instant? = null
    override var lastError: String? = null
    override var lastReportedError: String? = null
    override var connectedAt: Instant? = null
    override var origins: List<String> = emptyList()
    override var connectionKey: String? = null
    override var offered: Boolean = false
    override var sleepSent: Boolean = false
    override var sleepKinds: String? = null
    override var sleepSignature: String? = null
    override var sleepDiagnostic: String? = null
    override var sleepLastSuccess: Instant? = null
    override var sleepError: String? = null
    override var reportedPermissions: String? = null
}

class FakeHc : HcGateway {
    var available = true
    var granted: Set<String> = Permissions.ALL
    var tokens = 0
    val pages = mutableMapOf<String, ChangesPage>()
    var distance: Double? = 5000.0
    var samples: List<HrSample> = emptyList()
    var overlapping: List<HcSession> = emptyList()
    var modified: List<HcSession> = emptyList()
    var resting: List<HcResting> = emptyList()
    var modifiedAsked: Instant? = null
    var all: List<HcSession> = emptyList()
    var betweenAsked: Instant? = null
    override suspend fun sessionsBetween(from: Instant, to: Instant): List<HcSession> { betweenAsked = from; return all }
    override fun available() = available
    override suspend fun granted() = granted
    override suspend fun newToken(kinds: Set<Kind>) = "t${++tokens}"
    override suspend fun changes(token: String) = pages[token] ?: ChangesPage(emptyList(), token, false)
    override suspend fun distanceM(s: HcSession) = distance
    override suspend fun heartSamples(s: HcSession) = samples
    override suspend fun sessionsOverlapping(origin: String, from: Instant, to: Instant) = overlapping
    override suspend fun sessionsModifiedSince(since: Instant, now: Instant): List<HcSession> { modifiedAsked = since; return modified }
    override suspend fun restingSince(since: Instant, now: Instant) = resting
    var sleep: List<HcSleep> = emptyList()
    var hrv: List<HcHrv> = emptyList()
    var sleepError: Exception? = null
    var sleepAsked: Instant? = null
    override suspend fun sleepSessions(from: Instant, to: Instant): List<HcSleep> {
        sleepError?.let { throw it }
        sleepAsked = from
        return sleep
    }
    override suspend fun hrvSamples(from: Instant, to: Instant): List<HcHrv> { sleepAsked = from; return hrv }
}

class ConverterTest {
    @Test fun runWithHeartRateAndOffsets() {
        val a = StandardConverter.activity(session(), 5000.4, hr(0L to 100L, 60L to 140L, 1800L to 160L), ZONE, NOW)!!
        assertEquals("2026-11-25T07:00:00-06:00", a.start)
        assertEquals("2026-11-25T07:30:00-06:00", a.end)
        assertEquals("America/Mexico_City", a.zone)
        assertEquals("correr", a.type)
        assertEquals(5000L, a.distanceM)
        assertEquals(1800L, a.durationS)
        assertEquals(GARMIN, a.app)
        assertEquals(listOf(0L to 100, 60L to 140, 1800L to 160), a.hr)
        assertEquals(133, a.hrAvg)
        assertEquals(160, a.hrMax)
        val j = a.json()
        assertEquals("s1", j.getString("id"))
        assertEquals(60, j.getJSONArray("fc").getJSONArray(1).getInt(0))
    }

    @Test fun offsetFallsBackToTheZone() {
        val s = session().copy(startOffset = null, endOffset = null)
        assertEquals("2026-11-25T07:00:00-06:00", StandardConverter.activity(s, 5000.0, emptyList(), ZONE, NOW)!!.start)
    }

    @Test fun heartSamplesOutsideOrInvalidAreDropped() {
        val a = StandardConverter.activity(session(), 5000.0, hr(-5L to 100L, 10L to 10L, 20L to 300L, 30L to 120L, 30L to 125L, 1900L to 130L), ZONE, NOW)!!
        assertEquals(listOf(30L to 120), a.hr)
    }

    @Test fun samplesAreThinnedToTheServerLimit() {
        val many = (0 until 30_000L).map { HrSample(T0.plusSeconds(it % 1800), 100) }
        val pts = StandardConverter.heartPoints(many, T0, T0.plusSeconds(1800))
        assertTrue(pts.size <= StandardConverter.MAX_SAMPLES)
    }

    @Test fun runOrWalkWithoutDistanceIsSkippedOthersKeepNull() {
        assertNull(StandardConverter.activity(session(), null, emptyList(), ZONE, NOW))
        assertNull(StandardConverter.activity(session(type = E.EXERCISE_TYPE_WALKING), 0.0, emptyList(), ZONE, NOW))
        val gym = StandardConverter.activity(session(type = E.EXERCISE_TYPE_STRENGTH_TRAINING), null, emptyList(), ZONE, NOW)!!
        assertEquals("gimnasio", gym.type)
        assertNull(gym.distanceM)
        assertTrue(gym.json().isNull("distancia_m"))
    }

    @Test fun absurdSessionsAreSkipped() {
        assertNull(StandardConverter.activity(session(minutes = 25 * 60), 5000.0, emptyList(), ZONE, NOW))
        assertNull(StandardConverter.activity(session(minutes = 0), 5000.0, emptyList(), ZONE, NOW))
        assertNull(StandardConverter.activity(session(start = NOW.plusSeconds(3 * 86400)), 5000.0, emptyList(), ZONE, NOW))
    }

    @Test fun typeMapping() {
        fun k(t: Int) = ExerciseTypes.typeKey(t)
        assertEquals("correr", k(E.EXERCISE_TYPE_RUNNING))
        assertEquals("correr", k(E.EXERCISE_TYPE_RUNNING_TREADMILL))
        assertEquals("caminar", k(E.EXERCISE_TYPE_WALKING))
        assertEquals("senderismo", k(E.EXERCISE_TYPE_HIKING))
        assertEquals("bicicleta", k(E.EXERCISE_TYPE_BIKING))
        assertEquals("natacion", k(E.EXERCISE_TYPE_SWIMMING_POOL))
        assertEquals("eliptica", k(E.EXERCISE_TYPE_ELLIPTICAL))
        assertEquals("yoga", k(E.EXERCISE_TYPE_YOGA))
        assertEquals("gimnasio", k(E.EXERCISE_TYPE_WEIGHTLIFTING))
        assertEquals("crossfit", k(E.EXERCISE_TYPE_HIGH_INTENSITY_INTERVAL_TRAINING))
        assertEquals("deporte", k(E.EXERCISE_TYPE_SOCCER))
        assertEquals("otra", k(E.EXERCISE_TYPE_OTHER_WORKOUT))
        assertEquals("otra", k(9999))
    }

    @Test fun restingIsOneValuePerLocalDay() {
        val recs = listOf(
            HcResting(Instant.parse("2026-11-25T02:00:00Z"), MX, 55),   // 24th local
            HcResting(Instant.parse("2026-11-25T14:00:00Z"), MX, 52),
            HcResting(Instant.parse("2026-11-25T18:00:00Z"), MX, 54),   // last of the 25th
            HcResting(Instant.parse("2026-11-26T14:00:00Z"), MX, 3),    // invalid
        )
        val r = StandardConverter.resting(recs, ZONE).map { it.getString("fecha") to it.getInt("bpm") }
        assertEquals(listOf("2026-11-24" to 55, "2026-11-25" to 54), r)
    }

    @Test fun diagnosticHasOnlyScalarsAndShortLists() {
        val a = StandardConverter.activity(session(), 5000.0, hr(*(0L..1800L step 30).map { it to 120L }.toTypedArray()), ZONE, NOW)!!
        val d = Diagnostics.build(DeviceInfo("0.1.0", 35, "Pixel 9"), Permissions.ALL, true, listOf(a), "io")
        assertEquals("si", d["segundo_plano"])
        assertEquals(listOf("$GARMIN:1"), d["origenes"])
        assertEquals(2.0, d["fc_por_min"])
        assertEquals("io", d["error"])
        assertTrue(d.values.all { it is String || it is Number || it is List<*> })
        assertTrue((d["permisos"] as List<*>).contains("READ_EXERCISE"))
    }
}

class SyncTest {
    private class Net(var results: ArrayDeque<UploadResult> = ArrayDeque()) {
        val bodies = mutableListOf<JSONObject>()
        val uploader = Uploader { b ->
            bodies += JSONObject(b.toString())
            results.removeFirstOrNull() ?: UploadResult.Ok(emptyList())
        }
    }

    private val hc = FakeHc()
    private val store = FakeStore()
    private val net = Net()
    private val shown = mutableListOf<NewActivity>()
    private fun sync() = SourceSync(hc, store, net.uploader, { shown += it }, DeviceInfo("0.1.0", 35, "Pixel"), { ZONE }, { NOW })
    private fun run() = runBlocking { sync().run() }
    private fun acts(i: Int = 0) = net.bodies[i].getJSONArray("actividades")

    /** First run takes the token; changes are then fed through `pages["t1"]`. */
    private fun connected() { run(); net.bodies.clear() }
    private fun feed(vararg c: HcChange, next: String = "t1b") { hc.pages["t1"] = ChangesPage(c.toList(), next, false) }

    @Test fun notConnectedDoesNothing() {
        store.connected = false
        assertEquals(RunResult.NotConnected, run())
        assertEquals(0, hc.tokens)
    }

    @Test fun firstRunOnlyTakesATokenAndSendsADiagnostic() {
        assertEquals(RunResult.Done(0, 0, 0), run())
        assertEquals("t1", store.token)
        assertEquals(1, net.bodies.size)
        assertFalse(net.bodies[0].has("actividades"))
        assertNotNull(net.bodies[0].optJSONObject("diagnostico"))
    }

    @Test fun missingPermissionOrHealthConnectIsAnError() {
        hc.granted = emptySet()
        assertEquals(RunResult.Failed("no_permission"), run())
        hc.available = false
        assertEquals(RunResult.Failed("hc_unavailable"), run())
        assertEquals("hc_unavailable", store.lastError)
        assertNull(store.token)
    }

    @Test fun upsertedSessionIsUploadedAndTokenAdvances() {
        connected()
        hc.samples = hr(0L to 100L, 60L to 140L)
        feed(HcChange.SessionUpsert(session()))
        net.results += UploadResult.Ok(listOf(NewActivity("correr", 5.0)))
        assertEquals(RunResult.Done(1, 0, 0), run())
        assertEquals("s1", acts().getJSONObject(0).getString("id"))
        assertEquals(2, acts().getJSONObject(0).getJSONArray("fc").length())
        assertEquals("t1b", store.token)
        assertEquals(listOf("s1"), store.sentIds)
        assertEquals(listOf(GARMIN), store.origins)   // the connect screen lists the apps that sent data
        assertEquals(listOf(NewActivity("correr", 5.0)), shown)
    }

    @Test fun failedUploadKeepsTheTokenAndRetriesTheSameChanges() {
        connected()
        feed(HcChange.SessionUpsert(session()))
        net.results += UploadResult.Retry("red")
        assertEquals(RunResult.Failed("red"), run())
        assertEquals("t1", store.token)
        assertEquals("red", store.lastError)
        assertTrue(store.sentIds.isEmpty())
        net.bodies.clear()
        assertEquals(RunResult.Done(1, 0, 0), run())   // same page again
        assertEquals("t1b", store.token)
        assertEquals(1, acts().length())
    }

    @Test fun heartRateOnlyChangeSendsTheSessionAgain() {
        connected()
        hc.overlapping = listOf(session())
        hc.samples = hr(0L to 100L, 30L to 150L)
        feed(HcChange.SeriesUpsert(GARMIN, T0.plusSeconds(10), T0.plusSeconds(600)))
        assertEquals(RunResult.Done(1, 0, 0), run())
        assertEquals("s1", acts().getJSONObject(0).getString("id"))
        assertEquals(150, acts().getJSONObject(0).getInt("fc_max"))
    }

    @Test fun deletionOfASentSessionBecomesBorradas() {
        connected()
        store.sentIds = listOf("s1")
        feed(HcChange.Deleted("s1"), HcChange.Deleted("never-sent"))
        assertEquals(RunResult.Done(0, 1, 0), run())
        assertEquals(listOf("s1"), net.bodies[0].getJSONArray("borradas").let { a -> List(a.length()) { a.getString(it) } })
        assertTrue(store.sentIds.isEmpty())
    }

    @Test fun noChangesSendsNothingAndStillAdvances() {
        connected()
        feed(next = "t1c")
        assertEquals(RunResult.Done(0, 0, 0), run())
        assertTrue(net.bodies.isEmpty())
        assertEquals("t1c", store.token)
    }

    @Test fun expiredTokenTakesANewOneAndRereadsRecentSessions() {
        connected()
        val last = Instant.parse("2026-11-20T10:00:00Z")
        store.lastSuccess = last
        hc.pages["t1"] = ChangesPage(emptyList(), "t1", false, expired = true)
        hc.modified = listOf(session("old"))
        hc.resting = listOf(HcResting(Instant.parse("2026-11-24T14:00:00Z"), MX, 53))
        assertEquals(RunResult.Done(1, 0, 1), run())
        assertEquals(last, hc.modifiedAsked)
        assertEquals("t2", store.token)
        assertNull(store.rescanSince)
        assertEquals(53, net.bodies[0].getJSONArray("reposo").getJSONObject(0).getInt("bpm"))
    }

    @Test fun expiredTokenWithFailedUploadKeepsTheRescanForTheNextRun() {
        connected()
        store.lastSuccess = Instant.parse("2026-11-20T10:00:00Z")
        hc.pages["t1"] = ChangesPage(emptyList(), "t1", false, expired = true)
        hc.modified = listOf(session("old"))
        net.results += UploadResult.Retry("http_503")
        assertEquals(RunResult.Failed("http_503"), run())
        assertEquals("t2", store.token)
        assertEquals(Instant.parse("2026-11-20T10:00:00Z"), store.rescanSince)
        assertEquals(RunResult.Done(1, 0, 0), run())
        assertNull(store.rescanSince)
    }

    @Test fun rescanIsCappedAtThirtyDays() {
        connected()
        store.lastSuccess = Instant.parse("2026-08-01T00:00:00Z")
        hc.pages["t1"] = ChangesPage(emptyList(), "t1", false, expired = true)
        run()
        assertEquals(NOW.minusSeconds(30 * 86400), hc.modifiedAsked)
    }

    @Test fun refusedBatchIsSplitSoOneBadActivityDoesNotBlockTheRest() {
        connected()
        feed(HcChange.SessionUpsert(session("a")), HcChange.SessionUpsert(session("b", start = T0.plusSeconds(7200))))
        net.results += UploadResult.Rejected("http_422_fecha")
        net.results += UploadResult.Ok(emptyList())
        net.results += UploadResult.Rejected("http_422_tipo")
        assertEquals(RunResult.Done(1, 0, 0), run())
        assertEquals(listOf("a"), store.sentIds)   // "b" was refused
        assertEquals("t1b", store.token)
    }

    @Test fun otherAccountDisconnectsClearsTheKeyAndOffersAgain() {
        connected()
        store.connectionKey = "k1"; store.offered = true
        feed(HcChange.SessionUpsert(session()))
        net.results += UploadResult.OtherAccount
        assertEquals(RunResult.OtherAccount, run())
        assertFalse(store.connected)
        assertNull(store.connectionKey)
        assertNull(store.token)
        assertTrue(store.sentIds.isEmpty())
        assertFalse(store.offered)   // the current account is offered the connection next time
        assertTrue(shown.isEmpty())
        assertEquals(RunResult.NotConnected, run())   // nothing more is uploaded
    }

    @Test fun unauthorizedDoesNotAdvanceTheToken() {
        connected()
        store.connectionKey = "k1"
        feed(HcChange.SessionUpsert(session()))
        net.results += UploadResult.Retry("sesion")
        assertEquals(RunResult.Failed("sesion"), run())
        assertEquals("t1", store.token)
        assertTrue(store.sentIds.isEmpty())
        assertEquals("k1", store.connectionKey)
        assertTrue(store.connected)
    }

    @Test fun serverErrorDoesNotAdvanceTheToken() {
        connected()
        feed(HcChange.SessionUpsert(session()))
        net.results += UploadResult.Retry("http_500")
        assertEquals(RunResult.Failed("http_500"), run())
        assertEquals("t1", store.token)
        assertTrue(store.connected)
    }

    @Test fun logoutDisconnectsAndOffersTheNextAccount() {
        store.connected = true; store.connectionKey = "k"; store.offered = true; store.token = "t"
        ConnectionLifecycle.signOut(store)
        assertFalse(store.connected)
        assertNull(store.connectionKey)
        assertNull(store.token)
        assertFalse(store.offered)
    }

    @Test fun plainDisconnectKeepsTheOfferedFlag() {
        store.connected = true; store.connectionKey = "k"; store.offered = true
        ConnectionLifecycle.disconnect(store)
        assertFalse(store.connected)
        assertNull(store.connectionKey)
        assertTrue(store.offered)
    }

    @Test fun connectedWithoutKeyGetsOneBeforeUploading() {
        store.connected = true
        assertEquals("new", runBlocking { ConnectionLifecycle.ensureKey(store) { "new" } })
        assertEquals("new", store.connectionKey)
        store.connectionKey = "have"
        assertEquals("have", runBlocking { ConnectionLifecycle.ensureKey(store) { error("must not ask") } })
    }

    @Test fun noKeyWhenOfflineMeansNoUpload() {
        store.connected = true
        assertNull(runBlocking { ConnectionLifecycle.ensureKey(store) { null } })
        assertNull(store.connectionKey)
    }

    @Test fun newTypesAndDistanceNeedTheirPermission() {
        hc.granted = setOf(Kind.SESSION.permission)
        connected()
        feed(HcChange.SessionUpsert(session()))
        assertEquals(RunResult.Done(0, 0, 0), run())   // a run without distance permission cannot be sent
        assertTrue(net.bodies.isEmpty())
    }

    @Test fun permissionChangeRescansSinceTheLastSuccess() {
        hc.granted = setOf(Kind.SESSION.permission)
        connected()
        hc.granted = Permissions.ALL
        run()
        assertEquals(NOW, hc.modifiedAsked)
        assertEquals("t2", store.token)
    }
}
