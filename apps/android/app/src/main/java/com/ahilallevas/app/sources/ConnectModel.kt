package com.ahilallevas.app.sources

import androidx.health.connect.client.HealthConnectClient
import java.time.Duration
import java.time.Instant

/** Health Connect on this phone, from `HealthConnectClient.getSdkStatus`. */
enum class HcAvailability {
    /** The phone does not support Health Connect at all. */
    UNAVAILABLE,
    /** Not installed or too old: the Play Store has it (Android 13 and lower: the app; 14+: the system module update). */
    UPDATE_REQUIRED,
    AVAILABLE,
    ;

    companion object {
        fun of(sdkStatus: Int): HcAvailability = when (sdkStatus) {
            HealthConnectClient.SDK_AVAILABLE -> AVAILABLE
            HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED -> UPDATE_REQUIRED
            else -> UNAVAILABLE
        }
    }
}

/** What the «Connect your watch» screen shows. */
enum class ConnectStep {
    /** Health Connect does not exist on this phone: nothing to connect. */
    UNSUPPORTED,
    /** Health Connect is missing or old: a button to the Play Store. */
    INSTALL,
    /** Explanation and the «Connect» button (also when every useful permission was taken away). */
    INTRO,
    /** Connected, but «read data in the background» is off: the phone would only sync with the app open. */
    NEEDS_BACKGROUND,
    CONNECTED,
}

/** What the first-start offer shows (opened with offer=true). */
enum class OfferScreen {
    /** «¿Tienes un reloj inteligente?»: yes / no. */
    QUESTION,
    /** The connect steps (install, permission, background), driven by [ConnectStep]. */
    STEPS,
    /** Connected: «¡Listo!» + «Seguir». */
    DONE,
}

/** A row of the permission checklist on the connect screen. */
enum class PermissionGroup(val permissions: List<String>) {
    WORKOUTS(listOf(Kind.SESSION.permission, Kind.DISTANCE.permission)),
    HEART_RATE(listOf(Kind.HEART_RATE.permission, Kind.RESTING.permission)),
    SLEEP(listOf(Kind.SLEEP.permission)),
    HRV(listOf(Kind.HRV.permission)),
    BACKGROUND(listOf(Permissions.BACKGROUND)),
    ;

    fun missing(granted: Set<String>): Set<String> = permissions.filter { it !in granted }.toSet()
}

/** The big button above the checklist. */
enum class TopButton {
    GIVE_ALL,
    /** Everything is granted but the phone is not connected (after «Disconnect»). */
    CONNECT,
    ALL_GIVEN,
}

/** Which error to show in plain words (the text lives in the string resources). */
enum class ErrorKind { NO_PERMISSION, HEALTH_CONNECT, NETWORK, SESSION, LIMIT, SERVER, REJECTED, OTHER }

/** How long ago something happened, as a number and a unit (the text lives in the string resources). */
data class Ago(val unit: Unit, val n: Long) {
    enum class Unit { NOW, MINUTES, HOURS, DAYS }
}

/** Known apps behind a data origin package; anything else is shown by its package name. */
enum class KnownApp(val label: String) {
    GARMIN("Garmin Connect"),
    SAMSUNG("Samsung Health"),
    GOOGLE_HEALTH("Google Health"),
}

/** The decisions of the connect screen, free of Android so the JVM tests cover them. */
object ConnectModel {
    fun step(availability: HcAvailability, connected: Boolean, granted: Set<String>): ConnectStep = when (availability) {
        HcAvailability.UNAVAILABLE -> ConnectStep.UNSUPPORTED
        HcAvailability.UPDATE_REQUIRED -> ConnectStep.INSTALL
        HcAvailability.AVAILABLE -> when {
            !connected || !shouldConnect(granted) -> ConnectStep.INTRO
            Permissions.BACKGROUND !in granted -> ConnectStep.NEEDS_BACKGROUND
            else -> ConnectStep.CONNECTED
        }
    }

