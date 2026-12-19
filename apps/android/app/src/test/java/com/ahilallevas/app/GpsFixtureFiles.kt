package com.ahilallevas.app

import com.ahilallevas.app.outing.OutingSnapshot
import java.io.File
import java.util.Locale
import org.json.JSONArray
import org.json.JSONObject

/*
 * Reads (and, in record mode, rewrites) the shared GPS fixtures in apps/shared/gps_fixtures.
 * Format and rules: apps/shared/gps_fixtures/README.md. No Android and no engine types here, so the same
 * structure can be written again in Swift.
 */

/** One scripted event. `type` is "fix", "pause", "resume" or "restart"; the fix fields are only set for "fix". */
data class FixtureEvent(
    val type: String,
    val tMs: Long,
    val lat: Double = 0.0,
    val lon: Double = 0.0,
    val accuracyM: Double = 0.0,
    val altM: Double? = null,
)

/** What a fixture promises about the outing at `nowMs`. Null pace = hidden ("–:––"). */
data class FixtureResult(
    val distanceM: Double,
    val movingMs: Long,
    val elapsedMs: Long,
    val splitsMs: List<Long>,
    val avgPaceSKm: Double?,
    val currentPaceSKm: Double?,
    val gait: String,
    val gpsStatus: String,
    val trailKinds: List<String>,
)

class GpsFixture(
    val name: String,
    val description: String,
    val nowMs: Long,
    val events: List<FixtureEvent>,
    val expected: FixtureResult?,
    val file: File,
)

object GpsFixtureFiles {
    const val TOLERANCE_M = 1.0
    const val TOLERANCE_MS = 1_000L
    const val TOLERANCE_PACE = 1.0
    private const val EXPECTED_MARKER = "\n  \"expected\": "

    /** The test JVM runs in apps/android/app, so the shared folder is two levels up. */
    fun folder(): File = File(System.getProperty("user.dir"), "../../shared/gps_fixtures").canonicalFile

    val recording: Boolean get() = System.getenv("GPS_FIXTURES_RECORD") == "1"

    fun loadAll(): List<GpsFixture> {
        val files = folder().listFiles { f -> f.name.endsWith(".json") }?.sortedBy { it.name } ?: emptyList()
        return files.map { load(it) }
    }

    fun load(file: File): GpsFixture {
        val json = JSONObject(file.readText())
        val events = ArrayList<FixtureEvent>()
        val list = json.getJSONArray("events")
        for (i in 0 until list.length()) {
            val e = list.getJSONObject(i)
            val type = e.getString("type")
            if (type == "fix") {
                events.add(
                    FixtureEvent(
                        type, e.getLong("t_ms"), e.getDouble("lat"), e.getDouble("lon"), e.getDouble("accuracy_m"),
                        if (e.isNull("alt_m")) null else e.getDouble("alt_m"),
                    ),
                )
            } else {
                events.add(FixtureEvent(type, e.getLong("t_ms")))
            }
        }
        val expected = if (json.isNull("expected")) null else readResult(json.getJSONObject("expected"))
        return GpsFixture(file.nameWithoutExtension, json.getString("description"), json.getLong("now_ms"), events, expected, file)
    }

    private fun readResult(e: JSONObject): FixtureResult = FixtureResult(
        distanceM = e.getDouble("distance_m"),
        movingMs = e.getLong("moving_ms"),
        elapsedMs = e.getLong("elapsed_ms"),
        splitsMs = longs(e.getJSONArray("splits_ms")),
        avgPaceSKm = if (e.isNull("avg_pace_s_km")) null else e.getDouble("avg_pace_s_km"),
        currentPaceSKm = if (e.isNull("current_pace_s_km")) null else e.getDouble("current_pace_s_km"),
        gait = e.getString("gait"),
        gpsStatus = e.getString("gps_status"),
        trailKinds = strings(e.getJSONArray("trail_kinds")),
    )

    private fun longs(a: JSONArray): List<Long> = (0 until a.length()).map { a.getLong(it) }

    private fun strings(a: JSONArray): List<String> = (0 until a.length()).map { a.getString(it) }

