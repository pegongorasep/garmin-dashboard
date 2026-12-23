package com.ahilallevas.app.sources

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

class PermissionChecklistTest {
    private val all = Permissions.ALL
    private val zone = ZoneId.of("America/Merida")
    private val now = Instant.parse("2026-12-22T18:00:00Z")
    private val rows = PermissionGroup.entries - PermissionGroup.BACKGROUND

    private fun at(iso: String) = Instant.parse(iso)

    private fun state(group: PermissionGroup, read: TestRead) = PermissionChecklist.rowState(group, all, read)

    @Test fun aRowNotAskedShowsTheButtonWhateverWasRead() {
        for (group in PermissionGroup.entries) {
            assertEquals(RowState(RowMark.NOT_GIVEN), PermissionChecklist.rowState(group, emptySet(), TestRead(nights = 3)))
        }
        // One permission of the row is not enough: its button stays.
        val partial = PermissionChecklist.rowState(PermissionGroup.WORKOUTS, setOf(Kind.SESSION.permission), TestRead(workouts = 3))
        assertEquals(RowState(RowMark.NOT_GIVEN), partial)
        assertEquals(RowState(RowMark.READING), PermissionChecklist.rowState(PermissionGroup.SLEEP, all, null))
    }

    @Test fun dataFoundShowsTheCount() {
        val read = TestRead(workouts = 9, workoutsWithHeart = 8, nights = 7, hrvNights = 6)
        assertEquals(RowState(RowMark.FOUND, 9), state(PermissionGroup.WORKOUTS, read))
        assertEquals(RowState(RowMark.FOUND, 8, 9), state(PermissionGroup.HEART_RATE, read))
        assertEquals(RowState(RowMark.FOUND, 7), state(PermissionGroup.SLEEP, read))
        assertEquals(RowState(RowMark.FOUND, 6), state(PermissionGroup.HRV, read))
        assertEquals(RowState(RowMark.FOUND), state(PermissionGroup.BACKGROUND, read))
    }

    @Test fun nothingFoundAndNoWorkoutsIsNoDataYet() {
        for (group in rows) assertEquals(RowState(RowMark.NO_DATA), state(group, TestRead()))
    }

    @Test fun workoutsButNothingOfAKindMeansTheWatchDoesNotShareIt() {
        for (group in rows - PermissionGroup.WORKOUTS) assertEquals(RowState(RowMark.NOT_SHARED), state(group, TestRead(workouts = 4)))
    }

    @Test fun restingHeartRateCountsWhenThereAreNoWorkouts() {
        assertEquals(RowState(RowMark.FOUND_RESTING, 12), state(PermissionGroup.HEART_RATE, TestRead(restingDays = 12)))
        assertTrue(RowMark.FOUND_RESTING.isFound)
    }

    @Test fun theBigButtonAsksForWhatIsMissingThenOnlyConnects() {
        assertEquals(TopButton.GIVE_ALL, ConnectModel.topButton(true, all - Kind.HRV.permission))
        assertEquals(TopButton.CONNECT, ConnectModel.topButton(false, all))
        assertEquals(TopButton.ALL_GIVEN, ConnectModel.topButton(true, all))
    }

    @Test fun nightsFollowTheServerRuleAndSkipNapsAndTimeInBed() {
        fun sleep(from: String, to: String, stages: List<HcStage> = emptyList()) = HcSleep(at(from), at(to), "a", stages)
        val awake = HcStage(1, at("2026-12-21T05:00:00Z"), at("2026-12-21T06:00:00Z"))   // STAGE_TYPE_AWAKE
        val sessions = listOf(
            sleep("2026-12-20T05:00:00Z", "2026-12-20T06:00:00Z"),   // 23:00 local of the 19th
            sleep("2026-12-20T08:00:00Z", "2026-12-20T09:00:00Z"),   // same night
            sleep("2026-12-20T21:00:00Z", "2026-12-20T22:00:00Z"),   // a 15:00 nap
            sleep("2026-12-21T05:00:00Z", "2026-12-21T06:00:00Z", listOf(awake)),
            sleep("2026-12-22T05:00:00Z", "2026-12-22T06:00:00Z"),
        )
        assertEquals(2, TestRead.nights(sessions, zone))
    }

    @Test fun hrvNightsOnlyCountNightSamples() {
        val samples = listOf(
            HcHrv(at("2026-12-20T05:00:00Z"), 40.0), HcHrv(at("2026-12-20T09:00:00Z"), 41.0),
            HcHrv(at("2026-12-20T20:00:00Z"), 50.0),   // 14:00 local
            HcHrv(at("2026-12-22T05:00:00Z"), 42.0),
        )
        assertEquals(2, TestRead.hrvNights(samples, zone))
    }

    @Test fun theTestReadOnlyReadsTheAskedRows() = runBlocking {
        val hc = FakeHc()
        val start = at("2026-12-21T13:00:00Z")
        hc.modified = listOf("a", "b").map { HcSession(it, start, start.plusSeconds(1800), null, null, 56, "com.garmin") }
        hc.samples = listOf(HrSample(start, 120))
        hc.hrv = listOf(HcHrv(at("2026-12-22T08:00:00Z"), 40.0))
        assertEquals(TestRead(workouts = 2, workoutsWithHeart = 2, hrvNights = 1), TestRead.run(hc, all, now, zone))
        assertEquals(TestRead(hrvNights = 1), TestRead.run(hc, setOf(Kind.HRV.permission), now, zone))
        hc.sleepError = SecurityException()   // a failed read is just nothing found
        assertEquals(2, TestRead.run(hc, all, now, zone).workouts)
    }
}
