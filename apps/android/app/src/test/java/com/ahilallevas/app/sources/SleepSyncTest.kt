package com.ahilallevas.app.sources

import androidx.health.connect.client.records.SleepSessionRecord as S
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

private val NIGHT = Instant.parse("2026-12-22T05:00:00Z")
private val TODAY = Instant.parse("2026-12-22T15:00:00Z")
private val MERIDA = ZoneId.of("America/Merida")
private const val WATCH = "com.garmin.android.apps.connectmobile"

private fun night(vararg stages: Int) = HcSleep(
    NIGHT, NIGHT.plusSeconds(3600L * maxOf(stages.size, 1)), WATCH,
    stages.mapIndexed { i, t -> HcStage(t, NIGHT.plusSeconds(3600L * i), NIGHT.plusSeconds(3600L * (i + 1))) },
)

class SleepConverterTest {
    @Test fun stagesMapToTheContractNames() {
        val all = listOf(
            S.STAGE_TYPE_LIGHT, S.STAGE_TYPE_DEEP, S.STAGE_TYPE_REM, S.STAGE_TYPE_AWAKE,
            S.STAGE_TYPE_AWAKE_IN_BED, S.STAGE_TYPE_OUT_OF_BED, S.STAGE_TYPE_SLEEPING, S.STAGE_TYPE_UNKNOWN,
        )
        assertEquals(
            listOf("ligero", "profundo", "rem", "despierto", "despierto", "despierto", "dormido", "dormido"),
            all.map { SleepConverter.typeName(it) },
        )
    }

    @Test fun aSessionWithoutStagesIsOneSleptInterval() {
        val i = SleepConverter.intervals(listOf(night()))
        assertEquals(listOf(SleepInterval("dormido", NIGHT.epochSecond, NIGHT.epochSecond + 3600, WATCH)), i)
    }

    @Test fun windowIsThirtyDaysThenThree() {
        assertEquals(TODAY.minusSeconds(30 * 86400), SleepConverter.from(TODAY, false))
        assertEquals(TODAY.minusSeconds(3 * 86400), SleepConverter.from(TODAY, true))
    }

    @Test fun bodyFollowsTheContractAndIsNullWhenEmpty() {
        assertNull(SleepConverter.body(TODAY, MERIDA, emptyList(), emptyList()))
        val from = TODAY.minusSeconds(3 * 86400)
        val b = SleepConverter.body(from, MERIDA, SleepConverter.intervals(listOf(night(S.STAGE_TYPE_DEEP))),
            SleepConverter.hrv(listOf(HcHrv(NIGHT, 48.24), HcHrv(NIGHT, 0.0))))!!
        assertEquals("hc", b.getString("fuente"))
        assertEquals("America/Merida", b.getString("zona"))
        assertEquals("2026-12-19T15:00:00Z", b.getString("desde"))
        assertEquals("rmssd", b.getString("vfc_tipo"))
        assertEquals("""[["profundo",${NIGHT.epochSecond},${NIGHT.epochSecond + 3600},"$WATCH"]]""", b.getJSONArray("sueno").toString())
        assertEquals(1, b.getJSONArray("vfc").length())
        assertEquals(48.2, b.getJSONArray("vfc").getJSONArray(0).getDouble(1), 0.001)
    }

    @Test fun overTheLimitTheWindowStartsAtTheFirstEntrySent() {
        val many = (0 until SleepConverter.MAX_ITEMS + 10).map { NIGHT.epochSecond + it to 40.0 }
        val b = SleepConverter.body(NIGHT.minusSeconds(100), MERIDA, emptyList(), many)!!
        assertEquals(SleepConverter.MAX_ITEMS, b.getJSONArray("vfc").length())
        assertEquals(NIGHT.plusSeconds(10).toString(), b.getString("desde"))
    }
}

class SleepSyncTest {
    private val hc = FakeHc().apply { sleep = listOf(night(S.STAGE_TYPE_LIGHT, S.STAGE_TYPE_REM)); hrv = listOf(HcHrv(NIGHT, 50.0)) }
    private val store = FakeStore()
    private val workouts = mutableListOf<JSONObject>()
    private val nights = mutableListOf<JSONObject>()
    private val sleepResults = ArrayDeque<UploadResult>()

    private fun run() = runBlocking {
        SourceSync(
            hc, store, { b -> workouts += b; UploadResult.Ok(emptyList()) }, {}, DeviceInfo("0.1.0", 35, "Pixel"), { MERIDA }, { TODAY },
            { b -> nights += b; sleepResults.removeFirstOrNull() ?: UploadResult.Ok(emptyList()) },
        ).run()
    }

