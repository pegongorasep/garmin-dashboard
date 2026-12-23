package com.ahilallevas.app.sources

import androidx.health.connect.client.HealthConnectClient
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class ConnectModelTest {
    private val all = Permissions.ALL
    private val noBackground = Permissions.ALL - Permissions.BACKGROUND
    private val av = HcAvailability.AVAILABLE

    @Test fun availabilityFromSdkStatus() {
        assertEquals(HcAvailability.AVAILABLE, HcAvailability.of(HealthConnectClient.SDK_AVAILABLE))
        assertEquals(HcAvailability.UPDATE_REQUIRED, HcAvailability.of(HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED))
        assertEquals(HcAvailability.UNAVAILABLE, HcAvailability.of(HealthConnectClient.SDK_UNAVAILABLE))
    }

    @Test fun stepFollowsAvailabilityThenConnectionThenBackground() {
        assertEquals(ConnectStep.UNSUPPORTED, ConnectModel.step(HcAvailability.UNAVAILABLE, true, all))
        assertEquals(ConnectStep.INSTALL, ConnectModel.step(HcAvailability.UPDATE_REQUIRED, false, emptySet()))
        assertEquals(ConnectStep.INTRO, ConnectModel.step(av, false, all))
        assertEquals(ConnectStep.NEEDS_BACKGROUND, ConnectModel.step(av, true, noBackground))
        assertEquals(ConnectStep.CONNECTED, ConnectModel.step(av, true, all))
    }

    @Test fun connectedWithoutTheExercisePermissionGoesBackToTheIntro() {
        assertEquals(ConnectStep.INTRO, ConnectModel.step(av, true, setOf(Permissions.BACKGROUND)))
    }

    @Test fun connectsWithExerciseSleepOrHrv() {
        assertTrue(ConnectModel.shouldConnect(noBackground))
        assertTrue(ConnectModel.shouldConnect(setOf(Kind.SLEEP.permission)))
        assertTrue(ConnectModel.shouldConnect(setOf(Kind.HRV.permission)))
        assertEquals(ConnectStep.CONNECTED, ConnectModel.step(av, true, setOf(Kind.SLEEP.permission, Permissions.BACKGROUND)))
        assertFalse(ConnectModel.shouldConnect(setOf(Kind.HEART_RATE.permission, Permissions.BACKGROUND)))
        assertFalse(ConnectModel.shouldConnect(emptySet()))
    }

    @Test fun theOfferIsOnceAndOnlyWhenThereIsSomethingToConnect() {
        assertTrue(ConnectModel.shouldOffer(false, false, HcAvailability.AVAILABLE))
        assertTrue(ConnectModel.shouldOffer(false, false, HcAvailability.UPDATE_REQUIRED))
        assertFalse(ConnectModel.shouldOffer(true, false, HcAvailability.AVAILABLE))
        assertFalse(ConnectModel.shouldOffer(false, true, HcAvailability.AVAILABLE))
        assertFalse(ConnectModel.shouldOffer(false, false, HcAvailability.UNAVAILABLE))
    }

    @Test fun eachGroupAsksOnlyForWhatItMisses() {
        val granted = setOf(Kind.SESSION.permission, Kind.SLEEP.permission)
        assertEquals(setOf(Kind.DISTANCE.permission), PermissionGroup.WORKOUTS.missing(granted))
        assertEquals(setOf(Kind.HEART_RATE.permission, Kind.RESTING.permission), PermissionGroup.HEART_RATE.missing(granted))
        assertTrue(PermissionGroup.SLEEP.missing(granted).isEmpty())
        assertEquals(setOf(Kind.HRV.permission), PermissionGroup.HRV.missing(granted))
    }

    @Test fun anUnchangedPermissionResultOpensHealthConnect() {
        val asked = setOf(Kind.HRV.permission)
        assertTrue(ConnectModel.shouldOpenSettings(asked, emptySet()))
        assertTrue(ConnectModel.shouldOpenSettings(asked, setOf(Kind.SESSION.permission)))
        assertFalse(ConnectModel.shouldOpenSettings(asked, asked))
    }

    @Test fun agoUsesTheRightUnit() {
        val now = Instant.parse("2026-12-19T12:00:00Z")
        assertEquals(Ago(Ago.Unit.NOW, 0), ConnectModel.ago(now, now.minusSeconds(30)))
        assertEquals(Ago(Ago.Unit.MINUTES, 15), ConnectModel.ago(now, now.minusSeconds(15 * 60)))
        assertEquals(Ago(Ago.Unit.HOURS, 5), ConnectModel.ago(now, now.minusSeconds(5 * 3600 + 120)))
        assertEquals(Ago(Ago.Unit.DAYS, 3), ConnectModel.ago(now, now.minusSeconds(3 * 86400 + 60)))
        assertEquals(Ago(Ago.Unit.NOW, 0), ConnectModel.ago(now, now.plusSeconds(600)))   // a clock a bit ahead never shows a negative
    }

    @Test fun errorCodesBecomePlainKinds() {
        assertNull(ConnectModel.errorKind(null))
        assertNull(ConnectModel.errorKind(" "))
        assertEquals(ErrorKind.NO_PERMISSION, ConnectModel.errorKind("no_permission"))
        assertEquals(ErrorKind.HEALTH_CONNECT, ConnectModel.errorKind("hc_unavailable"))
        assertEquals(ErrorKind.NETWORK, ConnectModel.errorKind("red"))
        assertEquals(ErrorKind.NETWORK, ConnectModel.errorKind("io"))
        assertEquals(ErrorKind.SESSION, ConnectModel.errorKind("sesion"))
        assertEquals(ErrorKind.LIMIT, ConnectModel.errorKind("limite"))
        assertEquals(ErrorKind.SERVER, ConnectModel.errorKind("http_503"))
        assertEquals(ErrorKind.REJECTED, ConnectModel.errorKind("http_400_bad"))
        assertEquals(ErrorKind.OTHER, ConnectModel.errorKind("IllegalStateException"))
    }

    @Test fun appLabels() {
        assertEquals("Garmin Connect", ConnectModel.appLabel("com.garmin.android.apps.connectmobile"))
        assertEquals("Samsung Health", ConnectModel.appLabel("com.sec.android.app.shealth"))
        assertEquals("Google Health", ConnectModel.appLabel("com.fitbit.FitbitMobile"))
        assertEquals("com.example.app", ConnectModel.appLabel("com.example.app"))
    }

    @Test fun alertsDialogIsNeverCoveredByTheWatchOffer() {
        // «Permitir» pressed: the alerts screen is gone but the system dialog is open: wait.
        assertFalse(ConnectModel.canOfferWatch(web = true, alertsScreen = false, alertsDialogOpen = true))
        assertFalse(ConnectModel.canOfferWatch(web = true, alertsScreen = true, alertsDialogOpen = false))
        // Answered (allow/deny) or «Ahora no»: now the offer.
        assertTrue(ConnectModel.canOfferWatch(web = true, alertsScreen = false, alertsDialogOpen = false))
        assertFalse(ConnectModel.canOfferWatch(web = false, alertsScreen = false, alertsDialogOpen = false))
    }

    @Test fun offerFlowQuestionThenConnectThenDone() {
        assertEquals(OfferScreen.QUESTION, ConnectModel.offerScreen(ConnectStep.INTRO, wantsConnect = false))
        assertEquals(OfferScreen.STEPS, ConnectModel.offerScreen(ConnectStep.INTRO, wantsConnect = true))
        assertEquals(OfferScreen.STEPS, ConnectModel.offerScreen(ConnectStep.NEEDS_BACKGROUND, wantsConnect = true))
        assertEquals(OfferScreen.DONE, ConnectModel.offerScreen(ConnectStep.CONNECTED, wantsConnect = true))
    }

    @Test fun deniedPermissionGoesBackToTheQuestion() {
        assertFalse(ConnectModel.wantsConnectAfter(granted = emptySet(), before = true))
        assertTrue(ConnectModel.wantsConnectAfter(granted = Permissions.ALL, before = true))
    }

    @Test fun noWatchMarksOfferedAndFinishes() {
        val store = FakeStore().also { it.connected = false }
        assertTrue(ConnectModel.noWatch(store))
        assertTrue(store.offered)
        assertFalse(store.connected)
    }
}
