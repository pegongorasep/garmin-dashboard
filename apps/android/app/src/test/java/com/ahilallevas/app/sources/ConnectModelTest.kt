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

    @Test fun connectsOnlyWithTheExercisePermission() {
        assertTrue(ConnectModel.shouldConnect(noBackground))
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
}
