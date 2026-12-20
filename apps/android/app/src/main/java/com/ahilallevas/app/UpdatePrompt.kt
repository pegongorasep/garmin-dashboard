package com.ahilallevas.app

import org.json.JSONObject

enum class UpdateAction { NONE, OPTIONAL, FORCED }

data class UpdateInfo(val action: UpdateAction, val build: Int, val url: String)

/** Pure decision logic of the in-app update prompt (`GET /api/app/version`, docs/CONTRATO_APP.md). */
object UpdatePrompt {
    const val INTERVAL_MS = 10 * 60 * 1000L
    const val PACKAGE = "com.ahilallevas.app"
    const val MARKET_URL = "market://details?id=$PACKAGE"
    const val PLAY_URL = "https://play.google.com/store/apps/details?id=$PACKAGE"

    fun requestUrl(base: String, build: Int) = base.trimEnd('/') + "/api/app/version?plataforma=android&build=$build"

    /** Anything unusable (error status, bad JSON, unknown action) is null: nothing is shown and the app is never blocked. */
    fun parse(response: RespuestaHttp): UpdateInfo? {
        if (response.codigo != 200) return null
        return try {
            val j = JSONObject(response.cuerpo)
            val action = when (j.getString("accion")) {
                "nada" -> UpdateAction.NONE
                "opcional" -> UpdateAction.OPTIONAL
                "obligatorio" -> UpdateAction.FORCED
                else -> return null
            }
            UpdateInfo(action, j.optInt("build", 0), j.optString("url", ""))
        } catch (e: Exception) {
            null
        }
    }

    fun shouldCheck(now: Long, last: Long?) = last == null || now < last || now - last >= INTERVAL_MS

    /** Forced always; optional only when the build the person said «not now» to is older than the latest. */
    fun visible(info: UpdateInfo?, dismissedBuild: Int): UpdateAction = when {
        info == null -> UpdateAction.NONE
        info.action == UpdateAction.OPTIONAL && info.build <= dismissedBuild -> UpdateAction.NONE
        else -> info.action
    }
}