    fun topButton(connected: Boolean, granted: Set<String>): TopButton = when {
        (Permissions.ALL - granted).isNotEmpty() -> TopButton.GIVE_ALL
        !connected -> TopButton.CONNECT
        else -> TopButton.ALL_GIVEN
    }

    /** After the permission dialog: connect when there is something to sync (exercise, sleep or HRV). */
    fun shouldConnect(granted: Set<String>): Boolean = granted.any { it in Permissions.USEFUL }

    /**
     * Health Connect stops showing its dialog after two denials and just returns: nothing of what was asked was
     * given, so the app's page in Health Connect is the way.
     */
    fun shouldOpenSettings(asked: Set<String>, result: Set<String>): Boolean = asked.none { it in result }

    /** The first-start offer: once ever, only when there is something to connect and the person has not already. */
    fun shouldOffer(offered: Boolean, connected: Boolean, availability: HcAvailability): Boolean =
        !offered && !connected && availability != HcAvailability.UNAVAILABLE

    /** The watch offer opens only on the web screen, and never while the alerts screen or the system alerts dialog is up. */
    fun canOfferWatch(web: Boolean, alertsScreen: Boolean, alertsDialogOpen: Boolean): Boolean =
        web && !alertsScreen && !alertsDialogOpen

    /** First-start offer: the question first; «yes» shows the connect steps; once connected, the done screen. */
    fun offerScreen(step: ConnectStep, wantsConnect: Boolean): OfferScreen = when {
        step == ConnectStep.CONNECTED -> OfferScreen.DONE
        !wantsConnect -> OfferScreen.QUESTION
        else -> OfferScreen.STEPS
    }

    /** After the permission dialog: nothing useful granted goes back to the question. */
    fun wantsConnectAfter(granted: Set<String>, before: Boolean): Boolean = if (shouldConnect(granted)) before else false

    /** «No tengo»: the offer stays marked as shown and the screen closes (returns true = finish). */
    fun noWatch(store: SyncStore): Boolean {
        store.offered = true
        return true
    }

    fun ago(now: Instant, then: Instant): Ago {
        val m = Duration.between(then, now).toMinutes()
        return when {
            m < 2 -> Ago(Ago.Unit.NOW, 0)
            m < 120 -> Ago(Ago.Unit.MINUTES, m)
            m < 48 * 60 -> Ago(Ago.Unit.HOURS, m / 60)
            else -> Ago(Ago.Unit.DAYS, m / (24 * 60))
        }
    }

    /** Maps the error codes of [SourceSync] and the uploader to something a person understands. Null/blank = no error. */
    fun errorKind(code: String?): ErrorKind? = when {
        code.isNullOrBlank() -> null
        code == "no_permission" || code == "security" -> ErrorKind.NO_PERMISSION
        code == "hc_unavailable" -> ErrorKind.HEALTH_CONNECT
        code == "red" || code == "io" -> ErrorKind.NETWORK
        code == "sesion" -> ErrorKind.SESSION
        code == "limite" -> ErrorKind.LIMIT
        code == "respuesta" || code.startsWith("http_5") -> ErrorKind.SERVER
        code.startsWith("http_4") -> ErrorKind.REJECTED
        else -> ErrorKind.OTHER
    }

    fun knownApp(pkg: String): KnownApp? = when {
        pkg.startsWith("com.garmin") -> KnownApp.GARMIN
        pkg.startsWith("com.sec.android.app.shealth") -> KnownApp.SAMSUNG
        pkg.startsWith("com.fitbit") || pkg.startsWith("com.google.android.apps.health") || pkg == "com.google.android.apps.fitness" -> KnownApp.GOOGLE_HEALTH
        else -> null
    }

    /** The name to show for a data origin: the known app's, or the package itself. */
    fun appLabel(pkg: String): String = knownApp(pkg)?.label ?: pkg
}
