package com.ahilallevas.app

import android.content.Context
import com.ahilallevas.app.outing.OutingRules
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import org.json.JSONObject

/**
 * The JSON of the GPS numbers: `{version, rules: {key: number}}`. The same shape is served at `GET /api/app/gps`,
 * kept in the preferences and saved with each outing (so a recovered outing keeps the numbers it started with).
 */
object GpsRulesJson {
    /** The rules in `j`; a value outside its range keeps the compiled default. Null when `j` is not rules at all. */
    fun parse(j: JSONObject): OutingRules? {
        val version = j.optInt("version", 0)
        val numbers = j.optJSONObject("rules") ?: return null
        if (version < 1) return null
        val values = HashMap<String, Double>()
        for (key in numbers.keys()) {
            val v = numbers.optDouble(key, Double.NaN)
            if (!v.isNaN()) values[key] = v
        }
        return OutingRules.fromValues(version, values)
    }

    fun toJson(rules: OutingRules): JSONObject {
        val numbers = JSONObject()
        for ((key, value) in rules.toValues()) numbers.put(key, value)
        return JSONObject().put("version", rules.version).put("rules", numbers)
    }
}

/** The numbers fetched from the server, kept in the preferences. Without them (no network yet) the compiled defaults apply. */
class GpsRulesStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("gps_rules", Context.MODE_PRIVATE)

    /** What a new outing starts with. */
    fun current(): OutingRules = try {
        prefs.getString(KEY, null)?.let { GpsRulesJson.parse(JSONObject(it)) } ?: OutingRules()
    } catch (e: org.json.JSONException) {
        OutingRules()
    }

    fun save(rules: OutingRules) {
        prefs.edit().putString(KEY, GpsRulesJson.toJson(rules).toString()).apply()
    }

    companion object {
        private const val KEY = "rules"
        private val running = AtomicBoolean(false)
        private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

        /** Fire and forget at app open: asks the server for the numbers and keeps them; any failure keeps what was saved. */
        fun refresh(context: Context) {
            val app = context.applicationContext
            if (!running.compareAndSet(false, true)) return
            scope.launch {
                try {
                    val api = ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME)))
                    (api.reglasGps() as? Resultado.Ok)?.valor?.let { GpsRulesStore(app).save(it) }
                } catch (e: Exception) {
                    // silent: the saved numbers (or the defaults) are good enough
                } finally {
                    running.set(false)
                }
            }
        }
    }
}