    /** Null when `actual` matches `expected` within the tolerances, otherwise what differs. */
    fun difference(expected: FixtureResult, actual: FixtureResult): String? {
        val problems = ArrayList<String>()
        if (Math.abs(expected.distanceM - actual.distanceM) > TOLERANCE_M) {
            problems.add("distance_m ${expected.distanceM} vs ${actual.distanceM}")
        }
        if (Math.abs(expected.movingMs - actual.movingMs) > TOLERANCE_MS) {
            problems.add("moving_ms ${expected.movingMs} vs ${actual.movingMs}")
        }
        if (Math.abs(expected.elapsedMs - actual.elapsedMs) > TOLERANCE_MS) {
            problems.add("elapsed_ms ${expected.elapsedMs} vs ${actual.elapsedMs}")
        }
        if (expected.splitsMs.size != actual.splitsMs.size) {
            problems.add("splits_ms ${expected.splitsMs} vs ${actual.splitsMs}")
        } else {
            for (i in expected.splitsMs.indices) {
                if (Math.abs(expected.splitsMs[i] - actual.splitsMs[i]) > TOLERANCE_MS) {
                    problems.add("splits_ms[$i] ${expected.splitsMs[i]} vs ${actual.splitsMs[i]}")
                }
            }
        }
        paceDifference("avg_pace_s_km", expected.avgPaceSKm, actual.avgPaceSKm, problems)
        paceDifference("current_pace_s_km", expected.currentPaceSKm, actual.currentPaceSKm, problems)
        if (expected.gait != actual.gait) problems.add("gait ${expected.gait} vs ${actual.gait}")
        if (expected.gpsStatus != actual.gpsStatus) problems.add("gps_status ${expected.gpsStatus} vs ${actual.gpsStatus}")
        if (expected.trailKinds != actual.trailKinds) problems.add("trail_kinds ${expected.trailKinds} vs ${actual.trailKinds}")
        return if (problems.isEmpty()) null else problems.joinToString("; ")
    }

    private fun paceDifference(name: String, expected: Double?, actual: Double?, problems: MutableList<String>) {
        if (expected == null && actual == null) return
        if (expected == null || actual == null || Math.abs(expected - actual) > TOLERANCE_PACE) {
            problems.add("$name $expected vs $actual")
        }
    }

    /** Record mode only: replaces the `expected` block of the fixture file and keeps everything else as it was. */
    fun record(fixture: GpsFixture, result: FixtureResult) {
        val text = fixture.file.readText()
        val start = text.indexOf(EXPECTED_MARKER)
        check(start >= 0) { "${fixture.file.name} has no expected block" }
        fixture.file.writeText(text.substring(0, start) + EXPECTED_MARKER + format(result) + "\n}\n")
    }

    private fun format(r: FixtureResult): String {
        val lines = ArrayList<String>()
        lines.add("  \"distance_m\": " + String.format(Locale.US, "%.3f", r.distanceM))
        lines.add("  \"moving_ms\": ${r.movingMs}")
        lines.add("  \"elapsed_ms\": ${r.elapsedMs}")
        lines.add("  \"splits_ms\": [" + r.splitsMs.joinToString(", ") + "]")
        lines.add("  \"avg_pace_s_km\": " + number(r.avgPaceSKm))
        lines.add("  \"current_pace_s_km\": " + number(r.currentPaceSKm))
        lines.add("  \"gait\": \"${r.gait}\"")
        lines.add("  \"gps_status\": \"${r.gpsStatus}\"")
        lines.add("  \"trail_kinds\": [" + r.trailKinds.joinToString(", ") { "\"$it\"" } + "]")
        return "{\n" + lines.joinToString(",\n") { "  $it" } + "\n  }"
    }

    private fun number(v: Double?): String = if (v == null) "null" else String.format(Locale.US, "%.2f", v)
}

object FixtureResults {
    /** The fixture view of what the engine says at one moment. */
    fun of(snapshot: OutingSnapshot): FixtureResult {
        val splits = ArrayList<Long>()
        for (split in snapshot.splits) splits.add(split.ms)
        val kinds = ArrayList<String>()
        for (segment in snapshot.trail) kinds.add(segment.kind.name.lowercase())
        return FixtureResult(
            distanceM = snapshot.distanceM,
            movingMs = snapshot.movingMs,
            elapsedMs = snapshot.elapsedMs,
            splitsMs = splits,
            avgPaceSKm = snapshot.avgPaceSKm,
            currentPaceSKm = snapshot.currentPaceSKm,
            gait = snapshot.gait.name.lowercase(),
            gpsStatus = snapshot.gpsStatus.name.lowercase(),
            trailKinds = kinds,
        )
    }
}