    @Test fun sleepWorksWithoutTheExercisePermission() {
        hc.granted = setOf(Kind.SLEEP.permission)
        assertEquals(RunResult.Done(0, 0, 0, sleep = true), run())
        assertEquals(1, nights.size)
        assertEquals(2, nights[0].getJSONArray("sueno").length())
        assertEquals(0, nights[0].getJSONArray("vfc").length())   // no HRV permission
        assertNull(store.token)
        assertNull(store.lastSuccess)   // the workouts' own cursor is not moved by sleep
        assertEquals(TODAY, store.sleepLastSuccess)
        assertNull(store.lastError)
    }

    @Test fun nothingUsefulGrantedIsNoPermission() {
        hc.granted = setOf(Kind.HEART_RATE.permission, Permissions.BACKGROUND)
        assertEquals(RunResult.Failed("no_permission"), run())
        assertTrue(nights.isEmpty())
    }

    @Test fun workoutsWorkWithoutSleepAndSleepKindsStayOutOfTheToken() {
        hc.granted = Permissions.ALL - Kind.SLEEP.permission - Kind.HRV.permission
        run()
        val kinds = store.tokenKinds
        hc.granted = Permissions.ALL
        run()
        assertEquals("t1", store.token)   // granting sleep does not renew the workouts token
        assertEquals(kinds, store.tokenKinds)
        assertNull(hc.modifiedAsked)
        assertEquals(1, nights.size)
    }

    @Test fun firstUploadReadsThirtyDaysThenThreeAndAnEqualOneIsNoChange() {
        assertEquals(RunResult.Done(0, 0, 0, sleep = true), run())
        assertEquals(TODAY.minusSeconds(30 * 86400), hc.sleepAsked)
        assertEquals(RunResult.Done(0, 0, 0, sleep = false), run())
        assertEquals(TODAY.minusSeconds(3 * 86400), hc.sleepAsked)
    }

    @Test fun aNewlyGrantedPermissionReadsThirtyDaysAgain() {
        hc.granted = Permissions.ALL - Kind.HRV.permission
        run()
        hc.granted = Permissions.ALL
        run()
        assertEquals(TODAY.minusSeconds(30 * 86400), hc.sleepAsked)
    }

    @Test fun aFailedSleepUploadKeepsTheLongWindowAndDoesNotStopWorkouts() {
        sleepResults += UploadResult.Retry("http_503")
        assertEquals(RunResult.Done(0, 0, 0), run())
        assertFalse(store.sleepSent)
        assertEquals("http_503", store.sleepError)
        assertEquals("t1", store.token)
        assertEquals("http_503", workouts[0].getJSONObject("diagnostico").getString("error"))
        run()
        assertTrue(store.sleepSent)
        assertNull(store.sleepError)
    }

    @Test fun aReadErrorIsRecordedAndNothingIsSent() {
        hc.sleepError = SecurityException("no")
        run()
        assertTrue(nights.isEmpty())
        assertEquals("security", store.sleepError)
        assertFalse(store.sleepSent)
    }

    @Test fun noDataMeansNoRequest() {
        hc.sleep = emptyList(); hc.hrv = emptyList()
        run()
        assertTrue(nights.isEmpty())
        assertFalse(store.sleepSent)
    }

    @Test fun theDiagnosticSaysWhatArrivedAndIsSentOnlyWhenItChanges() {
        run()
        val d = workouts.single().getJSONObject("diagnostico")
        assertEquals(1, d.getInt("sueno_sesiones"))
        assertEquals("""["ligero","rem"]""", d.getJSONArray("sueno_tipos").toString())
        assertEquals("""["$WATCH:1"]""", d.getJSONArray("sueno_origenes").toString())
        assertEquals(1, d.getInt("vfc_muestras"))
        run()
        assertEquals(1, workouts.size)
        hc.sleep = listOf(night(S.STAGE_TYPE_DEEP))
        run()
        assertEquals(2, workouts.size)   // a new stage type: worth telling
        assertFalse(workouts[1].has("actividades"))
    }

    @Test fun otherAccountOnTheSleepUploadDisconnects() {
        sleepResults += UploadResult.OtherAccount
        assertEquals(RunResult.OtherAccount, run())
        assertFalse(store.connected)
        assertTrue(workouts.isEmpty())
    }
}
