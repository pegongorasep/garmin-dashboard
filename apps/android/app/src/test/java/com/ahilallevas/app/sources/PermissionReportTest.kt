package com.ahilallevas.app.sources

import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

/** The web decides its «missing permission» warnings from the last `permisos` it got: every change must reach it. */
class PermissionReportTest {
    private val hc = FakeHc()
    private val store = FakeStore()
    private val posts = mutableListOf<JSONObject>()
    private val results = ArrayDeque<UploadResult>()
    private val sync = SourceSync(
        hc, store, { b -> posts += b; results.removeFirstOrNull() ?: UploadResult.Ok(emptyList()) }, {},
        DeviceInfo("0.1.0", 35, "Pixel"), { ZoneId.of("America/Mexico_City") }, { Instant.parse("2026-11-25T15:00:00Z") },
    )

    private fun run() = runBlocking { sync.run() }
    private fun report() = runBlocking { sync.reportPermissions() }
    private fun reported(post: JSONObject = posts.last()) = post.getJSONObject("diagnostico").getJSONArray("permisos").let { a ->
        List(a.length()) { a.getString(it) }
    }

    @Test fun aGrantAfterConnectIsReportedByTheNextSync() {
        hc.granted = setOf(Kind.SESSION.permission)
        run()
        hc.granted = setOf(Kind.SESSION.permission, Kind.RESTING.permission)
        run()
        assertEquals(2, posts.size)
        assertEquals(listOf("READ_EXERCISE", "READ_RESTING_HEART_RATE"), reported())
    }

    @Test fun aGrantIsReportedWithoutASync() {
        hc.granted = setOf(Kind.SESSION.permission)
        run()
        hc.granted = setOf(Kind.SESSION.permission, Permissions.BACKGROUND)
        report()
        assertEquals(2, posts.size)
        assertFalse(posts.last().has("actividades"))
        assertEquals(listOf("READ_EXERCISE", "READ_HEALTH_DATA_IN_BACKGROUND"), reported())
    }

    @Test fun revokingEverythingIsReported() {
        run()
        hc.granted = emptySet()
        assertEquals(RunResult.Failed("no_permission"), run())
        assertEquals(2, posts.size)
        assertEquals(emptyList<String>(), reported())
        run()
        report()
        assertEquals(2, posts.size)
    }

    @Test fun unchangedPermissionsPostNothing() {
        run()
        run()
        report()
        assertEquals(1, posts.size)
    }

    @Test fun aFailedReportIsRetriedNextTime() {
        hc.granted = setOf(Kind.SESSION.permission)
        run()
        hc.granted = emptySet()
        results += UploadResult.Retry("http_503")
        report()
        report()
        report()
        assertEquals(3, posts.size)
        assertEquals(emptyList<String>(), reported())
    }

    @Test fun otherAccountOnTheReportDisconnects() {
        results += UploadResult.OtherAccount
        assertEquals(RunResult.OtherAccount, report())
        assertFalse(store.connected)
    }
}
