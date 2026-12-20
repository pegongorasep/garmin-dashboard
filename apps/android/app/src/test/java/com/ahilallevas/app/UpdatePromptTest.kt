package com.ahilallevas.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class UpdatePromptTest {
    private fun ok(body: String) = RespuestaHttp(200, body)

    @Test fun requestUrl() = assertEquals(
        "https://ahilallevas.com/api/app/version?plataforma=android&build=4",
        UpdatePrompt.requestUrl("https://ahilallevas.com/", 4))

    @Test fun parsesEachAction() {
        assertEquals(UpdateInfo(UpdateAction.FORCED, 9, "u"), UpdatePrompt.parse(ok("""{"accion":"obligatorio","build":9,"url":"u"}""")))
        assertEquals(UpdateAction.OPTIONAL, UpdatePrompt.parse(ok("""{"accion":"opcional","build":9}"""))!!.action)
        assertEquals(UpdateAction.NONE, UpdatePrompt.parse(ok("""{"accion":"nada","build":9,"url":""}"""))!!.action)
    }

    @Test fun unusableIsNull() {
        assertNull(UpdatePrompt.parse(RespuestaHttp(500, "{}")))
        assertNull(UpdatePrompt.parse(ok("nope")))
        assertNull(UpdatePrompt.parse(ok("""{"accion":"raro"}""")))
    }

    @Test fun throttle() {
        assertTrue(UpdatePrompt.shouldCheck(1000, null))
        assertFalse(UpdatePrompt.shouldCheck(1000 + UpdatePrompt.INTERVAL_MS - 1, 1000))
        assertTrue(UpdatePrompt.shouldCheck(1000 + UpdatePrompt.INTERVAL_MS, 1000))
        assertTrue(UpdatePrompt.shouldCheck(500, 1000))
    }

    @Test fun optionalIsRememberedPerBuild() {
        val opt = UpdateInfo(UpdateAction.OPTIONAL, 8, "")
        assertEquals(UpdateAction.OPTIONAL, UpdatePrompt.visible(opt, 0))
        assertEquals(UpdateAction.NONE, UpdatePrompt.visible(opt, 8))
        assertEquals(UpdateAction.OPTIONAL, UpdatePrompt.visible(opt.copy(build = 9), 8))
    }

    @Test fun forcedIgnoresDismissal() {
        assertEquals(UpdateAction.FORCED, UpdatePrompt.visible(UpdateInfo(UpdateAction.FORCED, 8, ""), 99))
        assertEquals(UpdateAction.NONE, UpdatePrompt.visible(null, 0))
    }
}
